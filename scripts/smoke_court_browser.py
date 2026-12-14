import os,tempfile,sys,json
from pathlib import Path
root=Path.cwd();sys.path.insert(0,str(root));os.environ['VIGIL_DATA']=tempfile.mkdtemp(prefix='court-browser-check-',dir=root/'tmp')
from vigil import db,court_browser as court
db.init()
from playwright.sync_api import sync_playwright
with db.connect() as c:
    cid=c.execute('INSERT INTO cases(title,number,created_at) VALUES(?,?,?)',('SYNTHETIC official capture test','TEST',db.now())).lastrowid
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=court.edge(),headless=True)
    page=browser.new_page()
    page.goto(court.SEARCH,wait_until='domcontentloaded',timeout=45000)
    page.locator('#cino').fill('ZZZZ000000000001')
    assert page.locator('#cino').input_value()=='ZZZZ000000000001'
    assert page.locator('#fcaptcha_code').is_visible()
    print('PASS: official CNR input and CAPTCHA detected; no CAPTCHA submitted',flush=True)
    page.route('**/*',lambda route:route.fulfill(content_type='text/html',body='<html><body><main id="history_cnr"><h1>Case Details</h1><p>ZZZZ000000000001</p><p>SYNTHETIC TEST RECORD ONLY</p><p>Filing Number TEST/1</p></main></body></html>'))
    page.goto(court.SEARCH)
    result=court.capture(page,cid,'ZZZZ000000000001')
    with db.connect() as c:
        doc=c.execute('SELECT name,text FROM documents WHERE id=?',(result['document_ids'][0],)).fetchone()
        assert doc['name'].endswith('.pdf') and 'SYNTHETIC TEST RECORD ONLY' in doc['text']
    print('PASS: real Edge PDF capture imported with extracted text and provenance',flush=True)
    browser.close()
(root/'tmp/court-browser-smoke.json').write_text(json.dumps({'passed':True,'scope':'Live official search controls; synthetic result PDF capture and import. No official case details retrieved.'},indent=2))
