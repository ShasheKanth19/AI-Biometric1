"""G1 structural audit. Never initialize the application or write to its DB.

The output directory contains a PRIVATE SQLite backup, including credentials
and embeddings. Do not commit or distribute it. JSON reports omit identities,
vectors and credentials. No remediation or schema changes are performed.
"""
import argparse
import ast
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import sys


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def database_hashes(source):
    return {p.name: sha256(p) for p in
            [source, Path(str(source) + '-wal'), Path(str(source) + '-shm'),
             Path(str(source) + '-journal')] if p.is_file()}


def read_contract(repo):
    names = {'EMBEDDING_DIMENSION', 'EMBEDDING_MODEL_NAME', 'EMBEDDING_PIPELINE_VERSION'}
    result = {}
    tree = ast.parse((repo / 'server/config.py').read_text())
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == 'Config':
            for item in node.body:
                if isinstance(item, ast.Assign):
                    for target in item.targets:
                        if isinstance(target, ast.Name) and target.id in names:
                            result[target.id] = ast.literal_eval(item.value)
    if set(result) != names:
        raise ValueError('Cannot determine literal embedding contract from Config')
    return result


def decode_vector(raw):
    try:
        values = json.loads(raw)
        if not isinstance(values, list) or not values:
            return None, 'NOT_NONEMPTY_VECTOR'
        if any(type(x) not in (int, float) for x in values):
            return None, 'NONNUMERIC_OR_NESTED'
        vector = tuple(float(x) for x in values)
        if not all(math.isfinite(x) for x in vector):
            return None, 'NONFINITE'
        norm = math.hypot(*vector)
        if not math.isfinite(norm) or norm == 0:
            return None, 'ZERO_OR_OVERFLOW_NORM'
        return vector, None
    except (TypeError, ValueError, OverflowError):
        return None, 'INVALID_JSON_OR_NUMBER'


def inspect_database(path, contract):
    """Read-only, deterministic summaries; P-IDs identify rows, not people."""
    connection = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        connection.execute('PRAGMA query_only=ON')
        integrity = [r[0] for r in connection.execute('PRAGMA integrity_check')]
        columns = [r[1] for r in connection.execute('PRAGMA table_info(users)')]
        if not {'user_id', 'embedding'} <= set(columns):
            raise ValueError('Missing users table or required columns')
        fields = ['embedding', 'embedding_dimension', 'model_name',
                  'pipeline_version', 'template_status', 'model_sha256',
                  'n_enroll_images', 'quality_summary', 'created_at']
        projection = ','.join('"' + f + '"' if f in columns else 'NULL' for f in fields)
        raw_rows = connection.execute(f'SELECT {projection} FROM users ORDER BY user_id').fetchall()
    finally:
        connection.close()
    summaries, vectors = [], []
    expected = contract['EMBEDDING_DIMENSION']
    for index, values in enumerate(raw_rows, 1):
        row = dict(zip(fields, values))
        vector, error = decode_vector(row['embedding'])
        dim = len(vector) if vector else None
        norm = math.hypot(*vector) if vector else None
        normalized = norm is not None and abs(norm - 1.0) <= 1e-3
        metadata_known = all(row[f] not in (None, '') for f in
                             ('embedding_dimension', 'model_name', 'pipeline_version', 'template_status'))
        declared_contract = bool(metadata_known and row['embedding_dimension'] == expected
                                 and row['model_name'] == contract['EMBEDDING_MODEL_NAME']
                                 and row['pipeline_version'] == contract['EMBEDDING_PIPELINE_VERSION']
                                 and row['template_status'] == 'ACTIVE')
        if error:
            classification = 'INVALID'
        elif dim == 512 and expected != 512:
            classification = 'LEGACY_DIMENSION'
        elif dim != expected:
            classification = 'INCOMPATIBLE_DIMENSION'
        elif not normalized:
            classification = 'NOT_UNIT_NORMALIZED'
        elif not metadata_known:
            classification = 'METADATA_UNKNOWN'
        elif not declared_contract:
            classification = 'METADATA_MISMATCH_OR_INACTIVE'
        else:
            classification = 'COMPATIBLE_DECLARED'
        summaries.append({
            'row_id': f'P{index:03d}', 'classification': classification,
            'actual_dimension': dim, 'stored_dimension': row['embedding_dimension'],
            'numeric_error': error, 'norm': norm, 'unit_norm_tolerance_1e_3': normalized,
            'stored_active': row['template_status'] == 'ACTIVE',
            'declared_contract_matches': declared_contract,
            'missing_metadata': [f for f in fields[1:] if row[f] in (None, '')],
            # Presence alone cannot establish that the recorded hash is genuine.
            'model_hash_linkage': 'UNVERIFIED' if row['model_sha256'] else 'UNKNOWN',
            'consent_and_source_provenance': 'UNKNOWN',
        })
        vectors.append(vector)
    exact, near = [], []
    for i, left in enumerate(vectors):
        for j in range(i + 1, len(vectors)):
            right = vectors[j]
            if left is None or right is None or len(left) != len(right):
                continue
            pair = [summaries[i]['row_id'], summaries[j]['row_id']]
            if left == right:
                exact.append(pair)
            left_norm, right_norm = math.hypot(*left), math.hypot(*right)
            cosine = sum((a / left_norm) * (b / right_norm)
                         for a, b in zip(left, right))
            if cosine > 0.999:
                near.append({'pair': pair, 'cosine': max(-1.0, min(1.0, cosine))})
    return {'sqlite_integrity_check': integrity, 'columns': columns,
            'row_count': len(summaries),
            'classification_counts': dict(Counter(r['classification'] for r in summaries)),
            'declared_active_count': sum(r['stored_active'] for r in summaries),
            'model_hash_linkage_unknown_count': sum(r['model_hash_linkage'] == 'UNKNOWN' for r in summaries),
            'templates': summaries, 'exact_duplicate_pairs': exact,
            'near_duplicate_pairs_gt_0_999_including_exact': near,
            'audit_only_cutoffs': {'unit_norm_absolute_tolerance': 1e-3, 'near_duplicate_cosine': 0.999},
            'remediation': 'NONE; no approved remediation applied',
            'privacy': 'P-IDs are row labels only; no identity or enrollment provenance inferred'}


