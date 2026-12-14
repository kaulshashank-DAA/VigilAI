import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
out=root/'tmp'/'browser';out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,VIGIL_DATA=str(out/'test-data'))
server=subprocess.Popen([sys.executable,'-m','uvicorn','vigil.app:app','--host','127.0.0.1','--port','8766'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
try:
 for _ in range(50):
  try:urllib.request.urlopen('http://127.0.0.1:8766/api/overview');break
  except Exception:time.sleep(.2)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
  page=browser.new_page(viewport={'width':1440,'height':1000})
  errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  page.on('requestfailed',lambda r:print('REQUEST FAILED',r.url,r.failure,flush=True))
  page.on('console',lambda m:print('CONSOLE',m.type,m.text[:300],flush=True) if m.type=='error' else None)
  isolated=os.environ.get('VIGIL_BROWSER_ISOLATED')=='1'
  page.goto('http://127.0.0.1:8766' if isolated else 'http://127.0.0.1:8765');page.get_by_role('heading',name='Search your legal library').wait_for()
  if not isolated:page.locator('.library-row').first.wait_for()
  page.screenshot(path=str(out/'library-desktop.png'))
  if not isolated:
   page.get_by_role('button',name='Read the Constitution').click();page.locator('#modal-body .pre').wait_for()
   assert 'WE, THE PEOPLE' in page.locator('#modal-body .pre').inner_text()
   page.get_by_role('button',name='Close dialog').click()
  page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(out/'library-mobile.png'),full_page=True)
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  page.set_viewport_size({'width':1440,'height':1000});page.goto('http://127.0.0.1:8766')
  page.locator('#new-case').click();page.get_by_label('Matter title').fill('UI test matter');page.get_by_label('Case / FIR number').fill('TEST/1');page.get_by_role('button',name='Create matter',exact=True).click()
  page.get_by_role('button',name='People & counsel',exact=True).click();page.get_by_role('button',name='+ Add person').click()
  page.get_by_label('Name',exact=True).fill('Example Advocate');page.get_by_role('button',name='Save person').click()
  page.get_by_role('heading',name='Example Advocate').wait_for()
  page.get_by_role('button',name='Documents',exact=True).click();page.get_by_role('button',name='+ Upload document').click()
  page.locator('input[type=file]').set_input_files({'name':'test-evidence.txt','mimeType':'text/plain','buffer':b'This is an example statement uploaded to test the case management workflow.'})
  page.get_by_role('button',name='Upload & extract text').click();page.get_by_role('button',name='test-evidence.txt').wait_for()
  page.get_by_role('button',name='Chronology',exact=True).click();page.get_by_role('button',name='+ Add record').click()
  page.get_by_label('Title',exact=True).fill('First hearing');page.get_by_label('Date',exact=True).fill('2026-12-01');page.get_by_label('Source document').select_option(label='test-evidence.txt');page.get_by_label('PDF page number').fill('1');page.get_by_role('button',name='Save record').click()
  page.get_by_role('heading',name='First hearing').wait_for();page.screenshot(path=str(out/'workspace-desktop.png'),full_page=True)
  page.get_by_role('button',name='Court compliance',exact=True).click();page.get_by_role('button',name='+ Track a direction').click();page.get_by_label('Description',exact=True).fill('HMA trial target');page.locator('#target-form select[name=rule_type]').select_option('hma_21b');page.get_by_label('Trigger date (Service date; for Rajnesh only: disclosure affidavits filed)').fill('2026-01-01');page.locator('#target-form input[name=confirmed]').check();page.get_by_role('button',name='Save target').click();page.get_by_role('heading',name='HMA trial target').wait_for()
  page.get_by_role('button',name='Defence & action plans',exact=True).click();page.get_by_role('button',name='+ Create plan').click()
  page.get_by_label('Plan title').fill('Review disputed statement');page.get_by_label('Specific concern: what happened, when, and why it matters').fill('The statement needs verification against the original record.');page.get_by_label('Lawful outcome or remedy to assess').fill('Obtain complete records and prepare a response.');page.locator('#plan-form input[name=doc]').first.check();page.get_by_role('button',name='Build action plan').click()
  page.get_by_role('button',name='Read action & counter-plan').first.click();page.get_by_role('heading',name='Opposing-side scenarios').wait_for();page.screenshot(path=str(out/'action-plan.png'));page.get_by_role('button',name='Close dialog').click()
  page.get_by_role('button',name='Notice drafts',exact=True).click();page.get_by_role('button',name='+ Prepare notice').click()
  page.get_by_label('Subject',exact=True).fill('Request copies');page.get_by_label('Intended recipient').fill('Example recipient');page.get_by_label('Factual instructions, with document and page references').fill('See test-evidence.txt page 1.');page.get_by_label('Relief or response requested for counsel to assess').fill('Please provide complete records.');page.get_by_role('button',name='Create review draft').click();page.get_by_role('heading',name='Request copies').wait_for()
  page.locator('[data-nav=research]').click();page.locator('#manual-research').click();page.get_by_label('What should your advocate or AI help examine?').fill('Which facts require verification?');page.locator('input[name=document]').check();page.get_by_role('button',name='Prepare brief locally').click();page.locator('#prompt').wait_for();assert '[D:' in page.locator('#prompt').input_value()
  assert errors==[],errors
  browser.close();(out/'result.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'screenshots':['library-desktop.png','library-mobile.png','workspace-desktop.png']},indent=2))
  print('Browser workflows passed; desktop and mobile screenshots saved.')
finally:
 server.terminate();server.wait(timeout=15)
