import sqlite3
import pytest
from cryptography.exceptions import InvalidTag
from tests.test_workflows import client,matter,upload
from vigil.backup import create,restore

def test_encrypted_backup_roundtrip_and_tamper(client,tmp_path):
    cid=matter(client);did,original=upload(client,cid)
    archive=tmp_path.parent/(tmp_path.name+'.vigilbak');destination=tmp_path.parent/(tmp_path.name+'-restored')
    password='correct horse battery staple'
    result=create(password,archive);assert result['files']>=2
    assert original not in archive.read_bytes()
    with pytest.raises(InvalidTag):restore(archive,'a wrong password',destination)
    assert not destination.exists()
    restored=restore(archive,password,destination);assert not restored['active_database_changed']
    with sqlite3.connect(destination/'vigilai.sqlite3') as c:
        path=c.execute('SELECT path FROM documents WHERE id=?',(did,)).fetchone()[0]
    assert (destination/path).read_bytes()==original
    with pytest.raises(ValueError):restore(archive,password,destination)
    broken=archive.with_suffix('.broken');broken.write_bytes(archive.read_bytes()[:-8])
    with pytest.raises(ValueError):restore(broken,password,destination.with_name(destination.name+'-broken'))
