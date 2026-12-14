"""Official CNR search: user completes CAPTCHA; VigilAI captures the returned record."""
import asyncio,hashlib,io,json,os,re,threading,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
from fastapi import APIRouter,HTTPException,UploadFile
from pydantic import BaseModel,Field
from . import db
from .ecourts import SEARCH,official_url,provenance_url,MAX_BYTES
from .precedents import require

router=APIRouter()
lock=threading.RLock()
active=set()

class RetrieveIn(BaseModel):
    cnr:str=Field(pattern=r'^[A-Z0-9]{16}$')

def update(jid,state,**details):
    with db.connect() as c:
        c.execute('UPDATE court_retrievals SET status=?,details=?,updated_at=? WHERE id=?',(state,json.dumps(details),db.now(),jid))

def edge():
    for base in (os.environ.get('PROGRAMFILES(X86)',''),os.environ.get('PROGRAMFILES',''),os.environ.get('LOCALAPPDATA','')):
        path=Path(base)/'Microsoft/Edge/Application/msedge.exe'
        if path.is_file():return str(path)
    raise ValueError('Microsoft Edge is required for the official court search')

def latest(cid):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        row=c.execute('SELECT * FROM court_retrievals WHERE case_id=? ORDER BY id DESC LIMIT 1',(cid,)).fetchone()
    if not row:return {'status':'not_started'}
    result=dict(row);result['details']=json.loads(result['details'])
    if result['status']=='complete' and result['details'].get('warnings'):
        result['status']='partial'
    with lock:
        if result['status'] in ('starting','waiting_for_captcha','capturing') and result['id'] not in active:
            result.update(status='interrupted',details={'message':'Application restarted before capture finished. Start retrieval again.'})
    return result

def start(cid,cnr):
    RetrieveIn(cnr=cnr)
    executable=edge()
    with lock:
        with db.connect() as c:
            require(c,'SELECT id FROM cases WHERE id=?',(cid,))
            prior=c.execute('SELECT id,case_id,cnr FROM court_retrievals ORDER BY id DESC LIMIT 20').fetchall()
            for row in prior:
                if row['id'] in active:
                    if row['case_id']==cid and row['cnr']==cnr:return latest(cid)
                    raise ValueError('Finish or close the current official court browser before starting another search')
            now=db.now()
            jid=c.execute('INSERT INTO court_retrievals(case_id,cnr,status,created_at,updated_at) VALUES(?,?,?,?,?)',(cid,cnr,'starting',now,now)).lastrowid
            # This association comes from the user's CNR request, not a court finding.
            c.execute('INSERT INTO ecourt_links VALUES(?,?,?) ON CONFLICT(case_id) DO UPDATE SET cnr=excluded.cnr,updated_at=excluded.updated_at',(cid,cnr,now))
            db.audit(c,'court_retrieval_requested','case',cid,{'cnr':cnr,'association':'user supplied; verify parties against returned record'})
        active.add(jid)
        threading.Thread(target=worker,args=(jid,cid,cnr,executable),daemon=True,name='court-retrieval').start()
    return {'id':jid,'status':'starting','cnr':cnr,'message':'Official eCourts browser is opening with the CNR filled in. Complete its CAPTCHA and click Search. VigilAI will save the returned history automatically; no manual upload is needed. This window closes after capture. Check court_retrieval_status for imported document IDs.'}

def matches(text,cnr):
    compact=re.sub(r'[\s-]','',text).upper()
    return cnr in compact and any(term in text.lower() for term in ('case status','case details','filing number','registration number'))

def order_url(payload):
    # ajaxCall() adds status=true in JavaScript AFTER receiving the JSON.
    # A successful wire response can contain order/app_token with no status.
    if not isinstance(payload,dict) or payload.get('errormsg') or payload.get('status') is False:
        raise ValueError('Official portal rejected the order request')
    value=payload.get('order')
    if not isinstance(value,str) or not value.strip():raise ValueError('Order viewer returned no PDF link')
    return official_url(urljoin(SEARCH,value))

def store(cid,cnr,content,name,url,method):
    if len(content)>MAX_BYTES:raise ValueError('Record exceeds 30 MB')
    from .app import upload
    # Playwright's synchronous facade still owns an event loop on this thread.
    # Run the shared async importer on an independent worker.
    def ingest():
        return asyncio.run(upload(cid,UploadFile(file=io.BytesIO(content),filename=name),kind='eCourts case history' if method=='official_browser_capture' else 'Court order',issued_on=''))
    with ThreadPoolExecutor(max_workers=1) as pool:result=pool.submit(ingest).result()
    with db.connect() as c:
        details={'cnr':cnr,'sha256':hashlib.sha256(content).hexdigest(),'case_match':'Requested CNR matched page text; review parties and facts before relying on it',
                 'provenance':'Browser-rendered copy of official case history, not a court-signed order' if method=='official_browser_capture' else 'PDF obtained from an official link on the captured case page; review applicability'}
        c.execute('INSERT INTO document_origins(case_id,document_id,source_url,method,retrieved_at,details) VALUES(?,?,?,?,?,?)',(cid,result['id'],provenance_url(url),method,db.now(),json.dumps(details)))
        db.audit(c,'court_record_captured','case',cid,{'document_id':result['id'],'cnr':cnr,'method':method})
    return result['id']

