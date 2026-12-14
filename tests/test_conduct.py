import hashlib,io,json,zipfile
import pytest
from tests.test_workflows import client,matter
from vigil import db

QUOTE='Synthetic record: advocate received the written instruction and acknowledged it.'
RULE='Synthetic rule text for testing quoted-source validation, not a statement of law.'

def setup(client,role='Own counsel',category='advocate'):
    cid=matter(client)
    person=client.post(f'/api/cases/{cid}/people',json={'name':'Synthetic Professional','role':role}).json()['id']
    did=client.post(f'/api/cases/{cid}/documents',files={'file':('record.txt',QUOTE.encode())}).json()['id']
    data={'person_id':person,'category':category,'professional_identifier':'TEST-ONLY-01','identity_notes':'Synthetic identity evidence for tests','coverage_notes':'Only one synthetic case; no comprehensive coverage'}
    p=client.post(f'/api/cases/{cid}/conduct/profiles',json=data)
    assert p.status_code==200,p.text
    pid=p.json()['id']
    with db.connect() as c:
        c.execute('INSERT INTO sources(id,title,kind,jurisdiction,url,retrieved_at,status,sha256,metadata,body) VALUES(?,?,?,?,?,?,?,?,?,?)',('test-conduct','Synthetic rule','ACT','India','https://example.com/test',db.now(),'full_text',hashlib.sha256(RULE.encode()).hexdigest(),'{}',RULE))
    record={'case_reference':'SYNTHETIC/1','court':'Synthetic court','document_id':did,'page':1,'quote':QUOTE,'identity_basis':'Synthetic identifier matches the supplied record','identity_confirmed_by_reviewer':True,'context':'Complete synthetic record for testing'}
    rid=client.post(f'/api/cases/{cid}/conduct/{pid}/records',json=record).json()['id']
    review={'record_id':rid,'concern':'Synthetic concern requiring independent investigation','source_id':'test-conduct','rule_locator':'Test paragraph 1','rule_quote':RULE,'applicability':'Synthetic mapping to the test facts, not a legal conclusion','contrary_evidence':'No contrary record supplied; completeness remains unchecked','alternative_explanation':'Instructions may have changed after the recorded event','status':'for_independent_review'}
    return cid,pid,did,record,review

def test_conduct_pack_has_originals_and_balanced_record(client):
    cid,pid,did,record,review=setup(client)
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json=review).status_code==200
    response=client.get(f'/api/cases/{cid}/conduct/{pid}/pack')
    assert response.status_code==200,response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        assert z.read(f'annexures/A-{did:04d}-record.txt')==QUOTE.encode()
        matrix=z.read('evidence-matrix.txt').decode()
        assert review['contrary_evidence'] in matrix and review['alternative_explanation'] in matrix
        assert 'State Bar Council' in z.read('action-plan.txt').decode()
        assert 'NOT A FINDING' in z.read('complaint-framework.txt').decode()
        assert 'not all cases' in z.read('action-plan.txt').decode()

def test_fabricated_quotes_and_cross_matter_access_rejected(client):
    cid,pid,did,record,review=setup(client)
    other=matter(client,'Other matter')
    assert client.get(f'/api/cases/{other}/conduct/{pid}/leads').status_code==404
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/records',json={**record,'quote':'An invented sentence not found on this page'}).status_code==422
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json={**review,'rule_quote':'An invented rule that is not in the selected source'}).status_code==422
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/records',json={**record,'quote':' '*30}).status_code==422
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json={**review,'rule_quote':' '*30}).status_code==422
    foreign=client.post(f'/api/cases/{other}/documents',files={'file':('private.txt',QUOTE.encode())}).json()['id']
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/records',json={**record,'document_id':foreign}).status_code==404

def test_changed_rule_blocks_export(client):
    cid,pid,did,record,review=setup(client)
    client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json=review)
    with db.connect() as c:c.execute("UPDATE sources SET body='Changed rule' WHERE id='test-conduct'")
    assert client.get(f'/api/cases/{cid}/conduct/{pid}/pack').status_code==422

def test_judicial_route_and_withdrawn_concerns_are_not_removal_findings(client):
    cid,pid,did,record,review=setup(client,'Judge','high_court_judge')
    client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json={**review,'status':'withdrawn'})
    response=client.get(f'/api/cases/{cid}/conduct/{pid}/pack')
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        assert 'Chief Justice of the concerned High Court' in z.read('action-plan.txt').decode()
        assert 'withdrawn' in z.read('evidence-matrix.txt').decode()
        assert 'must not be presented as live allegations' in z.read('complaint-framework.txt').decode()

def test_original_hash_change_blocks_export(client):
    cid,pid,did,record,review=setup(client)
    client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json=review)
    with db.connect() as c:path=db.DATA/c.execute('SELECT path FROM documents WHERE id=?',(did,)).fetchone()[0]
    path.write_text('Tampered synthetic document')
    assert client.get(f'/api/cases/{cid}/conduct/{pid}/pack').status_code==422

def test_withdrawal_is_audited_and_cancels_proposed_complaint(client):
    cid,pid,did,record,review=setup(client)
    rid=client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json=review).json()['id']
    response=client.put(f'/api/cases/{cid}/conduct/{pid}/reviews/{rid}/status',json={'status':'withdrawn','reason':'Full record supplies an innocent explanation'})
    assert response.status_code==200
    exported=client.get(f'/api/cases/{cid}/conduct/{pid}/pack')
    with zipfile.ZipFile(io.BytesIO(exported.content)) as z:
        assert 'NO LIVE CONCERNS' in z.read('complaint-framework.txt').decode()
        records=json.loads(z.read('review-records.json'))
        assert records['reviews'][0]['details']['status_history'][0]['previous']=='for_independent_review'

def test_alternative_route_requires_authority_and_exports_user_risks(client):
    cid,pid,did,record,review=setup(client)
    option={'title':'Synthetic alternative route','legal_source_id':'test-conduct','legal_quote':RULE,'applicability':'Synthetic legal and factual fit requiring independent review','prerequisites':'Verify standing, jurisdiction and actual deadline','obstacles':'A missing certified record and possible costs objection','lawful_response':'Assess a supported copies request through the competent procedure','user_risks':'Possible costs, delay and confidentiality restrictions','stop_conditions':'Stop if the authority does not support the proposed procedure'}
    invalid={**option,'legal_quote':'This is invented authority absent from the source'}
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json={**review,'legal_options':[invalid]}).status_code==422
    assert client.post(f'/api/cases/{cid}/conduct/{pid}/reviews',json={**review,'legal_options':[option]}).status_code==200
    response=client.get(f'/api/cases/{cid}/conduct/{pid}/pack')
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        matrix=z.read('evidence-matrix.txt').decode()
        assert 'UNVALIDATED PROPOSAL' in matrix and option['user_risks'] in matrix and option['stop_conditions'] in matrix
