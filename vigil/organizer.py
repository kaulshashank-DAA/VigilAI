"""Logical folders and document registers; original files never renamed or altered."""
import csv,io,json
from datetime import date
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from . import db
from .precedents import require

router=APIRouter()
CATEGORIES=['Complaints and FIRs','Notices and summons','Replies and submissions','Evidence and statements','Court orders','Court petitions and applications','eCourts records','Correspondence','Acknowledgements and service','Other / needs classification']
KIND_CATEGORY={'Women cell complaint':CATEGORIES[0],'Women’s-cell complaint':CATEGORIES[0],'Complaint / FIR':CATEGORIES[0],'FIR':CATEGORIES[0],'Notice to appear / request letter':CATEGORIES[1],'Court notice':CATEGORIES[1],'Submission':CATEGORIES[2],'Reply':CATEGORIES[2],'Evidence':CATEGORIES[3],'Statement':CATEGORIES[3],'Court order':CATEGORIES[4],'Petition / application':CATEGORIES[5],'eCourts case history':CATEGORIES[6],'Correspondence':CATEGORIES[7],'Acknowledgement / service proof':CATEGORIES[8]}

class DetailIn(BaseModel):
    title:str=Field(default='',max_length=250)
    category:Literal['Complaints and FIRs','Notices and summons','Replies and submissions','Evidence and statements','Court orders','Court petitions and applications','eCourts records','Correspondence','Acknowledgements and service','Other / needs classification']
    reference_number:str=Field(default='',max_length=200)
    issuer:str=Field(default='',max_length=500)
    document_date:date|None=None
    received_date:date|None=None
    notes:str=Field(default='',max_length=5000)
    related_document_id:int|None=None
    relationship:Literal['none','supplements','supersedes','responds_to','attachment_to']='none'

@router.put('/api/cases/{cid}/documents/{did}/details')
def edit_details(cid:int,did:int,data:DetailIn):
    if bool(data.related_document_id)!=(data.relationship!='none'):raise HTTPException(422,'Select both a related document and its relationship, or neither')
    if data.related_document_id==did:raise HTTPException(422,'A document cannot refer to itself as a related version')
    with db.connect() as c:
        require(c,'SELECT id FROM documents WHERE id=? AND case_id=?',(did,cid))
        if data.related_document_id:require(c,'SELECT id FROM documents WHERE id=? AND case_id=?',(data.related_document_id,cid))
        old=c.execute('SELECT details FROM document_details WHERE document_id=?',(did,)).fetchone()
        details=data.model_dump(mode='json')
        c.execute('INSERT INTO document_details VALUES(?,?,?) ON CONFLICT(document_id) DO UPDATE SET details=excluded.details,updated_at=excluded.updated_at',(did,json.dumps(details),db.now()))
        db.audit(c,'organize','document',did,{'case_id':cid,'before':json.loads(old[0]) if old else None,'after':details})
    return {'ok':True}

def register(c,cid):
    docs=c.execute('SELECT d.id,d.name,d.kind,d.issued_on,d.pages,d.status,d.sha256,d.created_at,m.details FROM documents d LEFT JOIN document_details m ON m.document_id=d.id WHERE d.case_id=? ORDER BY d.id',(cid,)).fetchall()
    origins={};stages={};exhibits={}
    for r in c.execute('SELECT document_id,source_url,method FROM document_origins WHERE case_id=?',(cid,)):origins.setdefault(r['document_id'],[]).append(dict(r))
    for r in c.execute('SELECT id,details FROM procedure_intakes WHERE case_id=?',(cid,)):
        d=json.loads(r['details'])
        for s in d['slots']:
            if s['document_id']:stages.setdefault(s['document_id'],[]).append({'intake_id':r['id'],'stage':d['stage'],'role':s['role'],'page':s['page']})
    for r in c.execute('SELECT id,document_id,page_start,page_end,details FROM exhibits WHERE case_id=?',(cid,)):
        exhibits.setdefault(r['document_id'],[]).append({'id':r['id'],'page_start':r['page_start'],'page_end':r['page_end'],'proposition':json.loads(r['details'])['proposition']})
    result=[]
    for row in docs:
        r=dict(row);meta=json.loads(r.pop('details') or '{}');r.update(annexure=f'A-{r["id"]:04d}',title=meta.get('title') or r['name'],category=meta.get('category',KIND_CATEGORY.get(r['kind'],CATEGORIES[-1])),document_date=meta['document_date'] if 'document_date' in meta else (r['issued_on'] or None),metadata=meta,origins=origins.get(r['id'],[]),procedure_links=stages.get(r['id'],[]),evidence_links=exhibits.get(r['id'],[]))
        result.append(r)
    return result

@router.get('/api/cases/{cid}/document-register')
def get_register(cid:int):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        return {'documents':register(c,cid),'categories':CATEGORIES,'note':'Folders follow the chosen document type or user classification. No dates, issuers or legal effect are inferred from filenames.'}

def register_csv(rows):
    out=io.StringIO(newline='');writer=csv.writer(out)
    def safe(value):
        s=str(value or '')
        return "'"+s if s.startswith(('=','+','-','@','\t','\r')) else s
    writer.writerow(['Annexure','Category','Display title','Original filename','Document date','Received date','Issuer','Reference','Pages','Extraction status','SHA-256','Related document','Relationship'])
    for r in rows:
        m=r['metadata'];writer.writerow([safe(v) for v in [r['annexure'],r['category'],r['title'],r['name'],r['document_date'],m.get('received_date'),m.get('issuer'),m.get('reference_number'),r['pages'],r['status'],r['sha256'],m.get('related_document_id'),m.get('relationship')]])
    return out.getvalue()