def capture(page,cid,cnr):
    official_url(page.url)
    text=page.locator('#history_cnr').inner_text()
    if not matches(text,cnr):raise ValueError('No matching CNR case history was returned; no record imported')
    ids=[];warnings=[]
    try:
        page.emulate_media(media='screen')
        content=page.pdf(format='A4',print_background=True)
        if not content.startswith(b'%PDF'):raise ValueError('Browser did not return a PDF')
        ids.append(store(cid,cnr,content,cnr+'-case-history.pdf',page.url,'official_browser_capture'))
    except Exception:
        # Preserve actual source text even when print-to-PDF is unavailable.
        content=('Official browser capture\nCNR: '+cnr+'\nSource: '+provenance_url(page.url)+'\nRetrieved: '+db.now()+'\n\n'+text).encode('utf-8')
        ids.append(store(cid,cnr,content,cnr+'-case-history.txt',page.url,'official_browser_capture'))
        warnings.append('PDF printing unavailable; saved the displayed case history as text instead.')
    links=page.locator('#history_cnr a[href]').evaluate_all('(items) => items.map(x => ({url:x.href,label:x.innerText}))')
    candidates=[]
    for link in links:
        url=urljoin(page.url,link['url'])
        try:official_url(url)
        except HTTPException:continue
        if '.pdf' in url.lower() and url not in candidates:candidates.append(url)
    # Official eCourts commonly renders order links through displayPdf rather
    # than exposing PDF hrefs. Click only that known read-only viewer action.
    viewers=page.locator('#history_cnr [onclick*="displayPdf("]')
    viewer_count=viewers.count()
    for index in range(min(viewer_count,10)):
        try:
            with page.expect_response(lambda r:'p=home/display_pdf' in r.url,timeout=15000) as received:
                viewers.nth(index).evaluate('(element) => element.click()')
            payload=received.value.json()
            url=order_url(payload)
            # Let the portal apply its rotated token before clicking the next order.
            if payload.get('app_token'):
                page.wait_for_function('(token) => document.querySelector("#app_token")?.value === token',arg=payload['app_token'],timeout=5000)
            if url not in candidates:candidates.append(url)
        except Exception:warnings.append(f'Interactive order link {index+1} did not return an accessible PDF.')
    if viewer_count>10:warnings.append('First 10 interactive order links inspected; more remain on the portal.')
    for number,url in enumerate(candidates[:10],1):
        response=None
        try:
            response=page.context.request.get(url,timeout=20000,max_redirects=0,headers={'Referer':page.url})
            if response.status!=200:raise ValueError('HTTP '+str(response.status))
            if int(response.headers.get('content-length','0'))>MAX_BYTES:raise ValueError('PDF exceeds 30 MB')
            content=response.body()
            if not content.startswith(b'%PDF'):raise ValueError('Link requires an additional portal interaction')
            ids.append(store(cid,cnr,content,f'{cnr}-order-{number}.pdf',url,'official_browser_pdf'))
        except Exception:warnings.append(f'Order link {number} could not be downloaded automatically; open it in the official portal.')
        finally:
            if response:response.dispose()
    if len(candidates)>10:warnings.append('First 10 direct PDF links processed; more links remain on the portal.')
    if not candidates and viewer_count:warnings.append('Order links were listed but none could be downloaded. Retry retrieval to obtain the missing orders.')
    return {'document_ids':ids,'history_document_id':ids[0],'order_document_ids':ids[1:],
            'message':f'Case history saved; {len(ids)-1} order PDF(s) imported. '+('Some records could not be retrieved; review the warnings and retry.' if warnings else 'Open imported records to read the captured pages.'),
            'warnings':warnings,'cnr':cnr}

def worker(jid,cid,cnr,executable):
    browser=None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            # A fresh context has no access to the user's ordinary browser profile.
            browser=pw.chromium.launch(executable_path=executable,headless=False)
            context=browser.new_context(accept_downloads=False)
            page=context.new_page()
            page.goto(SEARCH,wait_until='domcontentloaded',timeout=45000)
            page.locator('#cino').fill(cnr)
            page.locator('#fcaptcha_code').focus()
            update(jid,'waiting_for_captcha',message='Complete the CAPTCHA in the official eCourts window and click Search. The result will be imported automatically.',cnr=cnr)
            deadline=time.monotonic()+600
            while time.monotonic()<deadline:
                if page.is_closed():raise ValueError('Court browser closed before a matching result was captured. Start retrieval again.')
                try:
                    official_url(page.url)
                    result=page.locator('#history_cnr')
                    text=result.inner_text(timeout=1000) if result.count() else ''
                    if matches(text,cnr):
                        update(jid,'capturing',message='Saving official court history and accessible PDF links.')
                        details=capture(page,cid,cnr)
                        update(jid,'partial' if details['warnings'] else 'complete',**details)
                        return
                except HTTPException:raise ValueError('Court browser left the official eCourts site; no record captured')
                page.wait_for_timeout(750)
            raise ValueError('Court search timed out waiting for the CAPTCHA and matching result. Start retrieval again.')
    except Exception as error:
        update(jid,'failed',message=str(error)[:700],cnr=cnr)
    finally:
        if browser:
            try:browser.close()
            except Exception:pass
        with lock:active.discard(jid)

@router.post('/api/cases/{cid}/ecourts/retrieve')
def retrieve(cid:int,data:RetrieveIn):
    try:return start(cid,data.cnr)
    except ValueError as error:raise HTTPException(422,str(error))

@router.get('/api/cases/{cid}/ecourts/retrieval')
def retrieval(cid:int):return latest(cid)
