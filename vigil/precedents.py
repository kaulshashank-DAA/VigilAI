"""Pinpoint authorities and explicit, case-specific applicability assessments."""
import json
import re
from datetime import date
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from . import db

router=APIRouter()

def require(c,sql,args):
    r=c.execute(sql,args).fetchone()
    if not r:raise HTTPException(404,'Record not found in this matter or library')
    return dict(r)

def normalized(s):return ' '.join(s.split()).casefold()

class PrecedentIn(BaseModel):
    source_id:str=Field(min_length=1,max_length=150)
    file_id:int
    page:int=Field(ge=1)
    citation:str=Field(min_length=3,max_length=400)
    court:str=Field(min_length=3,max_length=200)
    decision_date:date
    bench:str=Field(default='Not recorded',max_length=500)
    issues:str=Field(min_length=5,max_length=2000)
    material_facts:str=Field(min_length=10,max_length=5000)
    holding:str=Field(min_length=10,max_length=5000)
    paragraph:str=Field(min_length=1,max_length=150)
    quote:str=Field(min_length=25,max_length=5000)
    limitations:str=Field(min_length=10,max_length=5000)
    treatment:str=Field(default='Subsequent treatment not verified',min_length=10,max_length=2000)
    original_reviewed:bool=False

def insert_precedent(c,data):
    if not data.original_reviewed:raise HTTPException(422,'Review the original judgment and its context first')
    source=require(c,"SELECT id,title,kind,url FROM sources WHERE id=?",(data.source_id,))
    if source['kind']!='JUDGMENT':raise HTTPException(422,'A precedent must reference a judgment source')
    f=require(c,'SELECT * FROM files WHERE id=? AND source_id=?',(data.file_id,data.source_id))
    page=require(c,'SELECT text FROM pages WHERE file_id=? AND page=?',(data.file_id,data.page))
    if normalized(data.quote) not in normalized(page['text']):
        raise HTTPException(422,'Quoted passage does not match this extracted PDF page. Check the original, page number and OCR; do not invent a quotation.')
    details=data.model_dump(mode='json')
    details.update(title=source['title'],url=f['url'],verification='quotation_matched_to_extracted_page; legal interpretation requires review')
    cur=c.execute('INSERT INTO precedents(source_id,file_id,page,details,source_hash,created_at) VALUES(?,?,?,?,?,?)',
        (data.source_id,data.file_id,data.page,json.dumps(details),f['sha256'],db.now()))
    db.audit(c,'create','precedent',cur.lastrowid,details)
    return cur.lastrowid

@router.post('/api/precedents')
def create_precedent(data:PrecedentIn):
    with db.connect() as c:return {'id':insert_precedent(c,data)}

@router.get('/api/precedents')
def search_precedents(q:str='',offset:int=0):
    # Literal text discovery only: relevance is not an assessment of legal similarity.
    terms=re.findall(r'\w+',q)[:12]
    where=' AND '.join('p.details LIKE ?' for _ in terms) or '1=1'
    args=['%'+t+'%' for t in terms]
    with db.connect() as c:
        total=c.execute('SELECT count(*) FROM precedents p WHERE '+where,args).fetchone()[0]
        rows=c.execute('SELECT p.* FROM precedents p WHERE '+where+' ORDER BY p.id DESC LIMIT 50 OFFSET ?',args+[max(0,offset)]).fetchall()
        judgments=[dict(r) for r in c.execute("SELECT s.id,s.title,(SELECT count(*) FROM precedents p WHERE p.source_id=s.id) AS annotated_holdings FROM sources s WHERE s.kind='JUDGMENT' ORDER BY s.title LIMIT 200")]
    return {'total':total,'items':[{**dict(r),'details':json.loads(r['details'])} for r in rows], 'judgments':judgments,
        'scope':'Search finds candidate passages, not automatically similar or binding cases. Subsequent treatment is not comprehensively checked.'}

@router.get('/api/precedent-pages/{fid}/{page}')
def precedent_page(fid:int,page:int):
    with db.connect() as c:
        f=require(c,"SELECT f.*,s.title FROM files f JOIN sources s ON s.id=f.source_id WHERE f.id=? AND s.kind='JUDGMENT'",(fid,))
        p=require(c,'SELECT text FROM pages WHERE file_id=? AND page=?',(fid,page))
    return {**f,'text':p['text'],'page':page}

