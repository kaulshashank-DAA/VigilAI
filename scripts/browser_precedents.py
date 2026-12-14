"""Exercise precedent annotation, application and defence drafting in isolated data."""
import os,sys,tempfile,subprocess,time,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
folder=Path(tempfile.mkdtemp(prefix='precedents-',dir=ROOT/'tmp'))
os.environ['VIGIL_DATA']=str(folder)
from vigil import db
db.init()
text='The Court must examine the complete record before deciding this specific issue. Synthetic test fixture only; not a real judgment.'
import pymupdf,hashlib
pdf=pymupdf.open();pdf.new_page().insert_textbox(pymupdf.Rect(40,40,550,200),text);pdf.save(folder/'fixture.pdf');pdf.close()
pdf_hash=hashlib.sha256((folder/'fixture.pdf').read_bytes()).hexdigest()
with db.connect() as c:
 db.put_source(dict(id='fixture-judgment',title='Synthetic browser test judgment',kind='JUDGMENT',jurisdiction='Test',url='https://example.gov.in/test.pdf',retrieved_at=db.now(),source_modified='',status='text_extracted',sha256='fixture',metadata='{}',body=text,parent_act='',locator=''),c)
 fid=c.execute("INSERT INTO files(source_id,sha256,path,url,pages,status,retrieved_at) VALUES('fixture-judgment',?,'fixture.pdf','https://example.gov.in/test.pdf',1,'text_extracted',?)",(pdf_hash,db.now())).lastrowid
 c.execute('INSERT INTO pages VALUES(?,?,?)',(fid,1,text))
