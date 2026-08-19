import sqlite3
import os
import json

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "outputs",
    "embeddings.db"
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
            updated_at TIMESTAMP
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
             pipeline_version=None):
    """Store an explicitly versioned biometric template.

    Callers that omit provenance retain legacy-safe behaviour: the row is
    stored but marked ``REQUIRES_REENROLLMENT`` and will not be matched by the
    API.  This prevents dimensional coincidence from mixing model contracts.
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    emb_json = json.dumps(embedding.tolist())
    dimension = int(embedding_dimension if embedding_dimension is not None else len(embedding))
    if dimension != len(embedding):
        conn.close()
        raise ValueError("embedding_dimension does not match embedding length")
    is_versioned = bool(model_name and pipeline_version)
    status = "ACTIVE" if is_versioned else "REQUIRES_REENROLLMENT"
    cur.execute(
        """INSERT INTO users
           (user_id, embedding, created_at, embedding_dimension, model_name,
            pipeline_version, template_status, updated_at)
           VALUES (?, ?, CURRENT_TIMESTAMP, ?, ?, ?, ?, CURRENT_TIMESTAMP)
           ON CONFLICT(user_id) DO UPDATE SET
             embedding=excluded.embedding,
             embedding_dimension=excluded.embedding_dimension,
             model_name=excluded.model_name,
             pipeline_version=excluded.pipeline_version,
             template_status=excluded.template_status,
             updated_at=CURRENT_TIMESTAMP""",
        (user_id, emb_json, dimension, model_name, pipeline_version, status)
    )
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""SELECT user_id, embedding, embedding_dimension, model_name,
                          pipeline_version, template_status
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
        })
    return users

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

import hashlib
import binascii

def hash_password(password, salt=None):
    if salt is None:
        salt = binascii.hexlify(os.urandom(16)).decode()
    pwd_salt = password + salt
    pwd_hash = hashlib.sha256(pwd_salt.encode()).hexdigest()
    return pwd_hash, salt

def create_admin(username, password):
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
    conn.close()
    if not row: return False
    stored_hash, salt = row
    check_hash, _ = hash_password(password, salt)
    return check_hash == stored_hash
