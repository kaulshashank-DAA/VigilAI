from tests.test_workflows import client
from vigil import auth

def test_native_token_setup_and_password_validation(client,monkeypatch):
    monkeypatch.setenv('VIGIL_DESKTOP_TOKEN','a'*64)
    assert client.get('/api/auth/status').status_code==403
    client.headers['X-Vigil-Desktop']='a'*64
    assert client.post('/api/desktop/setup',json={'password':'short'}).status_code==422
    assert not auth.configured()
    assert client.post('/api/desktop/setup',json={'password':'native-test-password'}).status_code==200
    assert client.get('/api/overview').status_code==401
    assert client.post('/api/desktop/setup',json={'password':'replacement-password'}).status_code==422
    assert client.post('/api/auth/login',json={'password':'native-test-password'}).status_code==200
    assert client.get('/api/desktop/schema').status_code==200
    client.headers['X-Vigil-Desktop']='wrong'
    assert client.get('/api/overview').status_code==403

def test_desktop_backup_requires_native_session(client,tmp_path,monkeypatch):
    assert client.post('/api/desktop/backup',json={'operation':'create','path':str(tmp_path/'x'),'password':'test-password-long'}).status_code==404
    monkeypatch.setenv('VIGIL_DESKTOP_TOKEN','b'*64)
    client.headers['X-Vigil-Desktop']='b'*64
    destination=tmp_path.parent/(tmp_path.name+'.vigilbak')
    destination.write_bytes(b'') # Windows file picker reserves the chosen file.
    assert client.post('/api/desktop/backup',json={'operation':'create','path':str(destination),'password':'test-password-long'}).status_code==200
    recovery=tmp_path.parent/(tmp_path.name+'-recovered')
    assert client.post('/api/desktop/backup',json={'operation':'restore','path':str(destination),'destination':str(recovery),'password':'test-password-long'}).status_code==200
    assert (recovery/'vigilai.sqlite3').is_file()
