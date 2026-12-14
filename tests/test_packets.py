import hashlib,io,json,zipfile
from tests.test_workflows import client,matter,upload
from tests.test_precedents import seed_judgment
from vigil import db

def test_evidence_annexed_and_independently_checked(client):
 cid=matter(client);did,original=upload(client,cid);other=matter(client);foreign,_=upload(client,other)
 evidence={'document_id':did,'page_start':1,'page_end':1,'proposition':'The original includes a dated statement.','relation':'supports','explanation':'Page one contains the supplied statement.','provenance':'Uploaded by the user for this test.','authenticity':'Original source not independently authenticated.','limitations':'Truth and admissibility remain disputed.'}
 assert client.post(f'/api/cases/{cid}/exhibits',json={**evidence,'document_id':foreign}).status_code==404
 assert client.post(f'/api/cases/{cid}/exhibits',json={**evidence,'page_end':2}).status_code==422
 assert client.post(f'/api/cases/{cid}/exhibits',json=evidence).status_code==200
 p=client.post(f'/api/cases/{cid}/plans',json={'title':'Prepare defence','concern':'Examine a disputed statement','evidence':[{'document_id':did,'page':1}]}).json()
 draft=client.post(f'/api/cases/{cid}/plans/{p["id"]}/defence',json={'review_confirmed':True}).json()
 assert evidence['proposition'] in draft['body'] and f'A-{did:04d}' in draft['body']
 filing={'sequence':1,'title':'Proposed application','forum':'Unverified competent court','channel':'Official filing channel not yet verified','timing':'After counsel verifies the procedure','procedure_basis':'No procedural source supplied; unverified','draft_ids':[draft['id']],'document_ids':[did],'prerequisites':'Forms and fees require verification','service':'Service procedure requires verification','expected_response':'Court may allow, oppose, defer or reject; no prediction','if_allowed':'Comply with the actual order','if_opposed':'Review the opposing material with counsel','if_delayed_or_rejected':'Verify the available remedy and limitation'}
 assert client.post(f'/api/cases/{cid}/filing-steps',json={**filing,'verification_status':'counsel_review_recorded'}).status_code==422
 assert client.post(f'/api/cases/{cid}/filing-steps',json={**filing,'document_ids':[foreign]}).status_code==404
 assert client.post(f'/api/cases/{cid}/filing-steps',json=filing).status_code==200
 r=client.get(f'/api/cases/{cid}/filing-pack');assert r.status_code==200,r.text[:100]
 z=zipfile.ZipFile(io.BytesIO(r.content));manifest=json.loads(z.read('manifest.json'))
 for name,check in manifest.items():
  assert hashlib.sha256(z.read(name)).hexdigest()==check['sha256']
  assert len(z.read(name))==check['bytes']
 assert z.read(f'annexures/A-{did:04d}-evidence.txt')==original
 assert evidence['proposition'] in z.read('04-evidence-matrix.txt').decode()
 assert 'unverified' in z.read('01-filing-plan.txt').decode()
 review=json.loads(z.read('verification.json'))
 assert review['status']=='PREPARATION_ONLY_NOT_CERTIFIED_FOR_FILING'
 assert any('unverified' in g for g in review['gaps'])
 with db.connect() as c:path=c.execute('SELECT path FROM documents WHERE id=?',(did,)).fetchone()[0]
 (db.DATA/path).write_bytes(b'tampered original')
 assert client.get(f'/api/cases/{cid}/filing-pack').status_code==409

def test_authority_original_attached_and_changed_source_flags(client):
 cid=matter(client);did,_=upload(client,cid);payload=seed_judgment();original=(db.DATA/'test.pdf').read_bytes()
 pid=client.post('/api/precedents',json=payload).json()['id']
 data={'precedent_id':pid,'stance':'adverse','issue':'The test record lacks a complete original','similarities':'Both involve incomplete source records','differences':'The test has no actual court proceeding','application':'Do not rely on an incomplete source without checking','counterargument':'The missing content may alter the conclusion','court_weight':'Synthetic fixture carries no precedential weight','treatment_check':'Synthetic fixture; no subsequent treatment exists','remedy':'Obtain the original record','document_id':did,'page':1,'reviewed':True}
 assert client.post(f'/api/cases/{cid}/precedents',json=data).status_code==200
 r=client.get(f'/api/cases/{cid}/filing-pack');assert r.status_code==200
 z=zipfile.ZipFile(io.BytesIO(r.content));assert z.read(f'authorities/L-{payload["file_id"]}.pdf')==original
 assert 'adverse' in z.read('05-precedent-application.txt').decode()
 (db.DATA/'test.pdf').write_bytes(b'changed original')
 assert client.get(f'/api/cases/{cid}/filing-pack').status_code==409
