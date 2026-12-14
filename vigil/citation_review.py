"""Mechanical citation checks, explicitly separate from legal verification."""
import json,re
from fastapi import APIRouter
from pydantic import BaseModel,Field
from . import db
from .precedents import require

router=APIRouter()
TOKEN=re.compile(r'\[((?:D:\d+:p\d+)|(?:L:[^\]\s]+)|(?:P:\d+))\]')

def check(c,cid,body,prompt):
    supplied=set(TOKEN.findall(prompt));used=set(TOKEN.findall(body));checks=[]
    for ref in sorted(used):
        text=None
        if ref.startswith('D:'):
            _,did,page=ref.split(':')
            row=c.execute('SELECT p.text FROM document_pages p JOIN documents d ON d.id=p.document_id WHERE d.case_id=? AND d.id=? AND p.page=?',(cid,int(did),int(page[1:]))).fetchone()
            if row:text=row[0]
        elif ref.startswith('L:'):
            row=c.execute('SELECT body FROM sources WHERE id=?',(ref[2:],)).fetchone()
            if row:text=row[0]
        else:
            row=c.execute("SELECT snapshot FROM case_precedents WHERE id=? AND case_id=? AND status='included'",(int(ref[2:]),cid)).fetchone()
            if row:text=row[0]
        checks.append({'reference':ref,'exists_in_case_or_library':text is not None,'included_in_supplied_prompt':ref in supplied,'has_text':bool(text)})
    issues=[]
    if not used:issues.append('No structured source references were found. Factual and legal assertions remain unsupported by this check.')
    for r in checks:
        if not r['exists_in_case_or_library']:issues.append(r['reference']+': unknown source or outside this matter')
        elif not r['has_text']:issues.append(r['reference']+': no stored source text')
        if not r['included_in_supplied_prompt']:issues.append(r['reference']+': not identified in the supplied research prompt')
    return {'status':'mechanical_reference_review_only','references':checks,'issues':issues,'legal_verification':'not_performed','limitations':['An existing reference does not establish that it supports the nearby assertion.','Quotes, case identity, holding, applicability and subsequent treatment require original-source review.','Unmarked citations and uncited assertions are not validated.','The supplied prompt is user-provided; provider receipt is not independently certified.']}

class ImportedAnswer(BaseModel):
    title:str=Field(default='Imported AI research',min_length=1,max_length=250)
    body:str=Field(min_length=1,max_length=180000)
    prompt:str=Field(default='',max_length=180000)

def save(c,cid,title,body,prompt):
    result=check(c,cid,body,prompt)
    rendered=body+'\n\nMECHANICAL REFERENCE REVIEW - NOT LEGAL VERIFICATION\n'+json.dumps(result,ensure_ascii=False,indent=2)
    cur=c.execute("INSERT INTO drafts(case_id,title,body,status,created_at) VALUES(?,?,?,'ai_unverified',?)",(cid,title,rendered,db.now()))
    db.audit(c,'import_ai_research','draft',cur.lastrowid,{'case_id':cid,'reference_count':len(result['references']),'issue_count':len(result['issues'])})
    return {'id':cur.lastrowid,'review':result,'status':'ai_unverified'}

@router.post('/api/cases/{cid}/research-import')
def import_answer(cid:int,data:ImportedAnswer):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        return save(c,cid,data.title,data.body,data.prompt)
