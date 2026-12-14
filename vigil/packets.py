"""Evidence annexures and reviewable filing instructions; never invent procedure."""
import hashlib,html,io,json,zipfile
import pymupdf
from datetime import date
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field
from . import db
from .precedents import require,applications,format_applications,normalized
from .document_text import reference_unit

router=APIRouter()

class ExhibitIn(BaseModel):
    document_id:int
    page_start:int=Field(ge=1)
    page_end:int=Field(ge=1)
    proposition:str=Field(min_length=10,max_length=5000)
    relation:Literal['supports','contradicts','context']
    explanation:str=Field(min_length=10,max_length=5000)
    provenance:str=Field(min_length=5,max_length=3000)
    authenticity:str=Field(default='Not independently verified',min_length=5,max_length=3000)
    limitations:str=Field(default='Admissibility, completeness and evidentiary weight require review',min_length=5,max_length=3000)

@router.post('/api/cases/{cid}/exhibits')
def add_exhibit(cid:int,data:ExhibitIn):
    with db.connect() as c:
        d=require(c,'SELECT * FROM documents WHERE id=? AND case_id=?',(data.document_id,cid))
        if data.page_end<data.page_start or data.page_end>d['pages']:raise HTTPException(422,'Annexure page range is outside the document')
        cur=c.execute('INSERT INTO exhibits(case_id,document_id,page_start,page_end,details,created_at) VALUES(?,?,?,?,?,?)',
            (cid,data.document_id,data.page_start,data.page_end,json.dumps(data.model_dump()),db.now()))
        db.audit(c,'create','exhibit',cur.lastrowid,data.model_dump())
        return {'id':cur.lastrowid,'annexure':f'A-{data.document_id:04d}'}

def exhibit_rows(c,cid):
    return [{**dict(r),'details':json.loads(r['details']),'annexure':f'A-{r["document_id"]:04d}'} for r in c.execute('SELECT e.*,d.name,d.sha256,d.pages FROM exhibits e JOIN documents d ON d.id=e.document_id WHERE e.case_id=? ORDER BY e.id',(cid,))]

def evidence_text(c,cid):
    rows=exhibit_rows(c,cid)
    blocks=['FACTUAL EVIDENCE / ANNEXURES — supplied material, not automatically established proof']
    if not rows:blocks.append('No proposition-to-exhibit mapping has been recorded. Review the originals and identify which pages support or contradict each material assertion before reliance.')
    for r in rows:
        d=r['details'];blocks.append(f"{r['annexure']}: {r['name']}, {reference_unit(r['name'])} {r['page_start']}-{r['page_end']} [D:{r['document_id']}:p{r['page_start']}]\nProposition: {d['proposition']}\nRelationship: {d['relation']}\nExplanation: {d['explanation']}\nProvenance: {d['provenance']}\nAuthenticity: {d['authenticity']}\nLimits: {d['limitations']}\nSHA-256: {r['sha256']}")
    return '\n\n'.join(blocks)

class FilingIn(BaseModel):
    sequence:int=Field(ge=1,le=1000)
    title:str=Field(min_length=5,max_length=300)
    forum:str=Field(min_length=5,max_length=1000)
    channel:str=Field(min_length=5,max_length=2000)
    timing:str=Field(min_length=5,max_length=3000)
    target_date:date|None=None
    procedure_basis:str=Field(min_length=10,max_length=5000)
    verification_status:Literal['unverified','user_checked_with_source','counsel_review_recorded']='unverified'
    reviewed_by:str=Field(default='',max_length=500)
    reference_document_id:int|None=None
    reference_page:int|None=Field(default=None,ge=1)
    draft_ids:list[int]=Field(default_factory=list,max_length=100)
    document_ids:list[int]=Field(default_factory=list,max_length=100)
    prerequisites:str=Field(min_length=5,max_length=4000)
    service:str=Field(min_length=5,max_length=4000)
    expected_response:str=Field(min_length=5,max_length=4000)
    if_allowed:str=Field(min_length=5,max_length=4000)
    if_opposed:str=Field(min_length=5,max_length=4000)
    if_delayed_or_rejected:str=Field(min_length=5,max_length=4000)

