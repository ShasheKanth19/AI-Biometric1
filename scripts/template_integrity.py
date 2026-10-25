"""Read-only template-integrity checks for the biometric SQLite database.

This module never writes to the database it inspects.  It reports aggregate
counts only: no user identifiers, embeddings, credentials, or image paths are
included in the report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from server.config import config


NORMALIZATION_ATOL = 1e-4
NEAR_DUPLICATE_COSINE = 0.999


def _read_only_uri(db_path: Path) -> str:
    """Return a SQLite URI that prevents writes to an existing database."""
    return f"{db_path.resolve().as_uri()}?mode=ro"


def _parse_embedding(raw_embedding: Any) -> tuple[np.ndarray | None, str | None]:
    """Decode one stored JSON embedding without repairing invalid content."""
    try:
        values = json.loads(raw_embedding)
        vector = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None, "MALFORMED_ENCODING"
    if vector.ndim != 1:
        return None, "NOT_ONE_DIMENSIONAL"
    if not np.all(np.isfinite(vector)):
        return None, "NONFINITE_VALUES"
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        return None, "ZERO_NORM"
    return vector, None


def _declared_dimension(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _compatibility_class(
    vector: np.ndarray | None,
    parse_error: str | None,
    declared_dimension: int | None,
    model_name: Any,
    pipeline_version: Any,
    template_status: Any,
) -> str:
    """Classify compatibility from declared data without inferring provenance."""
    if parse_error is not None:
        return "INVALID"
    assert vector is not None
    if declared_dimension is None or declared_dimension != vector.size:
        return "INVALID"
    if not np.isclose(np.linalg.norm(vector), 1.0, atol=NORMALIZATION_ATOL):
        return "INCOMPATIBLE_UNNORMALIZED"
    if (
        declared_dimension != config.EMBEDDING_DIMENSION
        or model_name == "legacy_unversioned"
        or pipeline_version == "legacy_unversioned"
        or template_status != "ACTIVE"
    ):
        return "LEGACY_OR_INACTIVE"
    if not model_name or not pipeline_version:
        return "UNKNOWN_MISSING_MODEL_METADATA"
    if (
        model_name != config.EMBEDDING_MODEL_NAME
        or pipeline_version != config.EMBEDDING_PIPELINE_VERSION
    ):
        return "INCOMPATIBLE_DECLARED_PIPELINE"
    return "DECLARED_COMPATIBLE"


def inspect_database(db_path: str | Path) -> dict[str, Any]:
    """Inspect ``users`` in an existing SQLite database without modifying it."""
    path = Path(db_path)
    if not path.is_file():
        raise FileNotFoundError(path)

    conn = sqlite3.connect(_read_only_uri(path), uri=True)
    try:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(users)")]
        required_columns = {
            "embedding",
            "embedding_dimension",
            "model_name",
            "pipeline_version",
            "template_status",
        }
        missing_required = sorted(required_columns.difference(columns))
        if missing_required:
            raise ValueError(f"users table is missing required columns: {missing_required}")

        optional = [
            name if name in columns else f"NULL AS {name}"
            for name in ("model_sha256", "n_enroll_images", "quality_summary")
        ]
        rows = conn.execute(
            f"""SELECT embedding, embedding_dimension, model_name,
                       pipeline_version, template_status, {', '.join(optional)}
                FROM users ORDER BY rowid"""
        ).fetchall()
    finally:
        conn.close()

    compatibility = Counter()
    parse_errors = Counter()
    numeric = Counter()
    valid_vectors: list[np.ndarray] = []
    fingerprints: Counter[str] = Counter()
    provenance = Counter()
    current_model_sha256 = hashlib.sha256(
        Path(config.ONNX_MODEL_PATH).read_bytes()
    ).hexdigest()

    for (
        raw_embedding, dimension_value, model_name, pipeline_version, status,
        model_sha256, n_enroll_images, quality_summary,
    ) in rows:
        metadata_complete = bool(
            model_sha256 and isinstance(n_enroll_images, int)
            and n_enroll_images > 0 and quality_summary
        )
        if metadata_complete:
            try:
                parsed_quality = json.loads(quality_summary)
                quality_complete = set(parsed_quality) == {
                    "average_quality", "minimum_quality", "maximum_quality"
                }
            except (TypeError, ValueError, json.JSONDecodeError):
                quality_complete = False
            if quality_complete and model_sha256 == current_model_sha256:
                provenance["complete_current_model_metadata"] += 1
            elif quality_complete:
                provenance["complete_other_model_metadata"] += 1
            else:
                provenance["malformed_quality_metadata"] += 1
        else:
            provenance["unknown_or_incomplete"] += 1

        vector, parse_error = _parse_embedding(raw_embedding)
        declared_dimension = _declared_dimension(dimension_value)
        classification = _compatibility_class(
            vector,
            parse_error,
            declared_dimension,
            model_name,
            pipeline_version,
            status,
        )
        compatibility[classification] += 1

        if parse_error:
            parse_errors[parse_error] += 1
            continue

        assert vector is not None
        numeric["finite_nonzero"] += 1
        if np.isclose(np.linalg.norm(vector), 1.0, atol=NORMALIZATION_ATOL):
            numeric["l2_normalized"] += 1
        if declared_dimension == vector.size:
            numeric["declared_dimension_matches_vector"] += 1

        # Float32 little-endian matches the current application's stored
        # embedding representation while keeping raw vectors out of the report.
        fingerprint = hashlib.sha256(vector.astype("<f4").tobytes()).hexdigest()
        fingerprints[fingerprint] += 1
        valid_vectors.append(vector)

    exact_duplicate_groups = sum(1 for count in fingerprints.values() if count > 1)
    exact_duplicate_pairs = sum(count * (count - 1) // 2 for count in fingerprints.values())
    near_duplicate_pairs = 0
    for index, left in enumerate(valid_vectors):
        left_norm = float(np.linalg.norm(left))
        for right in valid_vectors[index + 1 :]:
            if left.shape != right.shape:
                continue
            cosine = float(np.dot(left, right) / (left_norm * np.linalg.norm(right)))
            if cosine > NEAR_DUPLICATE_COSINE and not np.array_equal(left, right):
                near_duplicate_pairs += 1

    provenance_fields = {"model_sha256", "n_enroll_images", "quality_summary"}
    missing_provenance_fields = sorted(provenance_fields.difference(columns))
    unknown_provenance = (
        len(missing_provenance_fields) > 0
        or provenance["unknown_or_incomplete"] > 0
        or provenance["malformed_quality_metadata"] > 0
    )
    return {
        "read_only": True,
        "database_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "schema_columns": sorted(columns),
        "contract": {
            "embedding_dimension": config.EMBEDDING_DIMENSION,
            "model_name": config.EMBEDDING_MODEL_NAME,
            "pipeline_version": config.EMBEDDING_PIPELINE_VERSION,
            "normalization": "L2 with absolute tolerance 1e-4",
        },
        "template_rows": len(rows),
        "numeric_counts": {
            "finite_nonzero": numeric["finite_nonzero"],
            "l2_normalized": numeric["l2_normalized"],
            "declared_dimension_matches_vector": numeric["declared_dimension_matches_vector"],
            "invalid": compatibility["INVALID"],
        },
        "compatibility_counts": dict(sorted(compatibility.items())),
        "parse_error_counts": dict(sorted(parse_errors.items())),
        "duplicate_counts": {
            "exact_duplicate_groups": exact_duplicate_groups,
            "exact_duplicate_pairs": exact_duplicate_pairs,
            "near_duplicate_pairs_above_0_999": near_duplicate_pairs,
        },
        "provenance": {
            "status": "UNKNOWN" if unknown_provenance else "DECLARED_COMPLETE",
            "missing_schema_fields": missing_provenance_fields,
            "counts": {
                "complete_current_model_metadata": provenance["complete_current_model_metadata"],
                "complete_other_model_metadata": provenance["complete_other_model_metadata"],
                "unknown_or_incomplete": provenance["unknown_or_incomplete"],
                "malformed_quality_metadata": provenance["malformed_quality_metadata"],
            },
            "reason": (
                "Nullable schema fields do not establish historical provenance. "
                "No provenance is inferred from dimension or vector content alone."
            ),
        },
        "remediation": "READ_ONLY_INSPECTION_NO_TEMPLATE_OR_SCHEMA_CHANGES",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only biometric-template integrity report")
    parser.add_argument("--db", required=True, help="Existing SQLite database to inspect read-only")
    parser.add_argument("--output", required=True, help="JSON report path; contains aggregate counts only")
    args = parser.parse_args()

    report = inspect_database(args.db)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
