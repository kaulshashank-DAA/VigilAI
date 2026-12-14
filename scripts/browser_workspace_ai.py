"""Real app tool execution with a synthetic provider, no paid calls or user data."""
import os,sys,tempfile,subprocess,time,json,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'tmp/browser';out.mkdir(exist_ok=True)
env=dict(os.environ,VIGIL_DATA=tempfile.mkdtemp(prefix='ai-ui-',dir=ROOT/'tmp'),OPENAI_API_KEY='synthetic-test-key')
fixture='''
import json,uvicorn
from vigil.app import app
from vigil import workspace_ai
def fake(url,headers,payload):
 n=sum(x.get('type')=='function_call_output' for x in payload['input'])
 if n==0:name,args='read_document',{'document_id':1,'page':1}
 elif n==1:name,args='save_review_draft',{'title':'Synthetic review draft','body':'Synthetic notice reviewed [D:1:p1].'}
 else:return {'output':[{'type':'message','content':[{'type':'output_text','text':'Saved the synthetic review draft in this matter [D:1:p1].'}]}]}
 return {'output':[{'type':'function_call','call_id':str(n),'name':name,'arguments':json.dumps(args)}]}
workspace_ai.request_json=fake
uvicorn.run(app,host='127.0.0.1',port=8771,log_level='error')
'''
server=subprocess.Popen([sys.executable,'-c',fixture],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
try:
 for _ in range(100):
  try:urllib.request.urlopen('http://127.0.0.1:8771/api/overview',timeout=1);break
  except Exception:time.sleep(.2)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
  context=browser.new_context(viewport={'width':1440,'height':1000});p=context.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto('http://127.0.0.1:8771');h={'X-Vigil-Local':'1'}
  cid=p.request.post('http://127.0.0.1:8771/api/cases',headers=h,data={'title':'Synthetic embedded AI test'}).json()['id']
  p.request.post(f'http://127.0.0.1:8771/api/cases/{cid}/documents',headers=h,multipart={'file':{'name':'notice.txt','mimeType':'text/plain','buffer':b'Synthetic appearance notice supplied only for software testing.'}})
  p.reload();p.locator('#toggle-ai').click();p.locator('#ai-session-form').wait_for();p.locator('#ai-resize').focus();p.keyboard.press('ArrowLeft');expect(p.locator('#ai-sidebar')).to_have_css('width','440px');p.keyboard.press('ArrowRight')
  p.locator('#ai-session-form [name=title]').fill('Notice review');p.locator('#ai-session-form [name=model]').fill('synthetic-model');p.get_by_role('button',name='Create session',exact=True).click();expect(p.locator('#ai-session option:checked')).to_have_text('Notice review')
  p.locator('#ai-message').fill('Read the notice and save an unsigned review draft.')
  p.locator('#ai-compose summary').click();p.locator('#ai-compose [name=allow_drafts]').check();p.locator('#ai-compose [name=consent]').check();p.get_by_role('button',name='Send',exact=True).click()
  p.locator('#ai-transcript .ai-answer').wait_for(timeout=30000)
  expect(p.locator('#ai-transcript')).to_contain_text('Saved the synthetic review draft')
  assert len(context.pages)==1
  assert len(p.request.get(f'http://127.0.0.1:8771/api/cases/{cid}').json()['drafts'])==1
  p.locator('#ai-message').fill('Unsent OpenAI note')
  p.locator('[data-ai-provider=anthropic]').click();p.locator('#ai-session-form [name=title]').fill('Claude review');p.locator('#ai-session-form [name=model]').fill('synthetic-claude');p.get_by_role('button',name='Create session',exact=True).click();expect(p.locator('#ai-session option:checked')).to_have_text('Claude review')
  p.locator('#ai-message').fill('Unsent Claude note');p.locator('[data-ai-provider=openai]').click()
  expect(p.locator('#ai-message')).to_have_value('Unsent OpenAI note')
  expect(p.locator('#ai-transcript')).to_contain_text('Saved the synthetic review draft')
  p.locator('[data-nav=cases]').click();assert p.locator('#ai-sidebar').is_visible()
  p.screenshot(path=str(out/'workspace-ai-desktop.png'),full_page=True)
  p.locator('[data-ai-provider=codex]').click();p.get_by_text('Codex subscription connector is not implemented yet.',exact=False).wait_for();assert p.get_by_role('button',name='Send',exact=True).is_disabled()
  p.locator('[data-ai-provider=openai]').click();p.locator('#ai-transcript .ai-answer').wait_for()
  p.set_viewport_size({'width':390,'height':844});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');p.screenshot(path=str(out/'workspace-ai-mobile.png'),full_page=True)
  p.locator('#close-ai').click();p.reload();p.locator('#toggle-ai').click();p.locator('#ai-transcript .ai-answer').wait_for();assert p.locator('#ai-session option:checked').inner_text()=='Notice review'
  assert errors==[],errors
  browser.close();(out/'workspace-ai-result.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'scope':'Sidebar, provider tabs, separate sessions and unsent text, persisted history after reload, main workspace navigation, real document read and draft save; synthetic provider only'},indent=2));print('Embedded AI workspace browser workflow passed (synthetic provider).',flush=True)
finally:server.terminate();server.wait(timeout=20)