class ApplicationIn(BaseModel):
    precedent_id:int
    stance:Literal['supporting','adverse','distinguishable']
    issue:str=Field(min_length=10,max_length=3000)
    similarities:str=Field(min_length=10,max_length=5000)
    differences:str=Field(min_length=10,max_length=5000)
    application:str=Field(min_length=10,max_length=5000)
    counterargument:str=Field(min_length=10,max_length=5000)
    court_weight:str=Field(min_length=10,max_length=3000)
    treatment_check:str=Field(min_length=10,max_length=3000)
    remedy:str=Field(min_length=5,max_length=3000)
    document_id:int
    page:int=Field(ge=1)
    reviewed:bool=False

@router.post('/api/cases/{cid}/precedents')
def apply_precedent(cid:int,data:ApplicationIn):
    if not data.reviewed:raise HTTPException(422,'Review factual similarity, differences, court hierarchy and subsequent treatment')
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        require(c,'SELECT p.page FROM document_pages p JOIN documents d ON d.id=p.document_id WHERE d.case_id=? AND p.document_id=? AND p.page=?',(cid,data.document_id,data.page))
        p=require(c,'SELECT * FROM precedents WHERE id=?',(data.precedent_id,))
        p['details']=json.loads(p['details'])
        cur=c.execute('INSERT INTO case_precedents(case_id,precedent_id,assessment,snapshot,created_at) VALUES(?,?,?,?,?)',
            (cid,data.precedent_id,json.dumps(data.model_dump()),json.dumps(p),db.now()))
        db.audit(c,'apply','case_precedent',cur.lastrowid,data.model_dump())
        return {'id':cur.lastrowid}

def applications(c,cid,included_only=True):
    rows=c.execute('SELECT * FROM case_precedents WHERE case_id=?'+(" AND status='included'" if included_only else '')+' ORDER BY id',(cid,)).fetchall()
    results=[]
    for row in rows:
        item=dict(row)
        for k in ('assessment','snapshot'):item[k]=json.loads(item[k])
        snap=item['snapshot'];detail=snap['details']
        current=c.execute('SELECT sha256 FROM files WHERE source_id=? AND url=? ORDER BY id DESC LIMIT 1',(snap['source_id'],detail['url'])).fetchone()
        item['source_changed']=bool(current and current[0]!=snap['source_hash'])
        results.append(item)
    return results

@router.get('/api/cases/{cid}/precedents')
def case_applications(cid:int):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        return applications(c,cid,False)

class InclusionIn(BaseModel):
    status:Literal['included','withdrawn']

@router.patch('/api/cases/{cid}/precedents/{aid}')
def inclusion(cid:int,aid:int,data:InclusionIn):
    with db.connect() as c:
        require(c,'SELECT id FROM case_precedents WHERE id=? AND case_id=?',(aid,cid))
        c.execute('UPDATE case_precedents SET status=? WHERE id=?',(data.status,aid))
        db.audit(c,'status_change','case_precedent',aid,data.model_dump())
    return {'ok':True}

def format_applications(items):
    if not items:return 'PRECEDENT RESEARCH GAP: No case-specific precedent assessment has been recorded. Do not describe this draft as supported by closely matching authority. Research both supportive and adverse decisions before reliance.'
    blocks=['PRECEDENT APPLICATION — USER-REVIEWED ANALYSIS, SUBJECT TO ADVOCATE VERIFICATION']
    for item in items:
        a=item['assessment'];s=item['snapshot'];p=s['details']
        blocks.append(f'''[P:{item['id']}] {p['title']} | {p['citation']} | {p['court']} | {p['decision_date']}
Source: {p['url']} | PDF page {s['page']} | Paragraph {p['paragraph']} | SHA-256 {s['source_hash']}
Quoted passage: {p['quote']}
Holding (reviewer's interpretation): {p['holding']}
Material facts of precedent: {p['material_facts']}
Issue in this case: {a['issue']} | Position: {a['stance']}
Matching facts: {a['similarities']}
Material differences: {a['differences']}
Why applicable / why distinguishable: {a['application']}
Case evidence: [D:{a['document_id']}:p{a['page']}]
Court hierarchy and precedential weight: {a['court_weight']}
Limits of holding: {p['limitations']}
Known subsequent treatment: {p['treatment']}
Case-specific treatment review: {a['treatment_check']}
Likely opposing distinction / counterargument: {a['counterargument']}
Requested remedy and connection to holding: {a['remedy']}
Source changed since assessment: {item['source_changed']}. Matching text verifies a quotation, not the legal conclusion.''')
    return '\n\n'.join(blocks)
