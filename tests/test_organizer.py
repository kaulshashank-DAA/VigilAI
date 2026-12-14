import io,json,zipfile
from tests.test_workflows import client,matter,upload

def test_register_classification_links_and_immutable_original(client):
 cid=matter(client);did,original=upload(client,cid);other=matter(client);foreign,_=upload(client,other)
 body={'title':'Reviewed complaint copy','category':'Complaints and FIRs','document_date':'2026-11-01','issuer':'As printed in original','reference_number':'REF-1','notes':'User supplied classification'}
 assert client.put(f'/api/cases/{cid}/documents/{did}/details',json=body).status_code==200
 row=client.get(f'/api/cases/{cid}/document-register').json()['documents'][0]
 assert row['title']==body['title'] and row['name']=='evidence.txt'
 assert client.get(f'/api/documents/{did}/original').content==original
 assert client.put(f'/api/cases/{other}/documents/{did}/details',json=body).status_code==404
 assert client.put(f'/api/cases/{cid}/documents/{did}/details',json={**body,'related_document_id':foreign,'relationship':'responds_to'}).status_code==404
 assert client.put(f'/api/cases/{cid}/documents/{did}/details',json={**body,'related_document_id':did,'relationship':'supersedes'}).status_code==422
 body.update(title='=not a formula',document_date=None)
 assert client.put(f'/api/cases/{cid}/documents/{did}/details',json=body).status_code==200
 row=client.get(f'/api/cases/{cid}/document-register').json()['documents'][0];assert row['document_date'] is None
 archive=zipfile.ZipFile(io.BytesIO(client.get(f'/api/cases/{cid}/filing-pack').content))
 assert "'=not a formula" in archive.read('document-register.csv').decode()
 assert json.loads(archive.read('document-register.json'))[0]['annexure']==f'A-{did:04d}'
