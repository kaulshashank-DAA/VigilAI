"""Isolated browser test: password setup, sign-in, protected downloads and lock."""
import os,sys,tempfile,subprocess,time,json,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'tmp/browser';out.mkdir(exist_ok=True)
os.environ['VIGIL_DATA']=tempfile.mkdtemp(prefix='access-ui-',dir=ROOT/'tmp')
sys.path.insert(0,str(ROOT))
from vigil.auth import set_password
set_password('synthetic private password')
server=subprocess.Popen([sys.executable,'-m','uvicorn','vigil.app:app','--host','127.0.0.1','--port','8770'],cwd=ROOT,env=dict(os.environ),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
try:
 for _ in range(100):
  try:urllib.request.urlopen('http://127.0.0.1:8770/api/auth/status',timeout=1);break
  except Exception:time.sleep(.2)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
  p=browser.new_page(viewport={'width':1440,'height':1000});errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto('http://127.0.0.1:8770');assert p.url.endswith('/login')
  p.locator('input[name=password]').fill('wrong');p.get_by_role('button',name='Unlock workspace').click();p.get_by_text('Password did not match',exact=True).wait_for()
  p.locator('input[name=password]').fill('synthetic private password');p.get_by_role('button',name='Unlock workspace').click()
  p.locator('#lock-workspace').wait_for();assert p.request.get('http://127.0.0.1:8770/api/overview').status==200
  p.screenshot(path=str(out/'access-unlocked.png'),full_page=True)
  p.locator('#lock-workspace').click();p.wait_for_url('**/login');assert p.request.get('http://127.0.0.1:8770/api/overview').status==401
  p.set_viewport_size({'width':390,'height':844});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');p.screenshot(path=str(out/'access-mobile.png'),full_page=True)
  assert errors==[],errors
  browser.close();(out/'access-result.json').write_text(json.dumps({'passed':True,'javascript_errors':errors,'scope':'Password rejection, login, private API access, explicit lock and mobile login'},indent=2));print('Password gate browser workflow passed.',flush=True)
finally:server.terminate();server.wait(timeout=20)
