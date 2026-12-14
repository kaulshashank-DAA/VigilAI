"""Isolated guided-intake, organization and eCourts handoff UI verification."""
import os,sys,tempfile,subprocess,time,json,io,zipfile,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'tmp/browser';out.mkdir(exist_ok=True)
env=dict(os.environ,VIGIL_DATA=tempfile.mkdtemp(prefix='intake-',dir=ROOT/'tmp'))
server=subprocess.Popen([sys.executable,'-m','uvicorn','vigil.app:app','--host','127.0.0.1','--port','8768'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
try:
 for _ in range(100):
  try:urllib.request.urlopen('http://127.0.0.1:8768/api/overview',timeout=1);break
  except Exception:time.sleep(.2)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
  p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto('http://127.0.0.1:8768');h={'X-Vigil-Local':'1'}
  cid=p.request.post('http://127.0.0.1:8768/api/cases',headers=h,data={'title':'Synthetic guided intake matter','state':'Maharashtra'}).json()['id']
  p.locator('[data-nav=workspace]').click();p.get_by_role('heading',name='Understand the stage. Gather the right records.').wait_for()
  p.get_by_role('button',name='3. Review the notice details').click()
  p.locator('#intake-form [name=district]').fill('Pune');p.locator('#intake-form [name=authority]').fill('Synthetic authority named on notice');p.get_by_role('button',name='Save intake',exact=True).click()
  p.get_by_role('button',name='Update records / add missing copies').wait_for()
  for button,name,content in [('1. Upload complaint copy','complaint.txt',b'Synthetic complaint copy for intake testing only. No real allegations.'),('2. Upload notice to appear','notice.txt',b'Synthetic notice to appear for test person at test office on 10 December 2026.')]:
   p.get_by_role('button',name=button,exact=True).click();assert p.locator('#upload-form select[name=kind]').input_value()
   p.locator('input[type=file]').set_input_files({'name':name,'mimeType':'text/plain','buffer':content});p.get_by_role('button',name='Upload & extract text').click();p.get_by_role('button',name='3. Review the notice details').wait_for()
  p.get_by_role('button',name='Update records / add missing copies').click()
  for role,name in [('complaint','complaint.txt'),('appearance_notice','notice.txt')]:
   p.locator(f'#intake-form [name="status-{role}"]').select_option('uploaded');p.locator(f'#intake-form [name="doc-{role}"]').select_option(label=name);p.locator(f'#intake-form [name="page-{role}"]').fill('1')
  p.locator('#intake-form [name=appearance_date]').fill('2026-12-10');p.locator('#intake-form [name=addressee]').fill('Test person');p.locator('#intake-form [name=venue]').fill('Test office');p.locator('#intake-form [name=records_reviewed]').check();p.get_by_role('button',name='Save intake',exact=True).click()
  p.get_by_text('records reviewed',exact=True).wait_for();p.screenshot(path=str(out/'intake-desktop.png'),full_page=True)
  p.get_by_role('button',name='Documents',exact=True).click();p.get_by_role('heading',name='Organized case documents').wait_for();p.get_by_role('button',name='Edit title / classification').first.click()
  p.locator('#document-details [name=title]').fill('Complaint - reviewed copy');p.locator('#document-details [name=reference_number]').fill('REF-TEST');p.get_by_role('button',name='Save organization details').click();p.get_by_role('button',name='Complaint - reviewed copy',exact=True).wait_for()
  p.screenshot(path=str(out/'documents-organized.png'),full_page=True)
  p.set_viewport_size({'width':390,'height':844});assert p.evaluate('document.documentElement.scrollWidth <= innerWidth');p.screenshot(path=str(out/'documents-mobile.png'),full_page=True)
  p.set_viewport_size({'width':1440,'height':1000});p.get_by_role('button',name='eCourts records',exact=True).click();p.locator('#cnr-form [name=cnr]').fill('MHAU019999992015');p.get_by_role('button',name='Save CNR',exact=True).click();p.get_by_text('CNR saved; no remote case search has been performed.',exact=True).wait_for()
  assert p.get_by_role('link',name='Open official district-court search').get_attribute('href')=='https://services.ecourts.gov.in/ecourtindia_v6/'
  pack=p.request.get(f'http://127.0.0.1:8768/api/cases/{cid}/filing-pack');assert pack.status==200
  z=zipfile.ZipFile(io.BytesIO(pack.body()));assert len([n for n in z.namelist() if n.startswith('annexures/')])==2
  assert 'appearance_notice: uploaded' in z.read('06-procedure-intake.txt').decode();assert 'REF-TEST' in z.read('document-register.csv').decode();assert errors==[],errors
  browser.close();(out/'intake-result.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'scope':'Two required copies, pending intake, reviewed revision, organization, mobile layout, CNR handoff and annexed export'},indent=2));print('Guided intake / organization / eCourts handoff browser workflow passed.',flush=True)
finally:server.terminate();server.wait(timeout=20)
