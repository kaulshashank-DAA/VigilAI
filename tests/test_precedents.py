import json
from tests.test_workflows import client,matter,upload
from vigil import db

def seed_judgment():
 text='The Court must examine the complete record before deciding this specific issue. This is a synthetic test fixture, not real case law.'
 import pymupdf,hashlib
 pdf=pymupdf.open();pdf.new_page().insert_textbox(pymupdf.Rect(40,40,550,200),text);pdf.save(db.DATA/'test.pdf');pdf.close()
 digest=hashlib.sha256((db.DATA/'test.pdf').read_bytes()).hexdigest()
 with db.connect() as c:
  db.put_source(dict(id='test-judgment',title='Synthetic judgment for tests',kind='JUDGMENT',jurisdiction='Test',url='https://example.gov.in/test.pdf',retrieved_at=db.now(),source_modified='',status='text_extracted',sha256='fixture',metadata='{}',body=text,parent_act='',locator=''),c)
  f=c.execute("INSERT INTO files(source_id,sha256,path,url,pages,status,retrieved_at) VALUES('test-judgment',?,'test.pdf','https://example.gov.in/test.pdf',1,'text_extracted',?)",(digest,db.now())).lastrowid
  c.execute('INSERT INTO pages VALUES(?,?,?)',(f,1,text))
 return dict(source_id='test-judgment',file_id=f,page=1,citation='Synthetic fixture, never cite',court='Test court',decision_date='2020-01-01',issues='Synthetic issue only',material_facts='Synthetic facts for automated testing.',holding='The full record requires examination.',paragraph='Test paragraph 1',quote='The Court must examine the complete record before deciding this specific issue.',limitations='Not a real judgment and never legal authority.',original_reviewed=True)

def test_citations_case_scope_and_draft_propagation(client):
 cid=matter(client);did,_=upload(client,cid);other=matter(client);foreign,_=upload(client,other)
 payload=seed_judgment()
 assert client.post('/api/precedents',json={**payload,'quote':'This fabricated quotation must never be accepted.'}).status_code==422
 assert client.post('/api/precedents',json={**payload,'page':2}).status_code==404
 p=client.post('/api/precedents',json=payload);assert p.status_code==200,p.text
 a=dict(precedent_id=p.json()['id'],stance='supporting',issue='Whether the whole record is available',similarities='Both involve missing portions of a record.',differences='Procedural stages differ and require analysis.',application='Seek production of the complete record before reliance.',counterargument='The opponent may say the omitted material is irrelevant.',court_weight='Synthetic test authority has no real legal weight.',treatment_check='No real treatment; synthetic test fixture only.',remedy='Seek complete records.',document_id=did,page=1,reviewed=True)
 assert client.post(f'/api/cases/{cid}/precedents',json={**a,'document_id':foreign}).status_code==404
 assessment=client.post(f'/api/cases/{cid}/precedents',json=a);assert assessment.status_code==200
 plan=client.post(f'/api/cases/{cid}/plans',json={'title':'Prepare defence','concern':'A disputed account of the record','evidence':[{'document_id':did,'page':1}]}).json()
 assert 'Why applicable' in plan['output']['precedent_analysis']
 assert not any('No legal authority selected' in g for g in plan['output']['gaps'])
 assert a['differences'] in plan['output']['precedent_analysis']
 defence=client.post(f'/api/cases/{cid}/plans/{plan["id"]}/defence',json={'review_confirmed':True})
 assert defence.status_code==200 and a['application'] in defence.json()['body']
 brief=client.post(f'/api/cases/{cid}/brief',json={'question':'Prepare a supported response'}).json()
 assert '[P:' in brief['prompt'] and payload['quote'] in brief['prompt']
 lawyer=client.post(f'/api/cases/{cid}/people',json={'name':'Test counsel','role':'Own counsel'}).json()['id']
 draft=client.post(f'/api/cases/{cid}/drafts',json={'title':'Test notice','lawyer_id':lawyer,'recipient':'Test recipient','facts':'Test facts','relief':'Test relief'})
 assert draft.status_code==200 and a['application'] in draft.json()['body']
 aid=assessment.json()['id']
 assert client.patch(f'/api/cases/{other}/precedents/{aid}',json={'status':'withdrawn'}).status_code==404
 assert client.patch(f'/api/cases/{cid}/precedents/{aid}',json={'status':'withdrawn'}).status_code==200
 assert client.get(f'/api/cases/{cid}/plans').json()[0]['needs_review']
 assert client.post(f'/api/cases/{cid}/plans/{plan["id"]}/defence',json={'review_confirmed':True}).status_code==422
 assert client.get('/api/precedents?q=Synthetic').json()['total']==1

def test_sixty_day_statutory_target(client):
 cid=matter(client);did,_=upload(client,cid)
 for rule in ('crpc_125_interim','bnss_144_interim'):
  r=client.post(f'/api/cases/{cid}/compliance',json={'title':'Interim maintenance','rule_type':rule,'trigger_date':'2026-01-31','document_id':did,'page':1,'applicability_confirmed':True})
  assert r.status_code==200,r.text
  assert r.json()['target_date']=='2026-04-01'
 rows=client.get(f'/api/cases/{cid}/compliance').json()
 assert all('as far as possible' in r['legal_note'] for r in rows)
