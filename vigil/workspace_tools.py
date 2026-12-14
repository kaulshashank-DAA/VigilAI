"""Case-scoped application operations offered to AI models, never arbitrary SQL or shell."""
import json
from pydantic import BaseModel,Field,ConfigDict
from fastapi import HTTPException
from . import db
from .precedents import require

class Input(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Empty(Input):pass
class Search(Input):
    query:str=Field(min_length=2,max_length=200)
class Page(Input):
    document_id:int=Field(ge=1)
    page:int=Field(ge=1)
    offset:int=Field(default=0,ge=0,le=2000000)
class Source(Input):
    source_id:str=Field(min_length=1,max_length=200)
    offset:int=Field(default=0,ge=0,le=2000000)
class Draft(Input):
    title:str=Field(min_length=1,max_length=250)
    body:str=Field(min_length=1,max_length=60000)

class CaseLookup(Input):
    cnr:str=Field(pattern=r'^[A-Z0-9]{16}$')
    offset:int=Field(default=0,ge=0,le=2000000)

class ConductId(Input):
    profile_id:int=Field(ge=1)

SPECS={
 'read_professional_history':(Empty,'Read this matter\'s sourced professional-conduct profiles, recorded cases and balanced reviews. Coverage is incomplete; allegations and user classifications are not findings. Never infer misconduct from a loss, reversal, delay or name match.'),
 'search_professional_case_leads':(ConductId,'Search local judgment metadata/text for a recorded professional name. Results are unverified identity leads, not all cases handled or grounds for discipline. Verify original documents, identity, contrary evidence and rule applicability.'),
 'lookup_case_record':(CaseLookup,'Retrieve a case by a user-supplied or recorded CNR. Tries the third-party index, then automatically opens the official eCourts browser if blocked. The user completes CAPTCHA; VigilAI automatically imports the returned history and accessible direct PDF links into this matter. Reports source and case-match uncertainty. Check court_retrieval_status later; never claim a pending retrieval completed.'),
 'retrieve_official_case':(CaseLookup,'Open official eCourts with the requested CNR filled in. User completes CAPTCHA and clicks Search; matching history and accessible direct PDFs are saved automatically in this matter. Use only a CNR supplied by the user or recorded in this matter.'),
 'court_retrieval_status':(Empty,'Check this matter\'s latest official retrieval and imported document IDs. If waiting for CAPTCHA, tell the user to complete it in the official browser. On completion read the imported documents to cite their exact pages.'),
 'matter_context':(Empty,'Read this selected matter, its document index and recent recorded events. User-entered assertions are not proven facts.'),
 'search_documents':(Search,'Find literal text in documents belonging to this matter. Empty results do not prove absence of facts.'),
 'read_document':(Page,'Read one stored document page or logical text block, up to 12,000 characters. Use offset to read further. Returns an exact citation reference.'),
 'search_library':(Search,'Search the local public legal library. Metadata-only records and unverified current treatment are disclosed.'),
 'read_legal_source':(Source,'Read up to 12,000 characters from a local legal source. Use offset for further text. This is not current-law certification.'),
 'read_case_precedents':(Empty,'Read the case-specific precedent assessments, factual matches, distinctions and treatment qualifications.'),
 'read_plans':(Empty,'Read the five most recent action plans and whether they need revision.'),
 'save_review_draft':(Draft,'Save an unsigned, unverified preparation draft in this matter. Only available when the user enabled draft creation. Never files or sends it.')}

def definitions(allow_drafts):
    return [{'name':name,'description':description,'parameters':model.model_json_schema()} for name,(model,description) in SPECS.items() if allow_drafts or name!='save_review_draft']

class Workspace:
    def __init__(self,cid,allow_drafts=False):
        self.cid=cid;self.allow_drafts=allow_drafts;self.references=[];self.saved=[]
    def call(self,name,arguments):
        if name not in SPECS:raise ValueError('Unknown workspace tool')
        args=SPECS[name][0].model_validate(arguments)
        if name=='save_review_draft' and not self.allow_drafts:raise ValueError('Draft creation is not enabled for this run')
        with db.connect() as c:
            case=dict(require(c,'SELECT * FROM cases WHERE id=?',(self.cid,)))
            if name=='read_professional_history':
                from .conduct import overview
                result=overview(self.cid)
            elif name=='search_professional_case_leads':
                from .conduct import leads
                result=leads(self.cid,args.profile_id)
            elif name=='matter_context':
                result={'case':case,'documents':[dict(r) for r in c.execute('SELECT id,name,kind,pages,status FROM documents WHERE case_id=? ORDER BY id LIMIT 200',(self.cid,))],'events':[dict(r) for r in c.execute('SELECT * FROM entries WHERE case_id=? ORDER BY id DESC LIMIT 30',(self.cid,))],'limits':'First 200 documents and 30 most recent events. All records are user-supplied.'}
                link=c.execute('SELECT cnr FROM ecourt_links WHERE case_id=?',(self.cid,)).fetchone()
                result['ecourts_cnr']=link['cnr'] if link else ''
                from .court_browser import latest
                result['court_retrieval']=latest(self.cid)
            elif name=='court_retrieval_status':
                from .court_browser import latest
                result=latest(self.cid)
            elif name=='retrieve_official_case':
                from .court_browser import start
                result=start(self.cid,args.cnr)
            elif name=='lookup_case_record':
                from .case_lookup import lookup
                result=lookup(args.cnr,args.offset)
                if result.get('status')=='retrieved':
                    self.references.append(result['url']+'\nRetrieved: '+result['retrieved_at']+'\n'+result['warning']+'\n'+result['text'])
                elif args.offset==0:
                    from .court_browser import start
                    try:result['official_retrieval']=start(self.cid,args.cnr)
                    except ValueError as error:result['official_retrieval']={'status':'unavailable','message':str(error)}
            elif name=='search_documents':
                result={'matches':[dict(r) for r in c.execute('SELECT d.id AS document_id,d.name,p.page,substr(p.text,max(1,instr(lower(p.text),lower(?))-150),700) AS excerpt FROM documents d JOIN document_pages p ON p.document_id=d.id WHERE d.case_id=? AND instr(lower(p.text),lower(?))>0 ORDER BY d.id,p.page LIMIT 20',(args.query,self.cid,args.query))],'limit':20,'note':'Literal text search; OCR and extraction gaps may hide matches.'}
            elif name=='read_document':
                row=dict(require(c,'SELECT d.name,d.sha256,d.status,p.text FROM documents d JOIN document_pages p ON p.document_id=d.id WHERE d.case_id=? AND d.id=? AND p.page=?',(self.cid,args.document_id,args.page)))
                text=row.pop('text');ref=f'D:{args.document_id}:p{args.page}'
                from .document_text import reference_unit
                result={**row,'reference':ref,'unit':reference_unit(row['name']),'text':text[args.offset:args.offset+12000],'offset':args.offset,'total_characters':len(text),'next_offset':args.offset+12000 if len(text)>args.offset+12000 else None}
                self.references.append(f'[{ref}]\n'+result['text'])
            elif name=='search_library':result={'matches':db.search(args.query,limit=10),'note':'No automatic holding, similarity or subsequent-treatment verification.'}
            elif name=='read_legal_source':
                row=dict(require(c,'SELECT id,title,body,status,url FROM sources WHERE id=?',(args.source_id,)))
                text=row.pop('body');ref='L:'+args.source_id
                from .source_notes import note
                result={**row,'reference':ref,'text':text[args.offset:args.offset+12000],'offset':args.offset,'total_characters':len(text),'next_offset':args.offset+12000 if len(text)>args.offset+12000 else None,'source_warning':note(args.source_id),'treatment':'unchecked'}
                self.references.append(f'[{ref}]\n'+result['text'])
            elif name=='read_case_precedents':
                from .precedents import applications,format_applications
                text=format_applications(applications(c,self.cid));result={'assessments':text[:40000],'truncated':len(text)>40000};self.references.append(text[:40000])
            elif name=='read_plans':
                from .app import plans
                result={'plans':plans(self.cid)[:5]}
            else:
                from .citation_review import save
                result=save(c,self.cid,args.title,args.body,'\n\n'.join(self.references));self.saved.append(result['id'])
            db.audit(c,'ai_workspace_tool','case',self.cid,{'tool':name,'saved_draft_id':result.get('id') if name=='save_review_draft' else None})
        # Bound model-facing output; preserve valid JSON rather than slicing JSON bytes.
        encoded=json.dumps(result,ensure_ascii=False)
        if len(encoded)>60000:return {'truncated':True,'excerpt':encoded[:60000],'note':'Result exceeds tool-output limit; ask a narrower question or read individual pages.'}
        return result
