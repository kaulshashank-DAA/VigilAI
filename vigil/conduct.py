"""Source-backed professional histories and review packets, never guilt scores."""
import hashlib,io,json,zipfile
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field,ConfigDict
from . import db
from .precedents import require,normalized,applications,format_applications

router=APIRouter()
ROUTES={
 'advocate':('State Bar Council on whose roll the advocate is enrolled; verify its complaint rules','Advocates Act 1961, section 35. After the prescribed process, possible outcomes include dismissal, reprimand, suspension or removal from the roll; none is predetermined.','https://ksbc.org.in/advo_act14.php'),
 'subordinate_judge':('Concerned High Court: verify its current administrative/vigilance complaint procedure','Article 235 places control over district and subordinate courts in the High Court. A conduct representation is distinct from an appeal against an order.','https://sansad.in/getFile/loksabhaquestions/annex/171/AU3953.pdf?source=pqals'),
 'high_court_judge':('Chief Justice of the concerned High Court under the applicable in-house procedure','A conduct complaint is distinct from the constitutional removal process.','https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2081112&lang=2&reg=48'),
 'high_court_chief_justice':('Chief Justice of India under the applicable in-house procedure','A conduct complaint is distinct from the constitutional removal process.','https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2081112&lang=2&reg=48'),
 'supreme_court_judge':('Chief Justice of India under the applicable in-house procedure; special cases require separate legal review','Removal under Articles 124(4)-(5), and for High Court judges Article 217(1)(b), involves a constitutional parliamentary process and presidential order. An ordinary complaint cannot guarantee removal.','https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2081112&lang=2&reg=48')}
CONSTITUTION='https://www.indiacode.nic.in/bitstream/123456789/19150/1/constitution_of_india.pdf'
COVERAGE='This is a record of collected sources, not all cases handled by a professional. Name matches are research leads, not confirmed identity, misconduct or precedent applicability. No guilt ranking or automatic filing.'

