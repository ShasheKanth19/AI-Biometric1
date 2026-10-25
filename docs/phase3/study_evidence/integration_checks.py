"""Documented fictional-image smoke check + synthetic-only 1000-draw lifecycle."""
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ORIGINAL = Path('/workspace/AI-Biometric1')
COPY = HERE / 'final_validation/isolated_checkout'
sys.path.insert(0, str(COPY))
blocked = []

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def hashes():
    return {str(p.relative_to(ORIGINAL)): sha(p) for folder in ('outputs', 'models')
            for p in (ORIGINAL / folder).rglob('*') if p.is_file()}

def guard(event, args):
    if event not in ('open', 'sqlite3.connect') or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    from urllib.parse import unquote
    raw = os.fsdecode(args[0])
    if raw.startswith('file:'):
        raw = unquote(raw[5:].split('?')[0])
    if not Path(raw).resolve().is_relative_to(ORIGINAL):
        return
    mode, flags = (args[1] if len(args) > 1 else ''), (args[2] if len(args) > 2 else 0)
    if event == 'sqlite3.connect' or any(c in (mode or '') for c in 'wax+') or (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
        blocked.append(event)
        raise PermissionError('Original checkout write/database access forbidden')

before = hashes()
sys.addaudithook(guard)
from scripts.run_experiments import OpenCVPipeline, run, verify_export
from tests.test_run_experiments import FixturePipeline, study
import cv2
import numpy as np

scratch = HERE / 'synthetic_integration'
scratch.mkdir(mode=0o700)
arguments = study.__wrapped__(scratch)
protocol = json.loads(arguments[4].read_text())
protocol['bootstrap_resamples'] = 1000
arguments[4].write_text(json.dumps(protocol))
development, test = scratch / 'development', scratch / 'test'
run(*arguments[:5], development, pipeline=FixturePipeline())
run(*arguments[:5], test, stage='test', development_run=development, pipeline=FixturePipeline())
verified = verify_export(*arguments[:5], test, development_run=development,
    pipeline=FixturePipeline(), analysis_out=scratch / 'regenerated.json')
assert json.loads((scratch / 'regenerated.json').read_text()) == json.loads((test / 'analysis.json').read_text())

pipeline = OpenCVPipeline()
portrait = ORIGINAL / 'examples/five_person_demo/synthetic_demo_person_01/enroll_1.png'
portrait_before = sha(portrait)
observations = []
for aligned, quality in [(False, False), (True, False), (True, True)]:
    first = pipeline.extract(portrait, aligned, quality)
    second = pipeline.extract(portrait, aligned, quality)
    vector = first['embedding']
    observations.append({'aligned': aligned, 'quality_gate': quality, 'reason': first['reason'],
        'eligible': vector is not None, 'embedding_dimension': int(vector.size) if vector is not None else None,
        'norm': float(np.linalg.norm(vector)) if vector is not None else None,
        'repeat_exact': bool(np.array_equal(vector, second['embedding'])) if vector is not None else None})
    assert vector is not None and vector.size == 128 and np.isfinite(vector).all()
    assert np.array_equal(vector, second['embedding'])
blank = scratch / 'blank.png'
cv2.imwrite(str(blank), np.full((300, 300, 3), 127, dtype=np.uint8))
blank_result = pipeline.extract(blank, True, True)
assert blank_result['embedding'] is None
after = hashes()
assert before == after and portrait_before == sha(portrait) and not blocked
report = {'scope': 'SOFTWARE VALIDATION ONLY: fictional demo portrait; synthetic nonimage study fixture',
          'portrait_provenance_reference': 'examples/five_person_demo/README.md: AI-generated fictional adults',
          'portrait_sha256_before': portrait_before, 'portrait_sha256_after': sha(portrait),
          'model_backed_smoke': observations, 'blank_rejection': blank_result['reason'],
          'synthetic_lifecycle': {'bootstrap_draws': 1000, 'variants': 7, 'verification': verified,
              'regenerated_analysis_identical': True, 'accuracy_claim': 'NONE'},
          'source_before': before, 'source_after': after, 'blocked_attempts': len(blocked),
          'pipeline_fingerprint': pipeline.fingerprint()}
(HERE / 'integration_checks.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'smoke': observations, 'blank_rejection': blank_result['reason'],
                  'synthetic_lifecycle_verified': verified['valid'], 'sources_unchanged': before == after}, indent=2))
