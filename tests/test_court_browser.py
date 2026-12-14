import json
import pytest
from fastapi import HTTPException
from tests.test_workflows import client,matter
from vigil import db,court_browser as court
from vigil.workspace_tools import Workspace

CNR='ZZZZ000000000001'

@pytest.fixture(autouse=True)
def isolated_jobs():
    court.active.clear()
    yield
    court.active.clear()

def no_browser(monkeypatch):
    monkeypatch.setattr(court,'edge',lambda:'edge.exe')
    class Thread:
        def __init__(self,*args,**kwargs):pass
        def start(self):pass
    monkeypatch.setattr(court.threading,'Thread',Thread)

def test_start_is_scoped_and_records_cnr(client,monkeypatch):
    no_browser(monkeypatch)
    cid=matter(client);other=matter(client,'Other matter')
    first=client.post(f'/api/cases/{cid}/ecourts/retrieve',json={'cnr':CNR})
    assert first.status_code==200
    jid=first.json()['id']
    assert court.start(cid,CNR)['id']==jid
    assert court.latest(other)['status']=='not_started'
    assert client.get(f'/api/cases/{cid}/ecourts').json()['cnr']==CNR
    assert client.post(f'/api/cases/{other}/ecourts/retrieve',json={'cnr':CNR}).status_code==422
    court.active.clear()
    assert court.latest(cid)['status']=='interrupted'

def test_invalid_cnr_and_missing_matter_never_start_browser(client,monkeypatch):
    no_browser(monkeypatch)
    assert client.post('/api/cases/98765/ecourts/retrieve',json={'cnr':CNR}).status_code==404
    assert client.post(f'/api/cases/{matter(client)}/ecourts/retrieve',json={'cnr':'https://localhost/'}).status_code==422

def test_blocked_index_starts_official_capture(client,monkeypatch):
    from vigil import case_lookup
    cid=matter(client);calls=[]
    monkeypatch.setattr(case_lookup,'lookup',lambda *args:{'status':'unavailable','http_status':403})
    monkeypatch.setattr(court,'start',lambda cid,cnr:calls.append((cid,cnr)) or {'status':'waiting_for_captcha'})
    result=Workspace(cid).call('lookup_case_record',{'cnr':CNR})
    assert calls==[(cid,CNR)]
    assert result['official_retrieval']['status']=='waiting_for_captcha'

def test_match_requires_cnr_and_case_content():
    assert court.matches('Case Details\nZZZZ00 0000000001',CNR)
    assert not court.matches('Enter CNR '+CNR,CNR)
    assert not court.matches('Case Status OTHER030101032025',CNR)

def test_order_response_does_not_require_client_added_status():
    assert court.order_url({'order':'orders/example.pdf','app_token':'synthetic'})==court.SEARCH+'orders/example.pdf'
    for value in ({'status':False,'order':'orders/example.pdf'},{'errormsg':'Expired','order':'orders/example.pdf'},{'app_token':'x'},{'order':'https://example.com/order.pdf'}):
        with pytest.raises((ValueError,HTTPException)):court.order_url(value)

def test_legacy_failed_orders_report_partial(client):
    cid=matter(client)
    with db.connect() as c:
        c.execute('INSERT INTO court_retrievals(case_id,cnr,status,details,created_at,updated_at) VALUES(?,?,?,?,?,?)',(cid,CNR,'complete',json.dumps({'document_ids':[1],'warnings':['Order download failed']}),db.now(),db.now()))
    assert court.latest(cid)['status']=='partial'

def test_capture_preserves_text_and_provenance(client):
    cid=matter(client)
    class Locator:
        def inner_text(self):return 'Case Details\n'+CNR+'\nFiling Number 123\nSynthetic fixture only'
        def evaluate_all(self,*args):return []
        def count(self):return 0
    class Page:
        url=court.SEARCH
        def locator(self,*args):return Locator()
        def emulate_media(self,**kwargs):pass
        def pdf(self,**kwargs):raise RuntimeError('Printing unavailable')
    result=court.capture(Page(),cid,CNR)
    did=result['document_ids'][0]
    with db.connect() as c:
        doc=c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()
        origin=c.execute('SELECT * FROM document_origins WHERE document_id=?',(did,)).fetchone()
        assert doc['case_id']==cid and CNR in doc['text'] and doc['name'].endswith('.txt')
        assert origin['method']=='official_browser_capture'
        assert json.loads(origin['details'])['sha256']==doc['sha256']
    assert Workspace(cid).call('read_document',{'document_id':did,'page':1})['reference']==f'D:{did}:p1'
    Page.url='https://example.com/'
    with pytest.raises(HTTPException):court.capture(Page(),cid,CNR)

def test_wrong_cnr_is_not_imported(client):
    class Page:
        url=court.SEARCH
        def locator(self,*args):return self
        def inner_text(self):return 'Case Details of another CNR'
    cid=matter(client)
    with pytest.raises(ValueError,match='No matching'):court.capture(Page(),cid,CNR)
    with db.connect() as c:assert c.execute('SELECT count(*) FROM documents WHERE case_id=?',(cid,)).fetchone()[0]==0
