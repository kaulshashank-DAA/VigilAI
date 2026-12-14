"""Exercise the built executable using synthetic records in an isolated folder."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import requests
import pymupdf

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
folder = Path(tempfile.mkdtemp(prefix='windows-smoke-', dir=root / 'tmp'))
os.environ['VIGIL_DATA'] = str(folder)
from vigil import db
from vigil.auth import set_password
db.init()
password = secrets.token_urlsafe(24)
set_password(password)
exe = root / 'dist' / 'VigilAI' / 'VigilAI.exe'
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    port = probe.getsockname()[1]
base = f'http://127.0.0.1:{port}'
log = (folder / 'server.log').open('w', encoding='utf-8')
env = {k:v for k,v in os.environ.items() if k not in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','GEMINI_API_KEY','NVIDIA_API_KEY')}

def start():
    proc = subprocess.Popen([str(exe), '--data-dir', str(folder), '--port', str(port), '--no-browser'], env=env, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(120):
        if proc.poll() is not None:
            raise AssertionError('Executable exited: ' + (folder / 'server.log').read_text())
        try:
            if requests.get(base + '/api/auth/status', timeout=1).status_code == 200:
                return proc
        except requests.RequestException:
            pass
        time.sleep(.5)
    proc.terminate()
    proc.wait(timeout=15)
    raise AssertionError('Executable did not become ready')

def login():
    client = requests.Session()
    client.headers['X-Vigil-Local'] = '1'
    r = client.post(base + '/api/auth/login', json={'password':password})
    assert r.status_code == 200, r.text
    return client

proc = None
try:
    proc = start()
    assert requests.get(base + '/api/overview').status_code == 401
    client = login()
    assert client.get(base + '/').status_code == 200
    assert client.get(base + '/workspace-ai.js').status_code == 200
    cid = client.post(base + '/api/cases', json={'title':'Synthetic Windows release test','number':'TEST'}).json()['id']
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((50,80), 'NOTICE TO APPEAR', fontsize=24)
    original = page.get_pixmap(dpi=150).tobytes('png')
    pdf.close()
    response = client.post(base + f'/api/cases/{cid}/documents', files={'file':('notice.png',original,'image/png')})
    assert response.status_code == 200, response.text
    did = response.json()['id']
    response = client.post(base + f'/api/documents/{did}/pages/1/ocr', json={'languages':['eng']}, timeout=120)
    assert response.status_code == 200, response.text
    assert 'NOTICE TO APPEAR' in response.json()['candidate'], response.text
    assert client.get(base + f'/api/documents/{did}/original').content == original
    assert client.get(base + f'/api/cases/{cid}/export').status_code == 200
    proc.terminate(); proc.wait(timeout=15); proc = None
    proc = start()
    client = login()
    assert client.get(base + f'/api/documents/{did}/original').content == original
    assert client.get(base + f'/api/cases/{cid}').status_code == 200
    checked = subprocess.run([str(exe), '--data-dir', str(folder), '--update', '--check'], env=env, capture_output=True, text=True, timeout=60)
    assert checked.returncode == 0, checked.stderr
    assert 'target_day' in json.loads(checked.stdout)
    result = {'passed':True,'checks':['password gate','static assets','create matter','upload','frozen OCR worker','original preserved','export','restart persistence','update check'],'synthetic_data':str(folder)}
    (root / 'tmp' / 'windows-smoke.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))
finally:
    if proc is not None:
        proc.terminate(); proc.wait(timeout=15)
    log.close()
