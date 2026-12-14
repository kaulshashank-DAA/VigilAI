"""Official public downloads and transparent browser-assisted imports."""
import hashlib,io,ipaddress,json,socket
from urllib.parse import urlsplit,urlunsplit,urljoin,parse_qsl,urlencode
import requests
from fastapi import APIRouter,HTTPException,UploadFile
from pydantic import BaseModel,Field
from . import db
from .precedents import require

router=APIRouter()
SEARCH='https://services.ecourts.gov.in/ecourtindia_v6/'
MAX_BYTES=30*1024*1024

def official_url(url,resolve=False):
    try:
        p=urlsplit(url);host=p.hostname or ''
        if p.scheme!='https' or p.username or p.password or p.port not in (None,443) or not (host=='ecourts.gov.in' or host.endswith('.ecourts.gov.in')):raise ValueError()
        if resolve:
            addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
            if not addresses or any(not ipaddress.ip_address(r[4][0]).is_global for r in addresses):raise ValueError()
    except (ValueError,OSError):raise HTTPException(422,'Use an official public HTTPS eCourts URL. Private-network addresses and other hosts are not accepted.')
    return url

def provenance_url(url):
    p=urlsplit(url)
    query=[(k,'[redacted]' if any(t in k.lower() for t in ('token','captcha','session','password','secret')) else v) for k,v in parse_qsl(p.query,keep_blank_values=True)]
    return urlunsplit((p.scheme,p.netloc,p.path,urlencode(query),''))

def fetch_pdf(url):
    current=url
    with requests.Session() as session:
        for _ in range(6):
            official_url(current,resolve=True)
            try:
                with session.get(current,stream=True,allow_redirects=False,timeout=(15,45),headers={'User-Agent':'VigilAI/0.1 user-requested public document import'}) as r:
                    if r.status_code in (301,302,303,307,308):
                        current=urljoin(current,r.headers.get('Location',''));continue
                    if r.status_code in (401,403,429):raise HTTPException(422,'eCourts requires browser access or has limited this request. Open the official site, complete its checks, download the record and upload it here.')
                    r.raise_for_status()
                    if int(r.headers.get('Content-Length','0'))>MAX_BYTES:raise HTTPException(413,'Maximum document size is 30 MB')
                    content=bytearray()
                    for chunk in r.iter_content(65536):
                        content.extend(chunk)
                        if len(content)>MAX_BYTES:raise HTTPException(413,'Maximum document size is 30 MB')
                    if not content.startswith(b'%PDF'):raise HTTPException(422,'This link did not return a PDF; it may be a CAPTCHA, session page or case-search result. Download/print the record as PDF in your browser, then upload it.')
                    return bytes(content),current
            except requests.RequestException:raise HTTPException(502,'The official download failed. No case status has been inferred; try the browser-assisted import.')
            except ValueError:raise HTTPException(502,'The source returned invalid download metadata')
    raise HTTPException(422,'Too many redirects; use the official browser download')

class LinkIn(BaseModel):
    cnr:str=Field(pattern=r'^([A-Z0-9]{16})?$')

@router.put('/api/cases/{cid}/ecourts')
def link_case(cid:int,data:LinkIn):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        c.execute('INSERT INTO ecourt_links VALUES(?,?,?) ON CONFLICT(case_id) DO UPDATE SET cnr=excluded.cnr,updated_at=excluded.updated_at',(cid,data.cnr,db.now()))
        db.audit(c,'link','ecourts',cid,data.model_dump())
    return {'ok':True}

@router.get('/api/cases/{cid}/ecourts')
def get_link(cid:int):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        r=c.execute('SELECT * FROM ecourt_links WHERE case_id=?',(cid,)).fetchone()
        origins=[{**dict(x),'details':json.loads(x['details'])} for x in c.execute('SELECT * FROM document_origins WHERE case_id=? ORDER BY id DESC',(cid,))]
    return {'cnr':r['cnr'] if r else '', 'search_url':SEARCH,'high_court_url':'https://hcservices.ecourts.gov.in/', 'origins':origins,
        'scope':'Official CNR retrieval fills the search and captures matching history after you complete CAPTCHA. Accessible order PDFs are imported with provenance. Public PDF downloads and manual imports are also available. No CAPTCHA solving or automatic legal interpretation.'}

class DownloadIn(BaseModel):
    url:str=Field(min_length=10,max_length=4000)
    name:str=Field(default='ecourts-record.pdf',min_length=1,max_length=200)
    kind:str=Field(default='Court order',max_length=100)
    confirmed_case:bool=False

@router.post('/api/cases/{cid}/ecourts/download')
async def download(cid:int,data:DownloadIn):
    if not data.confirmed_case:raise HTTPException(422,'Check that the selected record belongs to this matter')
    with db.connect() as c:require(c,'SELECT id FROM cases WHERE id=?',(cid,))
    from starlette.concurrency import run_in_threadpool
    content,final_url=await run_in_threadpool(fetch_pdf,official_url(data.url))
    from .app import upload
    name=data.name if data.name.lower().endswith('.pdf') else data.name+'.pdf'
    result=await upload(cid,UploadFile(file=io.BytesIO(content),filename=name),kind=data.kind,issued_on='')
    with db.connect() as c:
        detail={'url_sha256':hashlib.sha256(data.url.encode()).hexdigest(),'file_sha256':hashlib.sha256(content).hexdigest(),'case_match':'user-confirmed, not independently established'}
        c.execute('INSERT INTO document_origins(case_id,document_id,source_url,method,retrieved_at,details) VALUES(?,?,?,?,?,?)',(cid,result['id'],provenance_url(final_url),'public_url_download',db.now(),json.dumps(detail)))
        db.audit(c,'download','ecourts_document',result['id'],detail)
    return result

class OriginIn(BaseModel):
    document_id:int
    source_url:str=Field(max_length=4000)
    retrieved_on:str=Field(default='',max_length=100)
    description:str=Field(min_length=5,max_length=2000)

@router.post('/api/cases/{cid}/ecourts/browser-import')
def browser_origin(cid:int,data:OriginIn):
    official_url(data.source_url)
    with db.connect() as c:
        d=require(c,'SELECT sha256 FROM documents WHERE id=? AND case_id=?',(data.document_id,cid))
        detail={'retrieved_on_as_reported':data.retrieved_on,'description':data.description,'sha256':d['sha256'],'provenance':'Source attribution supplied by user; not fetched or independently authenticated by VigilAI'}
        cur=c.execute('INSERT INTO document_origins(case_id,document_id,source_url,method,retrieved_at,details) VALUES(?,?,?,?,?,?)',(cid,data.document_id,provenance_url(data.source_url),'browser_upload_user_attributed',db.now(),json.dumps(detail)))
        db.audit(c,'attribute','ecourts_document',data.document_id,detail)
        return {'id':cur.lastrowid}
