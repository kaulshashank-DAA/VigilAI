"""Reproduce official raw order JSON (no client-added status) in real Edge."""
import json,os,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
os.environ['VIGIL_DATA']=tempfile.mkdtemp(prefix='seven-orders-',dir=root/'tmp')
from vigil import db,court_browser as court
from playwright.sync_api import sync_playwright
import pymupdf
db.init()
with db.connect() as c:
    cid=c.execute('INSERT INTO cases(title,number,created_at) VALUES(?,?,?)',('Synthetic order capture','TEST',db.now())).lastrowid
html='''<html><body><input id="app_token" value="initial"><main id="history_cnr">
<h1>Case Details</h1><p>ZZZZ000000000001</p><p>SYNTHETIC RECORD ONLY</p>'''+''.join(f'<a href="#" onclick="displayPdf({i});return false">Order {i}</a>' for i in range(1,8))+'''</main>
<script>async function displayPdf(n){const response=await fetch('/ecourtindia_v6/?p=home/display_pdf',{method:'POST',body:JSON.stringify({n,token:document.querySelector('#app_token').value})});const data=await response.json();document.querySelector('#app_token').value=data.app_token;}</script></body></html>'''
seen=[]
def route(request):
    url=request.request.url
    if 'p=home/display_pdf' in url:
        body=json.loads(request.request.post_data);n=body['n']
        assert body['token']==('initial' if n==1 else f'token-{n-1}')
        seen.append(n)
        request.fulfill(json={'order':f'orders/{n}.pdf','app_token':f'token-{n}'})
    elif '/orders/' in url:
        with pymupdf.open() as pdf:
            page=pdf.new_page();page.insert_text((50,50),'Synthetic order '+url.rsplit('/',1)[-1]);content=pdf.tobytes()
        request.fulfill(content_type='application/pdf',body=content)
    else:request.fulfill(content_type='text/html',body=html)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=court.edge(),headless=True)
    context=browser.new_context();page=context.new_page();page.route('**/*',route)
    page.goto(court.SEARCH)
    # APIRequestContext bypasses page.route, so serve PDF responses from the
    # same deterministic fixture while retaining the real DOM/response loop.
    original=court.store
    class Response:
        status=200;headers={}
        def __init__(self,url):self.url=url
        def body(self):
            with pymupdf.open() as pdf:
                pdf.new_page().insert_text((50,50),'Synthetic order '+self.url.rsplit('/',1)[-1]);return pdf.tobytes()
        def dispose(self):pass
    from unittest.mock import patch
    with patch.object(type(context.request),'get',lambda self,url,**kw:Response(url)):
        result=court.capture(page,cid,'ZZZZ000000000001')
    assert seen==list(range(1,8)),seen
    assert len(result['order_document_ids'])==7 and len(result['document_ids'])==8,result
    assert not result['warnings'],result
    with db.connect() as c:
        assert c.execute('SELECT count(*) FROM document_origins WHERE case_id=?',(cid,)).fetchone()[0]==8
    browser.close()
out={'passed':True,'scope':'Real Edge DOM and AJAX responses with seven synthetic orders; HTTP PDF bodies supplied by fixture; all eight records imported with provenance.'}
(root/'tmp/seven-orders-smoke.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
