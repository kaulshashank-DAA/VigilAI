"""Exercise real offline OCR and browser-AI return flow in an isolated database."""
import os,sys,tempfile,subprocess,time,json,urllib.request
from pathlib import Path
import pymupdf
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'tmp/browser';out.mkdir(exist_ok=True)
env=dict(os.environ,VIGIL_DATA=tempfile.mkdtemp(prefix='ocr-ui-',dir=ROOT/'tmp'))
server=subprocess.Popen([sys.executable,'-m','uvicorn','vigil.app:app','--host','127.0.0.1','--port','8769'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
try:
 for _ in range(100):
  try:urllib.request.urlopen('http://127.0.0.1:8769/api/overview',timeout=1);break
  except Exception:time.sleep(.2)
 doc=pymupdf.open();page=doc.new_page();page.insert_text((40,60),'SYNTHETIC NOTICE TO APPEAR',fontsize=18)
 scan=pymupdf.open();scan.new_page().insert_image(page.rect,stream=page.get_pixmap(dpi=150).tobytes('png'))
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
  p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto('http://127.0.0.1:8769');h={'X-Vigil-Local':'1'}
  cid=p.request.post('http://127.0.0.1:8769/api/cases',headers=h,data={'title':'Synthetic OCR test'}).json()['id']
  did=p.request.post(f'http://127.0.0.1:8769/api/cases/{cid}/documents',headers=h,multipart={'file':{'name':'scan.pdf','mimeType':'application/pdf','buffer':scan.tobytes()}}).json()['id']
  p.reload();p.evaluate('(id)=>viewDocument(id)',did);p.get_by_role('button',name='Extract page text',exact=True).click()
  p.locator('#ocr-text').wait_for(timeout=100000);assert 'NOTICE TO APPEAR' in p.locator('#ocr-text').input_value()
  p.locator('#ocr-compared').check();p.screenshot(path=str(out/'ocr-review-desktop.png'),full_page=True)
  p.set_viewport_size({'width':390,'height':844});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');p.screenshot(path=str(out/'ocr-review-mobile.png'),full_page=True)
  p.get_by_role('button',name='Accept reviewed transcript',exact=True).click();p.get_by_text('user_reviewed_transcript_partial',exact=False).wait_for()
  p.locator('#close-modal').click();p.set_viewport_size({'width':1440,'height':1000});p.locator('[data-nav=research]').click();p.locator('#manual-research').click()
  p.locator('#brief-form [name=question]').fill('Summarize this synthetic notice with exact source references.')
  p.locator('#brief-form input[name=document]').check();p.get_by_role('button',name='Prepare brief locally',exact=True).click()
  p.locator('#import-answer textarea').fill(f'Synthetic notice [D:{did}:p1]. Unsupported citation [L:invented].')
  p.get_by_role('button',name='Check references and save for review',exact=True).click()
  p.get_by_role('heading',name='Saved as unverified research',exact=True).wait_for()
  assert 'unknown source' in p.locator('#import-review').inner_text()
  p.screenshot(path=str(out/'research-return.png'),full_page=True)
  assert errors==[],errors
  browser.close();(out/'ocr-result.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'scope':'Real OCR proposal, original preview, mobile, explicit acceptance, browser AI answer import and invented reference detection'},indent=2));print('OCR and browser research return workflow passed.',flush=True)
finally:server.terminate();server.wait(timeout=20)