def audit(repo, source, output):
    repo, source, output = (Path(p).resolve() for p in (repo, source, output))
    if not source.is_file():
        raise ValueError('Source database must already exist')
    if output == source.parent or output.is_relative_to(source.parent):
        raise ValueError('Use an isolated output directory outside the source DB directory')
    contract = read_contract(repo)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    destination = output / 'private_snapshot.db'
    before = database_hashes(source)
    (output / 'source_before.json').write_text(json.dumps(before, indent=2) + '\n')
    try:
        reader = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            reader.execute('PRAGMA query_only=ON')
            with sqlite3.connect(destination) as writer:
                reader.backup(writer)
        finally:
            reader.close()
        os.chmod(destination, 0o600)
        copy_before = sha256(destination)
        report = inspect_database(destination, contract)
        copy_after = sha256(destination)
        report.update({'source': str(source), 'copy': str(destination), 'contract': contract,
                       'copy_sha256_before': copy_before, 'copy_sha256_after': copy_after,
                       'copy_unchanged': copy_before == copy_after,
                       'scope': 'Supplied repository and database only; no claims about other checkouts',
                       'python': sys.version, 'sqlite': sqlite3.sqlite_version,
                       'config_sha256': sha256(repo / 'server/config.py'),
                       'model_artifact_sha256': {
                           p.name: sha256(p) for p in sorted((repo / 'models').glob('*'))
                           if p.is_file() and p.suffix == '.onnx'}})
    finally:
        after = database_hashes(source)
        (output / 'source_after.json').write_text(json.dumps(after, indent=2) + '\n')
    report.update({'source_hashes_before': before, 'source_hashes_after': after,
                   'source_unchanged': before == after})
    (output / 'template_integrity.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    if before != after or copy_before != copy_after:
        raise RuntimeError('Database bytes changed; stop and inspect evidence')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    result = audit(args.repo, args.source, args.out)
    print(json.dumps({k: result[k] for k in ('row_count', 'classification_counts',
                                            'source_unchanged', 'copy_unchanged')}, indent=2))


if __name__ == '__main__':
    main()
