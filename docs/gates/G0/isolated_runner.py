"""Run unchanged project code in the audit copy, with production access guards."""
import json
import os
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
COPY = HERE / 'isolated_checkout'
ORIGINAL = Path('/workspace/AI-Biometric1')
sys.path.insert(0, str(COPY))
os.chdir(COPY)
blocked = []

def guard(event, args):
    if event not in ('sqlite3.connect', 'open') or not args:
        return
    value = args[0]
    if not isinstance(value, (str, bytes, os.PathLike)):
        return
    path = os.fsdecode(value)
    if path.startswith('file:'):
        path = path[5:].split('?')[0]
    if not Path(path).resolve().is_relative_to(ORIGINAL):
        return
    if event == 'sqlite3.connect':
        blocked.append(event)
        raise PermissionError('G0 guard: original checkout DB access forbidden in child')
    mode = args[1] if len(args) > 1 else ''
    flags = args[2] if len(args) > 2 else 0
    if any(c in (mode or '') for c in 'wax+') or (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
        blocked.append(event)
        raise PermissionError('G0 guard: original checkout file writes forbidden')

sys.addaudithook(guard)

if sys.argv[1] == 'pytest':
    import pytest
    print('G0: unchanged source in isolated copy; fresh initialized DB; original DB access blocked.', flush=True)
    status = pytest.main(['tests', '-vv', '-ra', '-p', 'no:cacheprovider', '--basetemp', str(HERE / 'pytest_tmp')])
    print('G0 guard blocked attempts:', len(blocked))
    raise SystemExit(status)

import cv2
import numpy as np
import onnxruntime as ort
from fastapi.testclient import TestClient
from scripts import utils
from scripts.quality_assessment import assess_image_quality
from server import database_utils as db
from server.config import config
from server import app as api

assert Path(api.__file__).resolve().is_relative_to(COPY)
db.DB_PATH = str(COPY / 'outputs/g0_runtime.db')
config.DB_PATH = db.DB_PATH
np.random.seed(0)
results = {'scope': 'five synthetic identities only; not consented research participants', 'n_subjects': 5,
           'n_images': 20, 'routes': [], 'quality_observations': [], 'guard_blocked_attempts': 0}
ort.set_default_logger_severity(3)

def fields(data):
    # Minimal protobuf wire reader for graph metadata; does not execute a model.
    pos = 0
    def varint():
        nonlocal pos
        v, shift = 0, 0
        while True:
            b = data[pos]; pos += 1
            v |= (b & 127) << shift
            if b < 128: return v
            shift += 7
    while pos < len(data):
        key = varint(); number, wire = key >> 3, key & 7
        if wire == 0: value = varint()
        elif wire == 1: value = data[pos:pos+8]; pos += 8
        elif wire == 2:
            n = varint(); value = data[pos:pos+n]; pos += n
        elif wire == 5: value = data[pos:pos+4]; pos += 4
        else: raise ValueError('Unsupported protobuf wire type')
        yield number, wire, value

graph = next(v for n,w,v in fields(Path(config.ONNX_MODEL_PATH).read_bytes()) if n == 7)
nodes, scalars = [], {}
for n,w,v in fields(graph):
    if n == 1 and len(nodes) < 5:
        f = list(fields(v))
        nodes.append({'op': next(x.decode() for k,_,x in f if k == 4),
                      'inputs': [x.decode() for k,_,x in f if k == 1],
                      'outputs': [x.decode() for k,_,x in f if k == 2]})
    if n == 5:
        f = list(fields(v)); name = next((x.decode() for k,_,x in f if k == 8), '')
        if name in ('scalar_op1', 'scalar_op2'):
            vals = []
            for k,wire,x in f:
                if k == 4 and wire == 5: vals.append(struct.unpack('<f',x)[0])
                elif k in (4,9) and wire == 2: vals.extend(struct.unpack('<'+'f'*(len(x)//4),x))
            scalars[name] = vals
results['recognizer_graph_first_nodes'] = nodes
results['recognizer_graph_normalization_constants'] = scalars

def record(route, response, expected):
    results['routes'].append({'route': route, 'status': response.status_code, 'expected': expected})
    assert response.status_code == expected, (route, response.status_code)
    return response.json() if response.headers.get('content-type','').startswith('application/json') else None

with TestClient(api.app, raise_server_exceptions=False) as client:
    results['onnx_inputs'] = [{'name': t.name, 'shape': t.shape, 'dtype': t.type} for t in api.sess.get_inputs()]
    results['onnx_outputs'] = [{'name': t.name, 'shape': t.shape, 'dtype': t.type} for t in api.sess.get_outputs()]
    results['providers'] = api.sess.get_providers()
    results['loaded_detectors'] = {'ssd': api.detector is not None, 'yunet': api.landmark_detector is not None}
    record('/', client.get('/'), 200)
    openapi = record('/openapi.json', client.get('/openapi.json'), 200)
    results['openapi_paths'] = openapi['paths']
    record('/users', client.get('/users'), 200)
    record('/login unauthenticated', client.post('/login',json={'username':'P900','password':'wrong-password'}),401)
    record('/register_admin short password',client.post('/register_admin',json={'username':'P900','password':'short'}),400)
    record('/users/nonexistent unauthenticated',client.delete('/users/P999'),404)
    portraits = []
    for subject in range(1,6):
        directory = COPY / 'examples/five_person_demo' / f'synthetic_demo_person_{subject:02d}'
        files = [directory / f'enroll_{i}.png' for i in range(1,4)] + [directory / 'verify.png']
        portraits.append(files)
        for i,p in enumerate(files):
            im = cv2.imread(str(p))
            metrics,_ = assess_image_quality(im,api.detector)
            results['quality_observations'].append({'subject':f'P{subject:03d}','role':'enroll' if i<3 else 'probe',
                 'sample':i+1,'shape':list(im.shape),**metrics})
        p=files[0]
        checked=record('/check-image unauthenticated',client.post('/check-image',files={'image':('sample.png',p.read_bytes(),'image/png')}),200)
        assert checked['status']=='PASS'
        enrolled=record('/enroll unauthenticated',client.post('/enroll',data={'user_id':f'P{subject:03d}'},
            files=[('images',(f'{i}.png',p.read_bytes(),'image/png')) for i,p in enumerate(files[:3])]),200)
        assert enrolled['embedding_dimension']==128 and enrolled['images_used']==3
    # Repeat the whole landmark/alignment/inference path without exporting vectors.
    im=cv2.imread(str(portraits[0][0]))
    repeated=[]
    for _ in range(2):
        found=utils.detect_face_with_landmarks(im,api.landmark_detector)
        crop=utils.align_face(im,found[1])
        repeated.append(utils.get_embedding(api.sess,api.input_name,utils.preprocess_face(crop,normalization='raw_bgr')))
    private = HERE / 'private'; private.mkdir(exist_ok=True)
    cv2.imwrite(str(private/'aligned_synthetic_crop.png'),crop)
    results['determinism']={'exact_equal':bool(np.array_equal(*repeated)),
        'max_abs_difference':float(np.max(np.abs(repeated[0]-repeated[1]))),
        'tolerance':1e-7,'dimension':int(repeated[0].size),'norm':float(np.linalg.norm(repeated[0])),
        'self_similarity':utils.compute_similarity(repeated[0],repeated[0]),'aligned_shape':list(crop.shape)}
    results['verification_synthetic'] = []
    for subject,files in enumerate(portraits,1):
        response=client.post('/verify',files={'image':('probe.png',files[3].read_bytes(),'image/png')})
        body=record('/verify unauthenticated',response,200)
        results['verification_synthetic'].append({'subject':f'P{subject:03d}', 'correct_top1':body['best_match']['user_id']==f'P{subject:03d}',
            **{key:body[key] for key in ('authentication_decision','authentication_reason','top1_similarity','margin_score','confidence_score','active_template_count')}})
    ok,blank=cv2.imencode('.png',np.full((300,300,3),127,dtype=np.uint8))
    result=record('/verify blank',client.post('/verify',files={'image':('blank.png',blank.tobytes(),'image/png')}),400)
    results['blank_rejection']=result
    for subject in (1,2):
        f=portraits[subject-1][0]
        # Count gates and duplicate gate only; no production data are used.
        route='/enroll one photo' if subject==1 else '/enroll duplicate compatible ID'
        files=[('images',('sample.png',f.read_bytes(),'image/png'))]*(1 if subject==1 else 3)
        record(route,client.post('/enroll',data={'user_id':f'P{subject:03d}'},files=files),400 if subject==1 else 409)
    record('/users/P005 unauthenticated',client.delete('/users/P005'),200)
    corrupt=client.post('/verify',files={'image':('corrupt.png',b'not an image','image/png')})
    results['nonempty_corrupt_upload']={'status':corrupt.status_code,'detail':corrupt.json()}
    empty=client.post('/verify',files={'image':('empty.png',b'','image/png')})
    results['zero_byte_upload']={'status':empty.status_code,'body':empty.text[:200]}
results['guard_blocked_attempts']=len(blocked)
(HERE/'runtime_results.json').write_text(json.dumps(results,indent=2)+'\n')
print('Runtime audit completed; structured scalar-only evidence: runtime_results.json')