class ConductInput(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')

class ConductProfileIn(ConductInput):
    person_id:int
    category:Literal['advocate','subordinate_judge','high_court_judge','high_court_chief_justice','supreme_court_judge']
    professional_identifier:str=Field(min_length=3,max_length=300,description='Enrolment number and State Bar Council, or official court/posting identifier; record unknown explicitly')
    identity_notes:str=Field(min_length=10,max_length=3000)
    coverage_notes:str=Field(min_length=10,max_length=3000,description='Courts, date range, databases checked and known omissions')

class ConductRecordIn(ConductInput):
    case_reference:str=Field(min_length=3,max_length=300)
    court:str=Field(min_length=3,max_length=300)
    document_id:int
    page:int=Field(ge=1)
    quote:str=Field(min_length=15,max_length=5000)
    identity_basis:str=Field(min_length=10,max_length=3000)
    identity_confirmed_by_reviewer:bool=False
    context:str=Field(min_length=10,max_length=5000)
    outcome_as_recorded:str=Field(default='Not established',max_length=3000)

class LegalOption(ConductInput):
    title:str=Field(min_length=5,max_length=300)
    legal_source_id:str=Field(min_length=1,max_length=200)
    legal_quote:str=Field(min_length=15,max_length=5000)
    applicability:str=Field(min_length=20,max_length=4000)
    prerequisites:str=Field(min_length=10,max_length=4000)
    obstacles:str=Field(min_length=10,max_length=4000)
    lawful_response:str=Field(min_length=20,max_length=4000)
    user_risks:str=Field(min_length=10,max_length=4000)
    stop_conditions:str=Field(min_length=10,max_length=4000)

class ConductReviewIn(ConductInput):
    record_id:int
    concern:str=Field(min_length=10,max_length=5000)
    source_id:str=Field(min_length=1,max_length=200)
    rule_locator:str=Field(min_length=2,max_length=300)
    rule_quote:str=Field(min_length=15,max_length=5000)
    applicability:str=Field(min_length=20,max_length=5000)
    contrary_evidence:str=Field(min_length=10,max_length=5000)
    alternative_explanation:str=Field(min_length=10,max_length=5000)
    status:Literal['unresolved','disputed','withdrawn','for_independent_review']='unresolved'
    legal_options:list[LegalOption]=Field(default_factory=list,max_length=5,description='Alternative or novel legal proposals; not established law or guaranteed remedies')

class ConductStatusIn(ConductInput):
    status:Literal['unresolved','disputed','withdrawn','for_independent_review']
    reason:str=Field(min_length=10,max_length=3000)

def profile(c,cid,pid):
    row=require(c,'SELECT p.*,n.name,n.role FROM conduct_profiles p JOIN people n ON n.id=p.person_id WHERE p.id=? AND p.case_id=?',(pid,cid))
    row['details']=json.loads(row['details']);return row

def rows(c,table,pid):
    return [{**dict(r),'details':json.loads(r['details'])} for r in c.execute(f'SELECT * FROM {table} WHERE profile_id=? ORDER BY id',(pid,))]

def verify_record(c,cid,data):
    row=require(c,'SELECT d.*,p.text AS page_text FROM documents d JOIN document_pages p ON p.document_id=d.id WHERE d.case_id=? AND d.id=? AND p.page=?',(cid,data['document_id'],data['page']))
    if normalized(data['quote']) not in normalized(row['page_text']):raise HTTPException(422,'Evidence quotation does not match the selected document page')
    return row

@router.post('/api/cases/{cid}/conduct/profiles')
def add_profile(cid:int,data:ConductProfileIn):
    with db.connect() as c:
        person=require(c,'SELECT * FROM people WHERE id=? AND case_id=?',(data.person_id,cid))
        expected=('Own counsel','Opposing counsel') if data.category=='advocate' else ('Judge',)
        if person['role'] not in expected:raise HTTPException(422,'Select an individual advocate or judge with the matching role; do not treat a firm as an enrolled advocate')
        cur=c.execute('INSERT INTO conduct_profiles(case_id,person_id,details,created_at) VALUES(?,?,?,?)',(cid,data.person_id,json.dumps(data.model_dump()),db.now()))
        db.audit(c,'conduct_profile','case',cid,{'profile_id':cur.lastrowid});return {'id':cur.lastrowid}

@router.get('/api/cases/{cid}/conduct')
def overview(cid:int):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        result=[]
        for row in c.execute('SELECT id FROM conduct_profiles WHERE case_id=? ORDER BY id',(cid,)).fetchall():
            p=profile(c,cid,row['id']);p['records']=rows(c,'conduct_records',p['id']);p['reviews']=rows(c,'conduct_reviews',p['id'])
            p['route']=ROUTES[p['details']['category']];result.append(p)
    return {'profiles':result,'coverage':COVERAGE,'route_sources_checked_on':'2026-12-02','current_local_filing_rules':'Not verified; check the specific authority before filing'}

@router.post('/api/cases/{cid}/conduct/{pid}/records')
def add_record(cid:int,pid:int,data:ConductRecordIn):
    with db.connect() as c:
        profile(c,cid,pid);details=data.model_dump();doc=verify_record(c,cid,details)
        details['document_sha256']=doc['sha256']
        cur=c.execute('INSERT INTO conduct_records(profile_id,details,created_at) VALUES(?,?,?)',(pid,json.dumps(details),db.now()))
        db.audit(c,'conduct_record','case',cid,{'profile_id':pid,'record_id':cur.lastrowid});return {'id':cur.lastrowid}

@router.post('/api/cases/{cid}/conduct/{pid}/reviews')
def add_review(cid:int,pid:int,data:ConductReviewIn):
    with db.connect() as c:
        profile(c,cid,pid);require(c,'SELECT id FROM conduct_records WHERE id=? AND profile_id=?',(data.record_id,pid))
        source=require(c,'SELECT body FROM sources WHERE id=?',(data.source_id,))
        if normalized(data.rule_quote) not in normalized(source['body']):raise HTTPException(422,'Rule quotation must match available full text in the local library; metadata alone is insufficient')
        details=data.model_dump();details['source_body_sha256']=hashlib.sha256(source['body'].encode()).hexdigest()
        for option in details['legal_options']:
            authority=require(c,'SELECT body FROM sources WHERE id=?',(option['legal_source_id'],))
            if normalized(option['legal_quote']) not in normalized(authority['body']):raise HTTPException(422,'Alternative route must cite an exact passage from available legal source text')
            option['source_body_sha256']=hashlib.sha256(authority['body'].encode()).hexdigest()
            option['assessment']='unvalidated_proposal; novelty and maintainability require independent legal review'
        cur=c.execute('INSERT INTO conduct_reviews(profile_id,record_id,details,created_at) VALUES(?,?,?,?)',(pid,data.record_id,json.dumps(details),db.now()))
        db.audit(c,'conduct_review','case',cid,{'profile_id':pid,'review_id':cur.lastrowid});return {'id':cur.lastrowid}

@router.get('/api/cases/{cid}/conduct/{pid}/leads')
def leads(cid:int,pid:int):
    with db.connect() as c:p=profile(c,cid,pid)
    return {'query':p['name'],'matches':db.search(p['name'],kind='JUDGMENT',limit=50),'limit':50,'coverage':COVERAGE,'next_step':'Open each original, verify identity and role, then record the case with exact supporting pages. A name hit is not a disciplinary finding.'}

@router.put('/api/cases/{cid}/conduct/{pid}/reviews/{rid}/status')
def change_status(cid:int,pid:int,rid:int,data:ConductStatusIn):
    with db.connect() as c:
        profile(c,cid,pid)
        r=require(c,'SELECT details FROM conduct_reviews WHERE id=? AND profile_id=?',(rid,pid));details=json.loads(r['details'])
        details.setdefault('status_history',[]).append({'previous':details['status'],'new':data.status,'reason':data.reason,'at':db.now()})
        details['status']=data.status
        c.execute('UPDATE conduct_reviews SET details=? WHERE id=?',(json.dumps(details),rid))
        db.audit(c,'conduct_review_status','case',cid,{'review_id':rid,**data.model_dump()})
    return {'id':rid,'status':data.status}

@router.get('/api/cases/{cid}/conduct/{pid}/pack')
def pack(cid:int,pid:int):
    with db.connect() as c:
        p=profile(c,cid,pid);records=rows(c,'conduct_records',pid);reviews=rows(c,'conduct_reviews',pid)
        if not records or not reviews:raise HTTPException(422,'Add a sourced case record and a balanced rule-based review before exporting')
        docs={};blocks=[];gaps=[]
        for r in records:
            d=r['details'];doc=verify_record(c,cid,d)
            if doc['sha256']!=d['document_sha256']:raise HTTPException(422,'Evidence changed; create a new reviewed record')
            path=(db.DATA/doc['path']).resolve()
            if not path.is_relative_to(db.DATA.resolve()) or not path.is_file():raise HTTPException(422,'Evidence original missing or outside data folder')
            content=path.read_bytes()
            if hashlib.sha256(content).hexdigest()!=doc['sha256']:raise HTTPException(422,'Evidence original hash mismatch')
            docs[doc['id']]=(doc,content)
            if not d['identity_confirmed_by_reviewer']:gaps.append(f'Record {r["id"]}: professional identity remains unconfirmed')
            blocks.append(f"Record {r['id']}: {d['case_reference']} | {d['court']}\nEvidence [D:{doc['id']}:p{d['page']}] / annexure A-{doc['id']:04d}\nQuoted record: {d['quote']}\nIdentity basis (user assessment): {d['identity_basis']}\nContext: {d['context']}\nOutcome as recorded by user: {d['outcome_as_recorded']}")
        rule_text=[]
        for r in reviews:
            d=r['details'];source=require(c,'SELECT id,title,url,body FROM sources WHERE id=?',(d['source_id'],))
            if hashlib.sha256(source['body'].encode()).hexdigest()!=d['source_body_sha256'] or normalized(d['rule_quote']) not in normalized(source['body']):raise HTTPException(422,'Rule source changed; reassess this review before export')
            if d['status']!='for_independent_review':gaps.append(f'Review {r["id"]}: {d["status"]}; not an established finding')
            rule_text.append(f"Review {r['id']} on record {r['record_id']} — {d['status']}\nConcern (user allegation): {d['concern']}\nRule [L:{source['id']}] {source['title']} | {d['rule_locator']}\nSource: {source['url']}\nExact rule extract: {d['rule_quote']}\nWhy the user considers it applicable: {d['applicability']}\nContrary evidence: {d['contrary_evidence']}\nAlternative explanation: {d['alternative_explanation']}\nSource text SHA256: {d['source_body_sha256']}")
            for option in d.get('legal_options',[]):
                authority=require(c,'SELECT body,url FROM sources WHERE id=?',(option['legal_source_id'],))
                if hashlib.sha256(authority['body'].encode()).hexdigest()!=option['source_body_sha256']:raise HTTPException(422,'Alternative-route authority changed; reassess the proposal')
                rule_text.append(f"ALTERNATIVE LEGAL OPTION — UNVALIDATED PROPOSAL, NOT SETTLED LAW\nParent review {r['id']}: {d['status']}\n{option['title']}\nAuthority [L:{option['legal_source_id']}]: {authority['url']}\nExact extract: {option['legal_quote']}\nClaimed factual/legal fit: {option['applicability']}\nPrerequisites: {option['prerequisites']}\nObstacles: {option['obstacles']}\nProposed lawful response: {option['lawful_response']}\nRisks to the user: {option['user_risks']}\nStop or reassess if: {option['stop_conditions']}\nNo option authorizes evading orders, service, disclosure, deadlines or confidentiality requirements.")
        precedents=applications(c,cid)
        if any(x['source_changed'] for x in precedents):raise HTTPException(422,'Precedent source changed; reassess it before export')
        judgment_files={}
        for assessment in precedents:
            snapshot=assessment['snapshot'];f=require(c,'SELECT * FROM files WHERE id=?',(snapshot['file_id'],))
            path=(db.DATA/f['path']).resolve()
            if not path.is_relative_to(db.DATA.resolve()) or not path.is_file():raise HTTPException(422,'Precedent original missing')
            content=path.read_bytes()
            if hashlib.sha256(content).hexdigest()!=snapshot['source_hash']:raise HTTPException(422,'Precedent original hash mismatch')
            judgment_files[f['id']]=content
        if not precedents:gaps.append('No case-specific precedent assessment supplied; no similar-case applicability is claimed')
        route,basis,url=ROUTES[p['details']['category']]
        plan=f'''PROFESSIONAL-CONDUCT REVIEW — UNSIGNED, NOT FILED
Subject: {p['name']} ({p['role']})
Identifier and identity notes: {p['details']['professional_identifier']} | {p['details']['identity_notes']}
Coverage: {p['details']['coverage_notes']}
{COVERAGE}

Proposed route for verification: {route}
Basis: {basis}
Official/council source: {url}
Constitution: {CONSTITUTION}
General route sources checked 2 December 2026. Specific recipient, address, forms, affidavit, fees, service and deadlines remain unverified.

1. Confirm identity, enrolment/posting and scope; obtain missing complete/certified records. Never combine namesakes.
2. Test each concern against its source, duty, context and strongest innocent explanation. Withdraw unsupported or disproven allegations.
3. Separate appeal/review of an order from a conduct complaint. A loss, delay, reversal or mere appearance in multiple cases does not establish misconduct.
4. Obtain independent legal review of jurisdiction, standing, limitation, current rules, confidentiality and the precise relief. Complete the matter's Filing steps with verified sources; no filing date is invented here.
5. Review the attached evidence matrix, annexures and any precedent originals. Sign and submit only a reviewed, factually supported complaint through the verified channel; this software sends nothing.
6. Preserve acknowledgement and actual service proof. Possible outcomes include a request for particulars, dismissal, inquiry or an authority's reasoned decision; none is predicted. Answer objections with the complete record, including adverse evidence.
7. On a response, record it and obtain advice on the applicable review/appeal route and its actual deadline. Avoid duplicate complaints or public accusations as pressure tactics.

OBSTACLE REVIEW — CONDITIONAL OPTIONS, NOT AUTOMATIC ENTITLEMENTS
- Missing or disputed records: assess a supported request for copies/disclosure through the competent procedure; preserve gaps rather than invent facts.
- Wrong forum, standing or limitation: verify the enabling provision and actual dates. Assess only legally available correction, transfer, review/appeal or condonation routes; do not assume a defect can be cured.
- Cost, delay or access barriers: verify eligibility for legal aid or fee relief, and the basis for any scheduling request. Record expected expense and time without guaranteeing relief.
- Adverse evidence, confidentiality or privilege: obtain advice on lawful handling and permitted disclosure; reassess the allegation rather than hide adverse material.
- Objections, costs or an adverse order: identify the strongest counterargument and costs exposure. Comply with operative orders unless varied or stayed through an available procedure. Stop or revise unsupported applications.
- Alternative/novel proposals: see the separately labelled legal options in the evidence matrix. Each requires independent confirmation of authority, factual fit, prerequisites and risks before use.

OPEN REVIEW ITEMS
{chr(10).join(gaps) or 'All entries are still user assessments requiring independent review.'}
'''
        complaint=f'''UNSIGNED REQUEST-FOR-EXAMINATION FRAMEWORK — NOT A FINDING OR REMOVAL ORDER
Proposed recipient: {route}
Subject: Review of sourced concerns concerning {p['name']}
Complainant details, standing, current recipient, verification and signature: TO BE COMPLETED AFTER LEGAL REVIEW.
The attached record identifies user-raised concerns, contrary material and unresolved questions. Only independently reviewed, supported concerns should enter a filed complaint. Withdrawn entries are retained in the review record for transparency and must not be presented as live allegations.
Requested relief: If jurisdiction and the applicable threshold are satisfied, examine the supported concerns under the prescribed process and issue an appropriate reasoned decision. No disciplinary result is assumed or demanded by this template.
Judges are not disbarred through an advocate-disciplinary complaint. Judicial conduct review and constitutional removal have different procedures. Do not add a judge as a party to unrelated proceedings merely because a concern is recorded here.
Annexures and exact references: see evidence-matrix.txt. Current local filing requirements and dates remain to be verified.
'''
        if all(r['details']['status']=='withdrawn' for r in reviews):
            complaint='NO LIVE CONCERNS: no complaint is proposed. Withdrawn concerns must not be presented as live allegations. This pack preserves the review history only.'
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('action-plan.txt',plan);archive.writestr('complaint-framework.txt',complaint)
            archive.writestr('evidence-matrix.txt','\n\n'.join(blocks+rule_text))
            archive.writestr('precedent-assessments.txt',format_applications(precedents))
            archive.writestr('review-records.json',json.dumps({'profile':p,'records':records,'reviews':reviews,'gaps':gaps},ensure_ascii=False,indent=2))
            for did,(doc,content) in docs.items():archive.writestr(f'annexures/A-{did:04d}-{doc["name"]}',content)
            for fid,content in judgment_files.items():archive.writestr(f'precedent-originals/J-{fid:04d}.pdf',content)
            archive.writestr('annexure-hashes.json',json.dumps({str(did):doc['sha256'] for did,(doc,_) in docs.items()},indent=2))
        db.audit(c,'conduct_pack_prepared','case',cid,{'profile_id':pid,'documents':list(docs),'not_filed':True})
    return Response(out.getvalue(),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="conduct-review-{pid}.zip"'})
