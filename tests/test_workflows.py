import hashlib
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from vigil import db
from vigil.app import app
from vigil.corpus import ingest_item,import_pdf

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DATA',tmp_path)
    db.init()
    with TestClient(app,headers={'X-Vigil-Local':'1'}) as c: yield c

def matter(c,title='Example matter'):
    r=c.post('/api/cases',json={'title':title,'number':'TEST/1'})
    assert r.status_code==200,r.text
    return r.json()['id']

def upload(c,cid):
    data=b'A dated statement supplied as evidence, pending verification against the original case record.'
    r=c.post(f'/api/cases/{cid}/documents',files={'file':('evidence.txt',data,'text/plain')})
    assert r.status_code==200,r.text
    return r.json()['id'],data

def test_case_upload_references_notice_and_export(client):
    cid=matter(client);did,data=upload(client,cid)
    duplicate=client.post(f'/api/cases/{cid}/documents',files={'file':('renamed.txt',data)})
    assert duplicate.json()['duplicate'] is True
    assert client.get(f'/api/documents/{did}').json()['sha256']==hashlib.sha256(data).hexdigest()
    lawyer=client.post(f'/api/cases/{cid}/people',json={'name':'Test advocate','role':'Own counsel','organisation':'Test chambers'}).json()['id']
    r=client.post(f'/api/cases/{cid}/entries',json={'kind':'Statement','title':'Account of event','detail':'Verify against records','event_date':'2026-01-01','person_id':lawyer,'document_id':did,'page':1})
    assert r.status_code==200,r.text
    entry=client.get(f'/api/cases/{cid}').json()['entries'][0]
    assert entry['event_date']=='2026-01-01' and entry['title']=='Account of event'
    draft=client.post(f'/api/cases/{cid}/drafts',json={'title':'Request documents','lawyer_id':lawyer,'recipient':'Test recipient','facts':'See document 1 page 1','relief':'Supply legible copies'})
    assert draft.status_code==200
    assert 'NOT ISSUED OR SIGNED' in draft.json()['body']
    exported=client.get(f'/api/cases/{cid}/export')
    with zipfile.ZipFile(io.BytesIO(exported.content)) as z:
        assert z.read(f'originals/{did}-evidence.txt')==data
        assert 'Account of event' in z.read('chronology.md').decode()
    with db.connect() as c:
        prev=''
        for a in c.execute('SELECT * FROM audit ORDER BY id'):
            assert a['previous_hash']==prev
            expected=hashlib.sha256(json.dumps([prev,a['action'],a['entity'],a['entity_id'],a['payload'],a['created_at']],ensure_ascii=False).encode()).hexdigest()
            assert a['hash']==expected;prev=a['hash']

def test_cross_case_and_invalid_page_rejected(client):
    a=matter(client);b=matter(client,'Other');did,_=upload(client,a)
    assert client.post(f'/api/cases/{b}/entries',json={'kind':'Note','title':'Wrong matter','document_id':did}).status_code==404
    assert client.post(f'/api/cases/{a}/entries',json={'kind':'Note','title':'Wrong page','document_id':did,'page':2}).status_code==422
    assert client.post(f'/api/cases/{b}/brief',json={'question':'Review','document_ids':[did]}).status_code==404
    assert client.post(f'/api/cases/{a}/entries',json={'kind':'Note','title':'Orphan page','page':1}).status_code==422

def test_upload_and_request_boundaries(client):
    cid=matter(client)
    assert client.post(f'/api/cases/{cid}/documents',files={'file':('fake.pdf',b'not pdf')}).status_code==422
    assert client.post('/api/cases',headers={'X-Vigil-Local':'0'},json={'title':'x'}).status_code==403
    assert client.post('/api/cases',headers={'Origin':'https://evil.example'},json={'title':'x'}).status_code==403
    assert client.get('/api/overview',headers={'Host':'evil.example'}).status_code==400
    assert client.get('/').status_code==200
    assert 'frame-ancestors' in client.get('/').headers['content-security-policy']

def test_brief_and_consent_no_provider_call(client,monkeypatch):
    cid=matter(client);did,_=upload(client,cid)
    brief=client.post(f'/api/cases/{cid}/brief',json={'question':'What is unsupported?','document_ids':[did]}).json()
    assert f'[D:{did}:p1]' in brief['prompt']
    assert 'Do not decide guilt' in brief['prompt']
    def forbidden(*a,**k):pytest.fail('External provider called without consent')
    monkeypatch.setattr('vigil.app.requests.post',forbidden)
    assert client.post(f'/api/cases/{cid}/analyze',json={'provider':'openai','model':'example','prompt':'Review','consent':False}).status_code==422

def test_catalogue_null_title_fts_and_versioning(client):
    item={'uuid':'test-id','name':None,'handle':'123/1','type':'item','metadata':{'dc.identifier.collection':[{'value':'SECTION'}],'dc.identifier.section_page_note':[{'value':'<p>Protection of liberty and fair procedure.</p>'}]}}
    ingest_item(item)
    assert db.search('liberty')[0]['id']=='test-id'
    assert db.search('" OR *')==[]
    item['name']='Updated section';ingest_item(item)
    with db.connect() as c:assert c.execute('SELECT count(*) FROM source_versions').fetchone()[0]==1
    assert db.search('Updated')[0]['title']=='Updated section'

def test_provider_response_parsing_without_network(client,monkeypatch):
    cid=matter(client)
    monkeypatch.setenv('OPENAI_API_KEY','test-secret')
    class Reply:
        def raise_for_status(self):pass
        def json(self):return {'output':[{'content':[{'type':'output_text','text':'Evidence requires review.'}]}]}
    def fake(url,**kwargs):
        assert url=='https://api.openai.com/v1/responses'
        assert kwargs['json']['store'] is False
        return Reply()
    monkeypatch.setattr('vigil.app.requests.post',fake)
    r=client.post(f'/api/cases/{cid}/analyze',json={'provider':'openai','model':'test-model','prompt':'Review evidence','consent':True})
    assert r.status_code==200
    assert r.json()['status']=='ai_unverified'
    assert r.json()['answer']=='Evidence requires review.'
    body=client.get(f'/api/cases/{cid}').json()['drafts'][0]['body']
    assert body.startswith('Evidence requires review.') and 'MECHANICAL REFERENCE REVIEW' in body
    assert r.json()['review']['legal_verification']=='not_performed'

def test_overview_uses_dated_library_snapshot_but_live_matters(client):
    coverage={'generated_at':'2026-12-01T00:00:00+00:00','records':12,'by_status':[{'status':'metadata_only','count':9},{'status':'source_text','count':3}],'pdf_files':2,'pdf_pages':6,'catalogue_pages':1,'catalogue_expected':12,'errors':0,'by_kind':[{'kind':'ACT','count':12}],'jurisdictions':['India']}
    (db.DATA/'coverage.json').write_text(json.dumps(coverage))
    cid=matter(client)
    response=client.get('/api/overview').json()
    assert response['statistics_as_of']==coverage['generated_at']
    assert response['corpus']['records']==12 and response['corpus']['text_records']==3
    assert response['cases'][0]['id']==cid and response['jurisdictions']==['India']
