import io,json,zipfile
import pytest
from fastapi import HTTPException
from tests.test_workflows import client,matter,upload
from vigil import ecourts

def intake():
 return {'stage':'women_cell','state':'Maharashtra','district':'Pune','authority':'Authority named in notice','slots':[{'role':'complaint','status':'not_received'},{'role':'appearance_notice','status':'requested','note':'Copy requested from issuing authority.'}]}

def test_required_copies_revision_and_case_isolation(client):
 cid=matter(client);did,_=upload(client,cid);other=matter(client);foreign,_=upload(client,other)
 pending=client.post(f'/api/cases/{cid}/procedure',json=intake());assert pending.status_code==200
 assert pending.json()['readiness']=='documents_missing'
 assert client.post(f'/api/cases/{cid}/procedure',json={**intake(),'records_reviewed':True}).status_code==422
 body={**intake(),'slots':[{'role':'complaint','status':'uploaded','document_id':did,'page':1},{'role':'appearance_notice','status':'uploaded','document_id':did,'page':1}],'records_reviewed':True,'previous_id':pending.json()['id']}
 invalid={**body,'slots':[body['slots'][0],{**body['slots'][1],'document_id':foreign}]}
 assert client.post(f'/api/cases/{cid}/procedure',json=invalid).status_code==404
 assert client.post(f'/api/cases/{cid}/procedure',json={**body,'profile':'delhi_spuwac','profile_applicability_confirmed':True}).status_code==422
 done=client.post(f'/api/cases/{cid}/procedure',json=body);assert done.status_code==200
 assert done.json()['readiness']=='records_reviewed'
 rows=client.get(f'/api/cases/{cid}/procedure').json()['records'];assert rows[1]['superseded']
 assert rows[0]['details']['appearance_date'] is None
 archive=zipfile.ZipFile(io.BytesIO(client.get(f'/api/cases/{cid}/filing-pack').content))
 assert 'complaint: uploaded' in archive.read('06-procedure-intake.txt').decode()
 assert f'annexures/A-{did:04d}-evidence.txt' in archive.namelist()
 brief=client.post(f'/api/cases/{cid}/brief',json={'question':'What should I verify?'}).json()
 assert 'Authority named in notice' in brief['prompt']

def test_ecourt_url_restrictions():
 for url in ('http://services.ecourts.gov.in/a.pdf','https://ecourts.gov.in.evil.example/a.pdf','https://user:secret@ecourts.gov.in/a.pdf','https://127.0.0.1/a.pdf','https://services.ecourts.gov.in:8443/a.pdf'):
  with pytest.raises(HTTPException):ecourts.official_url(url)
 assert ecourts.official_url('https://services.ecourts.gov.in/a.pdf')
 assert 'secret-value' not in ecourts.provenance_url('https://services.ecourts.gov.in/a?app_token=secret-value&p=home')

def test_remote_pdf_and_browser_provenance(client,monkeypatch):
 import pymupdf
 cid=matter(client);pdf=pymupdf.open();pdf.new_page().insert_text((50,50),'Synthetic downloaded court record for transport test only.');content=pdf.tobytes();pdf.close()
 url='https://services.ecourts.gov.in/test.pdf?app_token=sensitive-value'
 monkeypatch.setattr(ecourts,'fetch_pdf',lambda u:(content,url))
 assert client.put(f'/api/cases/{cid}/ecourts',json={'cnr':'invalid'}).status_code==422
 assert client.put(f'/api/cases/{cid}/ecourts',json={'cnr':'MHAU019999992015'}).status_code==200
 assert client.post(f'/api/cases/{cid}/ecourts/download',json={'url':url}).status_code==422
 result=client.post(f'/api/cases/{cid}/ecourts/download',json={'url':url,'confirmed_case':True});assert result.status_code==200,result.text
 did=result.json()['id'];assert client.get(f'/api/documents/{did}/original').content==content
 origin=client.get(f'/api/cases/{cid}/ecourts').json()['origins'][0]
 assert origin['method']=='public_url_download' and 'sensitive-value' not in origin['source_url']
 other=matter(client)
 assert client.post(f'/api/cases/{other}/ecourts/browser-import',json={'document_id':did,'source_url':url,'description':'User downloaded file'}).status_code==404

def test_captcha_response_not_imported(monkeypatch):
 class Response:
  status_code=200;headers={}
  def __enter__(self):return self
  def __exit__(self,*a):pass
  def raise_for_status(self):pass
  def iter_content(self,n):yield b'<html>Enter CAPTCHA</html>'
 class Session:
  def __enter__(self):return self
  def __exit__(self,*a):pass
  def get(self,*a,**k):return Response()
 monkeypatch.setattr(ecourts,'official_url',lambda u,resolve=False:u)
 monkeypatch.setattr(ecourts.requests,'Session',Session)
 with pytest.raises(HTTPException) as e:ecourts.fetch_pdf('https://services.ecourts.gov.in/test')
 assert e.value.status_code==422 and 'CAPTCHA' in e.value.detail
