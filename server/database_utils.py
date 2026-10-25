import sqlite3
import os
import json
import binascii
import hashlib
import hmac
import math
import re

import numpy as np

from server.enrollment_integrity import compare_templates, normalize_template

DB_PATH = os.environ.get(
    "BIOMETRIC_DB_PATH",
    os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "outputs",
        "embeddings.db",
    ),
)

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            embedding TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            embedding_dimension INTEGER,
            model_name TEXT,
            pipeline_version TEXT,
            template_status TEXT DEFAULT 'REQUIRES_REENROLLMENT',
            updated_at TIMESTAMP,
            model_sha256 TEXT,
            n_enroll_images INTEGER,
            quality_summary TEXT
        )
    """)
    # Existing databases were created without model provenance.  Keep every
    # historical vector, but make it ineligible for matching until its owner
    # deliberately re-enrols under the current, declared pipeline.
    columns = {row[1] for row in cur.execute("PRAGMA table_info(users)")}
    migrations = {
        "embedding_dimension": "INTEGER",
        "model_name": "TEXT",
        "pipeline_version": "TEXT",
        "template_status": "TEXT DEFAULT 'REQUIRES_REENROLLMENT'",
        "updated_at": "TIMESTAMP",
    }
    for column, definition in migrations.items():
        if column not in columns:
            cur.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")

    # Infer only the vector length.  It is useful audit metadata, but it does
    # not make an old vector compatible with the current SFace contract.
    for user_id, embedding in cur.execute(
        "SELECT user_id, embedding FROM users WHERE embedding_dimension IS NULL"
    ).fetchall():
        try:
            dimension = len(json.loads(embedding))
        except (TypeError, ValueError, json.JSONDecodeError):
            dimension = None
        cur.execute(
            "UPDATE users SET embedding_dimension=?, "
            "model_name=COALESCE(model_name, 'legacy_unversioned'), "
            "pipeline_version=COALESCE(pipeline_version, 'legacy_unversioned'), "
            "template_status=COALESCE(template_status, 'REQUIRES_REENROLLMENT') "
            "WHERE user_id=?",
            (dimension, user_id),
        )
    cur.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            username TEXT PRIMARY KEY,
            password_hash TEXT,
            salt TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def add_user(user_id, embedding, *, embedding_dimension=None, model_name=None,
             pipeline_version=None, model_sha256=None, n_enroll_images=None,
             quality_summary=None):
    """Import a template conservatively as requiring re-enrollment.

    This compatibility helper never creates an active template. New active
    enrollment must use :func:`persist_enrollment_template`, which validates
    metadata, checks duplicates, and writes atomically.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        emb_json = json.dumps(embedding.tolist())
        dimension = int(embedding_dimension if embedding_dimension is not None else len(embedding))
        if dimension != len(embedding):
            raise ValueError("embedding_dimension does not match embedding length")
        status = "REQUIRES_REENROLLMENT"
        cur.execute(
            """INSERT INTO users
               (user_id, embedding, created_at, embedding_dimension, model_name,
                pipeline_version, template_status, updated_at, model_sha256,
                n_enroll_images, quality_summary)
               VALUES (?, ?, CURRENT_TIMESTAMP, ?, ?, ?, ?, CURRENT_TIMESTAMP,
                       ?, ?, ?)""",
            (
                user_id, emb_json, dimension, model_name, pipeline_version, status,
                model_sha256, n_enroll_images,
                json.dumps(quality_summary, sort_keys=True) if quality_summary is not None else None,
            )
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    columns = {row[1] for row in cur.execute("PRAGMA table_info(users)")}
    optional = [
        column if column in columns else f"NULL AS {column}"
        for column in ("model_sha256", "n_enroll_images", "quality_summary")
    ]
    cur.execute(f"""SELECT user_id, embedding, embedding_dimension, model_name,
                           pipeline_version, template_status, {', '.join(optional)}
                    FROM users""")
    rows = cur.fetchall()
    conn.close()

    users = []
    for r in rows:
        try:
            embedding = json.loads(r[1])
        except (TypeError, ValueError, json.JSONDecodeError):
            embedding = []
        users.append({
            "user_id": r[0], "embedding": embedding,
            "embedding_dimension": r[2], "model_name": r[3],
            "pipeline_version": r[4],
            "template_status": r[5] or "REQUIRES_REENROLLMENT",
            "model_sha256": r[6],
            "n_enroll_images": r[7],
            "quality_summary": (
                json.loads(r[8]) if r[8] and isinstance(r[8], str) else None
            ),
        })
    return users


class EnrollmentPersistenceError(RuntimeError):
    """Base class for controlled, atomic enrollment failures."""


class EnrollmentSchemaRequiredError(EnrollmentPersistenceError):
    pass


class ExistingActiveUserError(EnrollmentPersistenceError):
    pass


class ExactDuplicateTemplateError(EnrollmentPersistenceError):
    pass


class NearDuplicateTemplateError(EnrollmentPersistenceError):
    pass


G1_METADATA_COLUMNS = {
    "model_sha256": "TEXT",
    "n_enroll_images": "INTEGER",
    "quality_summary": "TEXT",
}


def _validated_quality_summary(summary):
    expected = {"average_quality", "minimum_quality", "maximum_quality"}
    if not isinstance(summary, dict) or set(summary) != expected:
        raise ValueError("quality_summary must contain aggregate quality fields only")
    result = {}
    for key in sorted(expected):
        value = float(summary[key])
        if not math.isfinite(value):
            raise ValueError("quality_summary values must be finite")
        result[key] = round(value, 4)
    if not result["minimum_quality"] <= result["average_quality"] <= result["maximum_quality"]:
        raise ValueError("quality_summary aggregates are inconsistent")
    return result


def persist_enrollment_template(
    user_id,
    embedding,
    *,
    embedding_dimension,
    model_name,
    pipeline_version,
    model_sha256,
    n_enroll_images,
    quality_summary,
    near_duplicate_min_cosine=None,
    _inject_failure_after_write=False,
):
    """Atomically persist a new template or explicit legacy re-enrollment.

    The identity existence recheck, cross-ID duplicate scan, and write all run
    under one ``BEGIN IMMEDIATE`` transaction. No threshold is inferred when
    the near-duplicate policy is unconfigured.
    """
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be non-empty")
    if not model_name or not pipeline_version:
        raise ValueError("model and pipeline identifiers are required")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(model_sha256)):
        raise ValueError("model_sha256 must be a full SHA-256 digest")
    if not isinstance(n_enroll_images, int) or n_enroll_images <= 0:
        raise ValueError("n_enroll_images must be a positive integer")

    normalized = normalize_template(embedding, int(embedding_dimension))
    summary = _validated_quality_summary(quality_summary)
    payload = json.dumps(normalized.tolist())
    summary_payload = json.dumps(summary, sort_keys=True, separators=(",", ":"))

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("BEGIN IMMEDIATE")
        schema = {row[1]: row[2].upper() for row in conn.execute("PRAGMA table_info(users)")}
        missing = sorted(set(G1_METADATA_COLUMNS).difference(schema))
        wrong_types = sorted(
            name for name, expected in G1_METADATA_COLUMNS.items()
            if name in schema and schema[name] != expected
        )
        if missing or wrong_types:
            raise EnrollmentSchemaRequiredError(
                "G1 metadata schema is required before enrollment persistence"
            )

        existing_target = conn.execute(
            """SELECT embedding_dimension, model_name, pipeline_version, template_status
               FROM users WHERE user_id=?""",
            (user_id,),
        ).fetchone()
        replace_legacy = existing_target is not None
        if existing_target is not None:
            dimension, existing_model, existing_pipeline, status = existing_target
            if (
                status == "ACTIVE" and dimension == embedding_dimension and
                existing_model == model_name and existing_pipeline == pipeline_version
            ):
                raise ExistingActiveUserError("USER_ALREADY_EXISTS")

        rows = conn.execute(
            """SELECT user_id, embedding, embedding_dimension, model_name,
                      pipeline_version, template_status
               FROM users WHERE user_id<>?""",
            (user_id,),
        ).fetchall()
        for _, raw, dimension, existing_model, existing_pipeline, status in rows:
            if dimension != embedding_dimension:
                continue
            try:
                stored = json.loads(raw)
                comparison, _ = compare_templates(
                    normalized, stored, embedding_dimension,
                    near_duplicate_min_cosine=(
                        near_duplicate_min_cosine
                        if status == "ACTIVE" and existing_model == model_name
                        and existing_pipeline == pipeline_version
                        else None
                    ),
                )
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            if comparison == "EXACT_DUPLICATE":
                raise ExactDuplicateTemplateError(
                    "EXACT_DUPLICATE_TEMPLATE_REVIEW_REQUIRED"
                )
            if comparison == "NEAR_DUPLICATE":
                raise NearDuplicateTemplateError(
                    "NEAR_DUPLICATE_TEMPLATE_REVIEW_REQUIRED"
                )

        values = (
            payload, embedding_dimension, model_name, pipeline_version,
            str(model_sha256).lower(), n_enroll_images, summary_payload, user_id,
        )
        if replace_legacy:
            conn.execute(
                """UPDATE users SET embedding=?, embedding_dimension=?, model_name=?,
                          pipeline_version=?, template_status='ACTIVE',
                          model_sha256=?, n_enroll_images=?, quality_summary=?,
                          updated_at=CURRENT_TIMESTAMP
                   WHERE user_id=?""",
                values,
            )
            action = "LEGACY_REENROLLMENT_REPLACED"
        else:
            conn.execute(
                """INSERT INTO users
                   (embedding, embedding_dimension, model_name, pipeline_version,
                    template_status, model_sha256, n_enroll_images,
                    quality_summary, user_id, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?,
                           CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
                values,
            )
            action = "NEW_TEMPLATE_INSERTED"
        if _inject_failure_after_write:
            raise RuntimeError("INJECTED_POST_WRITE_FAILURE")
        conn.commit()
        return {
            "action": action,
            "near_duplicate_policy": (
                "NOT_CONFIGURED" if near_duplicate_min_cosine is None else "ENFORCED"
            ),
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def user_exists(user_id, expected_dim=None, model_name=None, pipeline_version=None):
    """Check for an active template, optionally enforcing its dimension.

    A model migration cannot compare new queries with legacy templates.  A
    legacy dimensionality is therefore eligible for deliberate re-enrollment;
    ``add_user`` atomically replaces it with the new template.
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""SELECT embedding, embedding_dimension, model_name,
                          pipeline_version, template_status
                   FROM users WHERE user_id=?""", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return False
    if expected_dim is None:
        return True
    try:
        correct_dimension = int(row[1] or len(json.loads(row[0]))) == expected_dim
        if model_name is None and pipeline_version is None:
            return correct_dimension
        return (
            correct_dimension and row[2] == model_name and
            row[3] == pipeline_version and row[4] == "ACTIVE"
        )
    except (TypeError, ValueError, json.JSONDecodeError):
        return False


def delete_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE user_id=?", (user_id,))
    conn.commit()
    deleted = cur.rowcount > 0
    conn.close()
    return deleted

PASSWORD_SCHEME = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 600_000
PASSWORD_MIN_LENGTH = 12


def password_policy_errors(password):
    """Return human-readable password-policy failures without storing input."""
    errors = []
    if len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"Password must be at least {PASSWORD_MIN_LENGTH} characters")
    if not any(char.islower() for char in password):
        errors.append("Password must include a lowercase letter")
    if not any(char.isupper() for char in password):
        errors.append("Password must include an uppercase letter")
    if not any(char.isdigit() for char in password):
        errors.append("Password must include a number")
    return errors


def hash_password(password, salt=None, iterations=PASSWORD_ITERATIONS):
    """Hash a password with PBKDF2-HMAC-SHA256 using a per-password salt."""
    if salt is None:
        salt = binascii.hexlify(os.urandom(16)).decode()
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), iterations
    ).hex()
    return f"{PASSWORD_SCHEME}${iterations}${digest}", salt


def _verify_password(password, stored_hash, salt):
    """Verify current PBKDF2 hashes and legacy salted-SHA256 hashes."""
    if stored_hash.startswith(f"{PASSWORD_SCHEME}$"):
        try:
            _, iteration_text, expected = stored_hash.split("$", 2)
            iterations = int(iteration_text)
        except (TypeError, ValueError):
            return False, False
        actual, _ = hash_password(password, salt=salt, iterations=iterations)
        return hmac.compare_digest(actual, stored_hash), False

    legacy = hashlib.sha256((password + salt).encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored_hash), True

def create_admin(username, password):
    errors = password_policy_errors(password)
    if errors:
        raise ValueError("; ".join(errors))
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    pwd_hash, salt = hash_password(password)
    try:
        cur.execute("INSERT INTO admins (username, password_hash, salt) VALUES (?, ?, ?)", (username, pwd_hash, salt))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    except Exception as e:
        print(f"DB Error: {e}")
        return False
    finally:
        conn.close()

def verify_admin(username, password):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT password_hash, salt FROM admins WHERE username=?", (username,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return False
    stored_hash, salt = row
    valid, is_legacy = _verify_password(password, stored_hash, salt)
    if valid and is_legacy:
        upgraded_hash, upgraded_salt = hash_password(password)
        cur.execute(
            "UPDATE admins SET password_hash=?, salt=? WHERE username=?",
            (upgraded_hash, upgraded_salt, username),
        )
        conn.commit()
    conn.close()
    return valid


def admin_count():
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute("SELECT COUNT(*) FROM admins").fetchone()
        return int(row[0])
    finally:
        conn.close()


def reset_admin_password(username, password):
    """Reset an existing administrator password from an authorized host process."""
    errors = password_policy_errors(password)
    if errors:
        raise ValueError("; ".join(errors))
    password_hash, salt = hash_password(password)
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(
            "UPDATE admins SET password_hash=?, salt=? WHERE username=?",
            (password_hash, salt, username),
        )
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()
