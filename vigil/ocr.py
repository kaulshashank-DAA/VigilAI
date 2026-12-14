"""Offline OCR proposals with explicit original-page review and immutable history."""
import hashlib,json,subprocess,sys
from typing import Literal
from fastapi import APIRouter,HTTPException,Response
from pydantic import BaseModel,Field
import pymupdf
from . import db
from .precedents import require

router=APIRouter()
MODELS=db.ROOT/'data'/'ocr-models'

class OCRRequest(BaseModel):
    languages:list[str]=Field(default_factory=lambda:['eng'],min_length=1,max_length=3)

class Review(BaseModel):
    decision:Literal['accepted','rejected']
    text:str=Field(default='',max_length=100000)
    compared_with_original:bool=False

def original(did,page):
    with db.connect() as c:
        d=dict(require(c,'SELECT * FROM documents WHERE id=?',(did,)))
        old=require(c,'SELECT text FROM document_pages WHERE document_id=? AND page=?',(did,page))['text']
    path=(db.DATA/d['path']).resolve()
    if not path.is_relative_to(db.DATA.resolve()) or not path.is_file():raise HTTPException(409,'Original is unavailable')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=d['sha256']:raise HTTPException(409,'Original hash mismatch')
    if path.suffix.lower() not in ('.pdf','.png','.jpg','.jpeg'):raise HTTPException(422,'Page OCR supports PDF, PNG and JPEG originals')
    return d,path,old

@router.get('/api/ocr/languages')
def languages():
    return {'languages':sorted(p.stem for p in MODELS.glob('*.traineddata'))}

@router.get('/api/documents/{did}/pages/{page}/image')
def page_image(did:int,page:int):
    _,path,_=original(did,page)
    with pymupdf.open(path) as pdf:
        p=pdf[page-1]
        scale=min(110/72,(8000000/(p.rect.width*p.rect.height))**0.5)
        return Response(p.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False).tobytes('png'),media_type='image/png',headers={'Cache-Control':'no-store'})

@router.post('/api/documents/{did}/pages/{page}/ocr')
def propose(did:int,page:int,data:OCRRequest):
    d,path,old=original(did,page)
    available=languages()['languages']
    if any(x not in available for x in data.languages):raise HTTPException(422,'OCR language is not installed')
    hashes={x:hashlib.sha256((MODELS/(x+'.traineddata')).read_bytes()).hexdigest() for x in data.languages}
    try:
        command=[sys.executable,'--ocr-worker'] if getattr(sys,'frozen',False) else [sys.executable,'-m','vigil.ocr_worker']
        result=subprocess.run(command+[str(path),str(page),'+'.join(data.languages),str(MODELS)],cwd=db.ROOT,capture_output=True,text=True,encoding='utf-8',timeout=90,creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0)
    except subprocess.TimeoutExpired:raise HTTPException(408,'OCR exceeded 90 seconds; original remains unchanged')
    if result.returncode:raise HTTPException(422,'OCR failed; inspect the original or supply a transcript')
    candidate=result.stdout.strip()[:100000]
    with db.connect() as c:
        cur=c.execute('INSERT INTO ocr_reviews(document_id,page,languages,model_hashes,original_hash,previous_text,candidate,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(did,page,json.dumps(data.languages),json.dumps(hashes),d['sha256'],old,candidate,'pending',db.now()))
        db.audit(c,'ocr_proposal','document',did,{'review_id':cur.lastrowid,'page':page,'models':hashes})
        return {'id':cur.lastrowid,'candidate':candidate,'status':'pending','note':'Compare every line with the original, especially names, dates, amounts and section numbers.'}

@router.get('/api/documents/{did}/ocr-reviews')
def history(did:int):
    with db.connect() as c:
        require(c,'SELECT id FROM documents WHERE id=?',(did,))
        return [dict(r) for r in c.execute('SELECT * FROM ocr_reviews WHERE document_id=? ORDER BY id DESC',(did,))]

@router.post('/api/documents/{did}/ocr-reviews/{rid}')
def review(did:int,rid:int,data:Review):
    if data.decision=='accepted' and (not data.compared_with_original or not data.text.strip()):raise HTTPException(422,'Compare the transcript with the original and provide non-empty reviewed text')
    with db.connect() as c:
        r=require(c,'SELECT * FROM ocr_reviews WHERE id=? AND document_id=?',(rid,did))
        if r['status']!='pending':raise HTTPException(409,'This review is already closed')
        d,path,old=original(did,r['page'])
        if data.decision=='accepted':
            if old!=r['previous_text']:raise HTTPException(409,'Page text changed after this proposal; generate a fresh proposal')
            c.execute('UPDATE document_pages SET text=? WHERE document_id=? AND page=?',(data.text,did,r['page']))
            texts=[row[0] for row in c.execute('SELECT text FROM document_pages WHERE document_id=? ORDER BY page',(did,))]
            c.execute('UPDATE documents SET text=?,status=? WHERE id=?',('\n\n'.join(texts),'user_reviewed_transcript_partial',did))
            # A new evidence event invalidates existing plans through their entry snapshots.
            c.execute('INSERT INTO entries(case_id,kind,event_date,title,detail,document_id,page,created_at) VALUES(?,?,?,?,?,?,?,?)',(d['case_id'],'Transcript review',db.now()[:10],'Document transcript revised','User accepted an OCR transcript after comparison with the original. Recheck dependent assertions and drafts.',did,r['page'],db.now()))
            c.execute("UPDATE drafts SET status='needs_review_after_transcript_change' WHERE case_id=?",(d['case_id'],))
        c.execute('UPDATE ocr_reviews SET reviewed_text=?,status=?,reviewed_at=? WHERE id=?',(data.text if data.decision=='accepted' else '',data.decision,db.now(),rid))
        db.audit(c,'ocr_review','document',did,{'review_id':rid,'decision':data.decision,'compared_with_original':data.compared_with_original})
    return {'status':data.decision}
