"""G0 audit adapter: evidence outside checkout; tests only in an isolated copy.

The plan's original g0_audit.py was not supplied. This is a new audit harness,
not a recovered original. No application source or production DB is changed.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys

ROOT = Path('/workspace/AI-Biometric1')
OUT = Path(__file__).resolve().parent
COPY = OUT / 'isolated_checkout'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()

def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2) + '\n')

def db_hashes():
    return {p.name: sha(p) for p in sorted((ROOT / 'outputs').glob('embeddings.db*')) if p.is_file()}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--skip-tests', action='store_true')
    args = parser.parse_args()
    before = db_hashes()
    tracked = git('ls-files').splitlines()
    metadata = {
        'commit': git('rev-parse', 'HEAD'), 'branch': git('branch', '--show-current'),
        'status': git('status', '--porcelain=v1'), 'history': git('log', '-15', '--oneline'),
        'stash': git('stash', 'list'), 'remote': 'github.com/ShasheKanth19/AI-Biometric1',
        'python': sys.version, 'platform': platform.platform(),
        'seed': 0, 'test_mode': 'isolated identical source copy, fresh initialized DB',
        'original_harness_supplied': False,
        'tracked_sensitive_files': [p for p in tracked if Path(p).suffix.lower() in
             {'.db','.sqlite','.sqlite3','.onnx','.caffemodel','.jpg','.png','.jpeg','.env','.pem','.key'} or Path(p).name.startswith('.env')],
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()},
        'model_sha256': {p.name: sha(p) for p in sorted((ROOT / 'models').iterdir()) if p.is_file()},
    }
    save('metadata.json', metadata)
    save('source_hashes_before.json', {p: sha(ROOT / p) for p in tracked})
    save('production_db_before.json', before)
    # Production inspection is explicitly read-only; credentials are never selected.
    import numpy as np
    connection = sqlite3.connect((ROOT / 'outputs/embeddings.db').as_uri() + '?mode=ro', uri=True)
    connection.execute('PRAGMA query_only=ON')
    schema = connection.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
    counts = {name: connection.execute('SELECT count(*) FROM "' + name.replace('"','""') + '"').fetchone()[0] for name, _ in schema}
    rows = connection.execute('SELECT user_id,embedding,embedding_dimension,model_name,pipeline_version,template_status FROM users ORDER BY user_id').fetchall()
    summaries, vectors = [], []
    for i, (_, raw, dim, model, pipeline, status) in enumerate(rows, 1):
        pid = f'P{i:03d}'
        try:
            v = np.asarray(json.loads(raw), dtype=np.float32)
            valid = v.ndim == 1 and np.isfinite(v).all()
            norm = float(np.linalg.norm(v)) if valid else None
            fingerprint = hashlib.sha256(v.astype('<f4').tobytes()).hexdigest()
        except (TypeError, ValueError):
            v, valid, norm, fingerprint = np.array([]), False, None, None
        compatible = bool(status == 'ACTIVE' and dim == 128 and len(v) == 128 and valid and norm and model == 'opencv_sface_2021dec' and pipeline == 'sface_5pt_aligned_raw_bgr_v1')
        summaries.append({'subject': pid, 'stored_dimension': dim, 'actual_dimension': len(v), 'norm': norm,
                          'finite': bool(valid), 'model': model, 'pipeline': pipeline, 'status': status,
                          'fingerprint': fingerprint, 'compatible': compatible})
        vectors.append(v)
    duplicates, near, pairs = [], [], 0
    for i, a in enumerate(vectors):
        for j in range(i+1, len(vectors)):
            b = vectors[j]
            if a.ndim != 1 or a.shape != b.shape or not a.size or not np.isfinite(a).all() or not np.isfinite(b).all() or not np.linalg.norm(a) or not np.linalg.norm(b):
                continue
            pairs += 1
            cosine = float(np.dot(a.astype(float), b.astype(float)) / (np.linalg.norm(a.astype(float)) * np.linalg.norm(b.astype(float))))
            record = {'pair': [f'P{i+1:03d}', f'P{j+1:03d}'], 'cosine': cosine}
            if np.array_equal(a,b): duplicates.append(record)
            if cosine > 0.999: near.append(record)
    connection.close()
    save('database_readonly.json', {'schema': schema, 'counts': counts, 'templates': summaries,
          'comparable_pairs': pairs, 'exact_duplicates': duplicates, 'near_duplicates_gt_0_999': near,
          'scope': 'cloud-instance database only; user Windows DB not accessible'})
    indicators = {'original_test_isolation': 'PARTIAL: DB fixture isolated, default API clients are not',
                  'copy': str(COPY), 'production_db': str(ROOT / 'outputs/embeddings.db'),
                  'full_audit_safe_strategy': 'identical tracked-source copy; fresh local DB; sqlite production-path guard; original-file-write guard',
                  'production_db_unchanged': before == db_hashes(),
                  'skip_tests': args.skip_tests}
    save('preflight.json', indicators)
    print(json.dumps(indicators, indent=2))
    if args.skip_tests:
        return 0
    if COPY.exists():
        raise SystemExit('Refusing to overwrite an existing isolated checkout')
    COPY.mkdir()
    for relative in tracked:
        target = COPY / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target)
    for path in (ROOT / 'models').iterdir():
        if path.is_file() and not (COPY / 'models' / path.name).exists():
            shutil.copy2(path, COPY / 'models' / path.name)
    save('copy_verification.json', {p: sha(ROOT / p) == sha(COPY / p) for p in tracked})
    child_env = os.environ.copy()
    child_env['PYTHONDONTWRITEBYTECODE'] = '1'
    child_env['PYTHONPATH'] = str(COPY)
    # Initialize ONLY the isolated fresh DB, not a copy of participant data.
    initialize = "from server.database_utils import init_db,DB_PATH; from pathlib import Path; assert Path(DB_PATH).resolve().is_relative_to(Path.cwd()); init_db(); print('Fresh isolated test DB initialized')"
    subprocess.run([sys.executable, '-c', initialize], cwd=COPY, env=child_env, check=True)
    for phase, command, filename in [
        ('pytest', [sys.executable, str(OUT / 'isolated_runner.py'), 'pytest'], 'pytest_full_output.txt'),
        ('runtime', [sys.executable, str(OUT / 'isolated_runner.py'), 'runtime'], 'runtime_full_output.txt'),
    ]:
        baseline = db_hashes()
        with (OUT / filename).open('w') as stream:
            result = subprocess.run(command, cwd=COPY, env=child_env, stdout=stream, stderr=subprocess.STDOUT)
        save(f'{phase}_integrity.json', {'exit_code': result.returncode,
             'production_before': baseline, 'production_after': db_hashes(),
             'production_unchanged': baseline == db_hashes()})
        print(phase, 'exit_code', result.returncode, 'production_unchanged', baseline == db_hashes())
        if baseline != db_hashes():
            raise SystemExit('STOP: production database changed')
    save('source_hashes_after.json', {p: sha(ROOT / p) for p in tracked})
    save('production_db_after.json', db_hashes())
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
