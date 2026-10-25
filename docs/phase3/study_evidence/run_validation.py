"""Run source-identical tests in a disposable tree; forbid original DB access."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path('/workspace/AI-Biometric1')
OUT = Path(__file__).resolve().parent
COPY = OUT / 'isolated_checkout'
PYTHON = ROOT / '.venv/bin/python'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def hashes():
    return {str(p.relative_to(ROOT)): sha(p) for folder in ('outputs', 'models')
            for p in (ROOT / folder).rglob('*') if p.is_file()}

if len(sys.argv) == 1:
    tracked = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines()
    extra = ['scripts/template_integrity.py', 'tests/test_template_integrity.py', 'tests/test_g1_enrollment.py', 'scripts/template_migration.py', 'tests/test_template_migration.py', 'scripts/dataset_protocol.py', 'scripts/verification_metrics.py', 'tests/test_dataset_protocol.py', 'tests/test_verification_metrics.py', 'scripts/study_metrics.py', 'scripts/run_experiments.py', 'tests/test_study_metrics.py', 'tests/test_run_experiments.py']
    before = hashes()
    sources_before = {p: sha(ROOT / p) for p in tracked}
    (OUT / 'validation_preflight.json').write_text(json.dumps({
        'tracked_source_hashes_before': sources_before,
        'source_data_and_model_hashes_before': before}, indent=2) + '\n')
    COPY.mkdir(exist_ok=False)
    for relative in tracked + extra:
        path = ROOT / relative
        # No face images, databases or secrets are copied into the test tree.
        if path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.db', '.zip'):
            continue
        target = COPY / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for path in (ROOT / 'models').iterdir():
        if path.is_file():
            target = COPY / 'models' / path.name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(path, target)
    results = {}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(COPY))
    for phase in ('regression',):
        command = [str(PYTHON), str(Path(__file__).resolve()), phase]
        with (OUT / f'{phase}_full_output.txt').open('w') as stream:
            result = subprocess.run(command, cwd=COPY, env=env, stdout=stream, stderr=subprocess.STDOUT)
        after = hashes()
        results[phase] = {'command': command, 'exit_code': result.returncode,
                          'source_data_and_model_hashes_before': before,
                          'source_data_and_model_hashes_after': after,
                          'unchanged': before == after}
        (OUT / 'validation_integrity.json').write_text(json.dumps(results, indent=2) + '\n')
        print(phase, result.returncode, 'source unchanged:', before == after, flush=True)
        if result.returncode or before != after:
            raise SystemExit('Validation stopped; inspect raw output')
    metadata = {'branch': subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip(),
                'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'tracked_source_hashes_before': sources_before,
                'tracked_source_hashes_after': {p: sha(ROOT / p) for p in tracked},
                'new_source_hashes': {p: sha(ROOT / p) for p in extra},
                'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()}}
    (OUT / 'validation_metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    raise SystemExit(0)

sys.path.insert(0, str(COPY))
os.chdir(COPY)
blocked = []

def guard(event, args):
    if event not in ('sqlite3.connect', 'open') or not args:
        return
    if not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    raw = os.fsdecode(args[0])
    if raw.startswith('file:'):
        from urllib.parse import unquote
        raw = unquote(raw[5:].split('?')[0])
    path = Path(raw).resolve()
    if not path.is_relative_to(ROOT):
        return
    mode = args[1] if len(args) > 1 else ''
    flags = args[2] if len(args) > 2 else 0
    if event == 'sqlite3.connect' or any(x in (mode or '') for x in 'wax+') or (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
        blocked.append(event)
        raise PermissionError('G1 guard: original checkout database access or file write forbidden')

sys.addaudithook(guard)
phase = sys.argv[1]
if phase in ('focused', 'regression'):
    from server import database_utils as db
    assert Path(db.__file__).resolve().is_relative_to(COPY)
    db.DB_PATH = str(COPY / 'outputs/test_only.db')
    db.init_db()
    import pytest
    # These three existing tests open an unresolved-provenance Windows sample.
    excluded = ['tests/test_api.py::test_verify_empty_db_returns_no_enrolled_users',
                'tests/test_api.py::test_verify_response_has_required_phase1_fields',
                'tests/test_enrollment.py::test_enroll_rejects_duplicate_user']
    selection = ['tests/test_dataset_protocol.py', 'tests/test_verification_metrics.py', 'tests/test_study_metrics.py', 'tests/test_run_experiments.py'] if phase == 'focused' else ['tests']
    args = selection + ['-vv', '-ra', '-p', 'no:cacheprovider', '--basetemp', str(OUT / f'{phase}_tmp')]
    if phase == 'regression':
        args += ['--deselect=' + test for test in excluded]
    print('pytest arguments:', args, flush=True)
    code = pytest.main(args)
    print('Original-checkout access attempts blocked:', len(blocked))
    raise SystemExit(code or int(bool(blocked)))

from scripts import utils
from server.config import config
import numpy as np
import onnxruntime as ort
ort.set_default_logger_severity(3)
session, name = utils.load_onnx(config.ONNX_MODEL_PATH)
image = np.full((160, 160, 3), 127, dtype=np.uint8)
landmarks = utils.ARCFACE_5PT_TEMPLATE + np.array([20, 20], dtype=np.float32)
aligned = utils.align_face(image, landmarks)
tensor = utils.preprocess_face(aligned, normalization='raw_bgr')
left = utils.get_embedding(session, name, tensor)
right = utils.get_embedding(session, name, tensor)
result = {'input': [{'name': t.name, 'shape': t.shape, 'type': t.type} for t in session.get_inputs()],
          'output': [{'name': t.name, 'shape': t.shape, 'type': t.type} for t in session.get_outputs()],
          'aligned_shape': list(aligned.shape), 'tensor_shape': list(tensor.shape),
          'embedding_dimension': int(left.size), 'embedding_norm': float(np.linalg.norm(left)),
          'finite': bool(np.isfinite(left).all()), 'deterministic_exact': bool(np.array_equal(left, right)),
          'scope': 'Synthetic constant pixels and synthetic landmarks; no face or accuracy evaluation',
          'providers': session.get_providers(), 'blocked_attempts': len(blocked)}
assert result['embedding_dimension'] == config.EMBEDDING_DIMENSION
assert result['finite'] and result['deterministic_exact'] and not blocked
print(json.dumps(result, indent=2))
(OUT / 'runtime.json').write_text(json.dumps(result, indent=2) + '\n')