@router.post('/api/cases/{cid}/filing-steps')
def add_filing(cid:int,data:FilingIn):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        for did in data.document_ids:require(c,'SELECT id FROM documents WHERE id=? AND case_id=?',(did,cid))
        for did in data.draft_ids:require(c,'SELECT id FROM drafts WHERE id=? AND case_id=?',(did,cid))
        if data.reference_document_id is not None:
            require(c,'SELECT p.page FROM document_pages p JOIN documents d ON d.id=p.document_id WHERE d.case_id=? AND p.document_id=? AND p.page=?',(cid,data.reference_document_id,data.reference_page))
        if data.verification_status!='unverified' and (not data.reference_document_id or not data.reviewed_by.strip()):raise HTTPException(422,'Record the reviewer and supporting procedural source page; software does not independently approve this instruction')
        cur=c.execute('INSERT INTO filing_steps(case_id,details,created_at) VALUES(?,?,?)',(cid,json.dumps(data.model_dump(mode='json')),db.now()))
        db.audit(c,'create','filing_step',cur.lastrowid,data.model_dump(mode='json'))
        return {'id':cur.lastrowid}

def filing_rows(c,cid):
    return sorted([{**dict(r),'details':json.loads(r['details'])} for r in c.execute('SELECT * FROM filing_steps WHERE case_id=?',(cid,))],key=lambda r:(r['details']['sequence'],r['id']))

@router.get('/api/cases/{cid}/packet-review')
def packet_review(cid:int):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        return {'exhibits':exhibit_rows(c,cid),'filing_steps':filing_rows(c,cid),'notice':'Review records are user-entered attestations. No software certification of authenticity, admissibility, correct forum, limitation or filing readiness.'}

def filing_text(rows):
    if not rows:return 'FILING MAP MISSING. Court, registry, service, fee, prescribed form and actual timing have not been established. Do not infer where or when to file from generic planning text.'
    blocks=['FILING MAP — proposed instructions for review, not proof of filing or guaranteed outcomes']
    for r in rows:
        s=r['details'];blocks.append(f"Step {s['sequence']}: {s['title']}\nWhere: {s['forum']}\nHow: {s['channel']}\nWhen / triggering event: {s['timing']}\nRecorded target date: {s['target_date'] or 'Not established'}\nBasis: {s['procedure_basis']}\nReview status: {s['verification_status']}; reviewer: {s['reviewed_by'] or 'Not recorded'}\nSupporting source: document {s['reference_document_id']}, page {s['reference_page']}\nDrafts: {s['draft_ids']}\nAnnexures: {', '.join(f'A-{i:04d}' for i in s['document_ids']) or 'Not specified'}\nPrerequisites / forms / fees: {s['prerequisites']}\nService and acknowledgement: {s['service']}\nPossible response (not a prediction): {s['expected_response']}\nIf allowed: {s['if_allowed']}\nIf opposed: {s['if_opposed']}\nIf delayed or rejected: {s['if_delayed_or_rejected']}")
    return '\n\n'.join(blocks)

