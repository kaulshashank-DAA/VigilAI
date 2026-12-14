import json
from tests.test_workflows import client,matter,upload
from vigil import auth,db

def test_local_gate_covers_data_originals_and_exports(client):
    auth.sessions.clear();auth.failures.clear()
    cid=matter(client);did,_=upload(client,cid)
    password='a private test password'
    auth.set_password(password)
    config=json.loads(auth.config_path().read_text());assert password not in json.dumps(config)
    for path in ['/api/overview',f'/api/cases/{cid}',f'/api/documents/{did}/original',f'/api/cases/{cid}/export',f'/api/cases/{cid}/filing-pack']:
        assert client.get(path).status_code==401
    assert client.get('/',follow_redirects=False).status_code==303
    assert client.get('/login').status_code==200
    assert client.post('/api/auth/login',json={'password':'incorrect'}).status_code==401
    r=client.post('/api/auth/login',json={'password':password});assert r.status_code==200
    assert 'HttpOnly' in r.headers['set-cookie'] and 'SameSite=strict' in r.headers['set-cookie']
    assert client.get(f'/api/documents/{did}/original').status_code==200
    assert client.post('/api/auth/logout',json={}).status_code==200
    assert client.get('/api/overview').status_code==401

def test_throttle_expiry_rotation_and_corruption_fail_closed(client,monkeypatch):
    auth.sessions.clear();auth.failures.clear();auth.set_password('first private password')
    for _ in range(5):assert client.post('/api/auth/login',json={'password':'wrong'}).status_code==401
    assert client.post('/api/auth/login',json={'password':'first private password'}).status_code==429
    auth.failures.clear()
    assert client.post('/api/auth/login',json={'password':'first private password'}).status_code==200
    for s in auth.sessions.values():s['last']-=auth.IDLE+1
    assert client.get('/api/overview').status_code==401
    client.post('/api/auth/login',json={'password':'first private password'})
    auth.set_password('second private password','first private password')
    assert client.get('/api/overview').status_code==401
    auth.config_path().write_text('{broken')
    assert client.get('/api/overview').status_code==503
    assert client.post('/api/auth/login',json={'password':'second private password'}).status_code==503

def test_login_rejects_cross_origin(client):
    auth.sessions.clear();auth.failures.clear();auth.set_password('a private test password')
    assert client.post('/api/auth/login',json={'password':'a private test password'},headers={'Origin':'https://evil.example'}).status_code==403