server=subprocess.Popen([sys.executable,'-m','uvicorn','vigil.app:app','--host','127.0.0.1','--port','8767'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
try:
 import urllib.request
 for _ in range(100):
  try:urllib.request.urlopen('http://127.0.0.1:8767/api/overview',timeout=1);break
  except Exception:time.sleep(.2)
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
  page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto('http://127.0.0.1:8767');headers={'X-Vigil-Local':'1'}
  cid=page.request.post('http://127.0.0.1:8767/api/cases',headers=headers,data={'title':'Synthetic precedent test matter'}).json()['id']
  did=page.request.post(f'http://127.0.0.1:8767/api/cases/{cid}/documents',headers=headers,multipart={'file':{'name':'evidence.txt','mimeType':'text/plain','buffer':b'The submitted record is incomplete and needs checking against the full original.'}}).json()['id']
  page.get_by_role('button',name='Precedent database',exact=True).click()
  page.get_by_role('button',name='+ Annotate a judgment').click()
  page.locator('#precedent-form select[name=file_id]').wait_for()
  page.get_by_role('button',name='Read source page',exact=True).click();page.locator('#precedent-page-text').get_by_text(text).wait_for()
  fields={'citation':'Synthetic test citation','court':'Synthetic test court','decision_date':'2020-01-01','paragraph':'Test paragraph 1','quote':text,'issues':'Completeness of the record','material_facts':'Synthetic record is incomplete for this test.','holding':'The complete record should be examined.','limitations':'Synthetic fixture only; no actual legal authority.','treatment':'No treatment exists for this synthetic fixture.'}
  for k,v in fields.items():page.locator(f'#precedent-form [name={k}]').fill(v)
  page.locator('[name=original_reviewed]').check();page.get_by_role('button',name='Save precedent',exact=True).click();page.get_by_role('button',name='Explain application to my case').click()
  fields={'issue':'Whether the record should be completed','similarities':'Both involve incomplete material records.','differences':'The procedural stages differ in this example.','application':'Request production of the complete original record.','counterargument':'Opponent may argue the missing pages are immaterial.','court_weight':'Synthetic fixture has no actual precedential weight.','treatment_check':'No real subsequent treatment; testing only.','remedy':'Request the complete original record.'}
  for k,v in fields.items():page.locator(f'#application-form [name={k}]').fill(v)
  page.locator('#application-form [name=reviewed]').check();page.get_by_role('button',name='Save case assessment',exact=True).click();page.get_by_role('button',name='Withdraw from new drafts').wait_for()
  page.screenshot(path=str(ROOT/'tmp/browser/precedents-desktop.png'),full_page=True)
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.screenshot(path=str(ROOT/'tmp/browser/precedents-mobile.png'),full_page=True)
  page.set_viewport_size({'width':1440,'height':1000})
  page.locator('[data-nav=workspace]').click();page.get_by_role('button',name='Evidence & filing pack',exact=True).click();page.get_by_role('button',name='+ Map evidence to a fact').click()
  evidence={'proposition':'The supplied record appears incomplete.','explanation':'The statement identifies a need to inspect the complete original.','provenance':'Synthetic evidence supplied for browser verification.','authenticity':'Synthetic fixture; no real factual assertion.','limitations':'No actual case or admissibility assessment.'}
  for k,v in evidence.items():page.locator(f'#exhibit-form [name={k}]').fill(v)
  page.get_by_role('button',name='Save evidence mapping',exact=True).click();page.get_by_role('heading',name=evidence['proposition']).wait_for()
  page.get_by_role('button',name='+ Record filing instruction').click()
  instruction={'title':'Request complete records','forum':'Unverified test forum','channel':'Unverified test channel','timing':'After proper legal verification','procedure_basis':'No actual procedural authority; this is synthetic','prerequisites':'Verify actual form and fee','service':'Verify actual service requirements','expected_response':'A response may or may not be received','if_allowed':'Review the actual order with counsel','if_opposed':'Examine the opposing material','if_delayed_or_rejected':'Verify the competent remedy and timing'}
  for k,v in instruction.items():page.locator(f'#filing-form [name={k}]').fill(v)
  page.locator('#filing-form input[name=document_ids]').check();page.get_by_role('button',name='Save filing instruction',exact=True).click();page.get_by_role('heading',name='1. Request complete records').wait_for()
  page.screenshot(path=str(ROOT/'tmp/browser/filing-pack-desktop.png'),full_page=True)
  plan=page.request.post(f'http://127.0.0.1:8767/api/cases/{cid}/plans',headers=headers,data={'title':'Test defence','concern':'Incomplete record needs verification','evidence':[{'document_id':did,'page':1}]}).json()
  draft=page.request.post(f'http://127.0.0.1:8767/api/cases/{cid}/plans/{plan["id"]}/defence',headers=headers,data={'review_confirmed':True}).json()
  assert fields['application'] in draft['body'];assert errors==[],errors
  import zipfile,io
  response=page.request.get(f'http://127.0.0.1:8767/api/cases/{cid}/filing-pack');assert response.status==200,response.text()
  archive=zipfile.ZipFile(io.BytesIO(response.body()));manifest=json.loads(archive.read('manifest.json'))
  for name,item in manifest.items():assert hashlib.sha256(archive.read(name)).hexdigest()==item['sha256']
  assert any(n.startswith('annexures/') for n in archive.namelist())
  assert any(n.startswith('authorities/') for n in archive.namelist())
  assert evidence['proposition'] in archive.read('04-evidence-matrix.txt').decode()
  (ROOT/'tmp/browser/sample-preparation-pack.zip').write_bytes(response.body())
  html_path=ROOT/'tmp/browser/sample-preparation-pack.html';html_path.write_bytes(archive.read('case-preparation-pack.html'))
  page.goto(html_path.as_uri());page.pdf(path=str(ROOT/'tmp/browser/sample-preparation-pack.pdf'),format='A4',print_background=True)
  browser.close()
  (ROOT/'tmp/browser/precedents-result.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'isolated_data':str(folder)},indent=2))
  print('Browser workflow passed: precedent annotation, case assessment, evidence mapping, filing instructions, original annexures, independent ZIP hashes and defence propagation.',flush=True)
finally:
 server.terminate();server.wait(timeout=20)