@router.get('/api/cases/{cid}/filing-pack')
def filing_pack(cid:int):
    from .compliance import alerts
    with db.connect() as c:
        case=require(c,'SELECT * FROM cases WHERE id=?',(cid,))
        docs=[dict(r) for r in c.execute('SELECT * FROM documents WHERE case_id=? ORDER BY id',(cid,))]
        drafts=[dict(r) for r in c.execute('SELECT * FROM drafts WHERE case_id=? ORDER BY id',(cid,))]
        plans=[dict(r) for r in c.execute('SELECT * FROM plans WHERE case_id=? ORDER BY id',(cid,))]
        entries=[dict(r) for r in c.execute('SELECT * FROM entries WHERE case_id=? ORDER BY event_date,id',(cid,))]
        ex=exhibit_rows(c,cid);steps=filing_rows(c,cid);authorities=applications(c,cid)
        evidence=evidence_text(c,cid);legal=format_applications(authorities)
        from .procedure import records,summary
        intake=records(c,cid);intake_text=summary(c,cid)
        origins=[dict(r) for r in c.execute('SELECT * FROM document_origins WHERE case_id=?',(cid,))]
        from .organizer import register,register_csv
        organized=register(c,cid)
        originals=[];checks=[];failures=[];gaps=[]
        for r in intake:
            if not r['superseded'] and r['readiness']!='records_reviewed':gaps.append(f'Procedure intake {r["id"]}: {r["readiness"]}; confirm required documents and transcribed details')
        for d in docs:
            path=db.DATA/d['path']
            if not path.is_file():failures.append(f'Missing original document {d["id"]}');continue
            data=path.read_bytes();valid=hashlib.sha256(data).hexdigest()==d['sha256']
            checks.append({'type':'original_hash','document_id':d['id'],'passed':valid})
            if not valid:failures.append(f'Original hash mismatch: document {d["id"]}')
            originals.append((f'annexures/A-{d["id"]:04d}-{d["name"]}',data))
            if not any(x['document_id']==d['id'] for x in ex):gaps.append(f'A-{d["id"]:04d}: no proposition-to-page mapping yet')
            if d['status']!='text_extracted':gaps.append(f'A-{d["id"]:04d}: extraction/OCR requires review')
        legal_files={}
        for a in authorities:
            s=a['snapshot'];p=s['details'];f=require(c,'SELECT * FROM files WHERE id=?',(s['file_id'],))
            path=db.DATA/f['path']
            if not path.is_file():failures.append(f'Missing precedent original {s["file_id"]}');continue
            data=path.read_bytes();valid=hashlib.sha256(data).hexdigest()==s['source_hash']
            text=require(c,'SELECT text FROM pages WHERE file_id=? AND page=?',(s['file_id'],s['page']))['text']
            quote_valid=normalized(p['quote']) in normalized(text)
            try:
                with pymupdf.open(stream=data,filetype='pdf') as original:
                    original_quote_valid=normalized(p['quote']) in normalized(original[s['page']-1].get_text())
            except Exception:original_quote_valid=False
            checks.append({'type':'precedent_hash_and_quote','assessment_id':a['id'],'hash_passed':valid,'stored_quote_passed':quote_valid,'original_pdf_quote_passed':original_quote_valid})
            if not valid or not quote_valid or not original_quote_valid:failures.append(f'Precedent integrity/quotation mismatch: assessment {a["id"]}')
            legal_files[f'authorities/L-{s["file_id"]}.pdf']=data
            if a['source_changed']:gaps.append(f'Precedent assessment {a["id"]}: source changed; reassess')
        if failures:raise HTTPException(409,{'message':'Pack blocked by integrity checks','failures':failures})
        if not docs:gaps.append('No factual evidence documents uploaded')
        if not authorities:gaps.append('No case-specific precedent applications recorded')
        if not steps:gaps.append('No verified filing map supplied')
        for r in steps:
            if r['details']['verification_status']=='unverified':gaps.append(f'Filing step {r["id"]}: procedure, forum and timing unverified')
        current_ids=[a['id'] for a in authorities]
        for p in plans:
            o=json.loads(p['output'])
            if any(e['id'] not in json.loads(p['entry_ids']) for e in entries):gaps.append(f'Plan {p["id"]}: chronology or transcript changed; revise before reliance')
            if [a['id'] for a in o.get('precedent_assessments',[])]!=current_ids:gaps.append(f'Plan {p["id"]}: historical precedent snapshot differs; revise before reliance')
            if o.get('exhibit_ids',[])!=[e['id'] for e in ex]:gaps.append(f'Plan {p["id"]}: evidence mapping changed; revise before reliance')
        if not drafts:gaps.append('No notice, complaint or defence drafts prepared')
        index=['ANNEXURE INDEX — original bytes preserved']
        index.extend(f"A-{d['id']:04d} | {d['name']} | {d['pages']} {reference_unit(d['name'])} | {d['kind']} | SHA-256 {d['sha256']}" for d in docs)
        chronology='\n\n'.join(f"{e['event_date']} | {e['title']}\n{e['detail']}\nSource document {e['document_id']}, page {e['page']}" for e in entries)
        directions=filing_text(steps)
        review={'created_at':db.now(),'case_id':cid,'status':'PREPARATION_ONLY_NOT_CERTIFIED_FOR_FILING','checks':checks,'gaps':gaps,
            'limits':['Hashes verify preserved bytes, not truth or admissibility.','Quotation matches do not certify a holding or its subsequent treatment.','Filing instructions and review attestations are user-supplied.','Drafts and scenarios require counsel review; outcomes are not promised.']}
        sections=[('Read first',f"{case['title']}\nPREPARATION PACK — NOT FILED OR COUNSEL-APPROVED\n\nUnresolved items:\n"+'\n'.join(gaps)),('Filing plan: where, when and next steps',directions),('Chronology',chronology),('Annexure index','\n'.join(index)),('Factual propositions and evidence',evidence),('Precedents and applicability',legal)]
        sections.extend((d['title'],d['body']) for d in drafts)
        sections.insert(1,('Procedure stage and appearance records',intake_text))
        doc='<!doctype html><html lang="en"><meta charset="utf-8"><title>Case preparation pack</title><style>body{font:15px Georgia,serif;max-width:900px;margin:40px auto;color:#172b36}section{break-before:page}section:first-child{break-before:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;line-height:1.55}h1{font-size:25px}@media print{body{margin:15mm}a{color:inherit}}</style>'+''.join('<section><h1>'+html.escape(title)+'</h1><pre>'+html.escape(text)+'</pre></section>' for title,text in sections)+'</html>'
        files={'00-READ-ME.txt':sections[0][1],'01-filing-plan.txt':directions,'02-chronology.txt':chronology,'03-annexure-index.txt':'\n'.join(index),'04-evidence-matrix.txt':evidence,'05-precedent-application.txt':legal,'case-preparation-pack.html':doc,'verification.json':json.dumps(review,indent=2),'case-record.json':json.dumps({'case':case,'exhibits':ex,'filing_steps':steps,'precedents':authorities,'entries':entries},ensure_ascii=False,indent=2)}
        files.update({f'drafts/D-{d["id"]}.txt':d['body'] for d in drafts})
        files['06-procedure-intake.txt']=intake_text
        files['procedure-records.json']=json.dumps(intake,ensure_ascii=False,indent=2)
        files['ecourts-provenance.json']=json.dumps(origins,ensure_ascii=False,indent=2)
        files['document-register.csv']=register_csv(organized)
        files['document-register.json']=json.dumps(organized,ensure_ascii=False,indent=2)
        reviews=[dict(r) for r in c.execute('SELECT o.* FROM ocr_reviews o JOIN documents d ON d.id=o.document_id WHERE d.case_id=? ORDER BY o.id',(cid,))]
        files['transcript-review-history.json']=json.dumps(reviews,ensure_ascii=False,indent=2)
        for d in docs:
            text=c.execute('SELECT text FROM documents WHERE id=?',(d['id'],)).fetchone()[0]
            files[f'transcripts/A-{d["id"]:04d}.txt']='DERIVED TEXT - compare with annexed original; not independent proof.\n\n'+text
        files.update({f'plans/P-{p["id"]}-revision-{p["revision"]}.json':json.dumps(json.loads(p['output']),ensure_ascii=False,indent=2) for p in plans})
        encoded={n:(v.encode('utf-8') if isinstance(v,str) else v) for n,v in files.items()}
        encoded.update(dict(originals));encoded.update(legal_files)
        manifest={n:{'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)} for n,b in encoded.items()}
        encoded['manifest.json']=json.dumps(manifest,indent=2).encode()
        buff=io.BytesIO()
        with zipfile.ZipFile(buff,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in encoded.items():z.writestr(name,data)
        db.audit(c,'export','filing_pack',cid,{'file_count':len(encoded),'gaps':gaps,'verification':checks})
    return Response(buff.getvalue(),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="vigilai-case-{cid}-preparation-pack.zip"'})
