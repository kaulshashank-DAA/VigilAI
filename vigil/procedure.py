"""Document-led intake. A workflow checklist is not a universal legal sequence."""
import json
from datetime import date,time,datetime
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from . import db
from .precedents import require
from .compliance import IST

router=APIRouter()
SOURCE='https://delhipolice.gov.in/StandingOrderFiles/84625_SPUWAC-04-2024.pdf'
STAGES={
 'women_cell':{'title':'Women’s cell / counselling complaint','explanation':'Record the complaint and the communication asking you to appear. Identify the issuing authority and purpose from the documents; do not infer an FIR, summons or finding of wrongdoing from this stage alone.','slots':[('complaint','Complaint copy'),('appearance_notice','Notice to appear / request letter')]},
 'police':{'title':'Police / FIR / investigation records','explanation':'Use the actual FIR, notice and recorded action to identify the proceeding. A previous counselling record does not establish that an FIR has been registered.','slots':[('fir','FIR copy, if registered'),('police_notice','Police notice / communication, if issued')]},
 'court':{'title':'Court petition / application / case','explanation':'Record the court, case number, filed petition and actual notice or order. Maintenance, domestic-violence, divorce and criminal proceedings may require separate records; do not combine their dates or directions.','slots':[('petition','Petition / application / complaint copy'),('court_notice','Court notice / summons / order')]},
}

class Slot(BaseModel):
    role:str
    status:Literal['uploaded','not_received','requested','unavailable']
    document_id:int|None=None
    page:int|None=Field(default=None,ge=1)
    note:str=Field(default='',max_length=3000)

class IntakeIn(BaseModel):
    stage:Literal['women_cell','police','court']
    state:str=Field(min_length=2,max_length=100)
    district:str=Field(min_length=2,max_length=150)
    authority:str=Field(min_length=2,max_length=500)
    reference_number:str=Field(default='',max_length=200)
    provision_as_printed:str=Field(default='',max_length=1000)
    issued_on:date|None=None
    received_on:date|None=None
    appearance_date:date|None=None
    appearance_time:time|None=None
    venue:str=Field(default='',max_length=1000)
    addressee:str=Field(default='',max_length=500)
    officer_as_printed:str=Field(default='',max_length=500)
    instructions_as_printed:str=Field(default='',max_length=5000)
    profile:Literal['recordkeeping_only','delhi_spuwac']='recordkeeping_only'
    profile_applicability_confirmed:bool=False
    slots:list[Slot]=Field(max_length=2,min_length=2)
    records_reviewed:bool=False
    previous_id:int|None=None

def describe(item):
    d=item['details'];missing=[s['role'] for s in d['slots'] if s['status']!='uploaded']
    item['missing']=missing
    item['readiness']='documents_missing' if missing else ('records_reviewed' if d['records_reviewed'] else 'review_originals')
    item['next_steps']=[
      'Upload the complete complaint and appearance communication, including annexures and delivery proof where available. Mark a missing copy honestly and record any request for it.',
      'Read who issued the communication, who it addresses, its stated purpose/provision, venue and date. Check any revised notice or later instruction before acting.',
      'Prepare an allegation-by-allegation chronology and link supporting and contrary records to exact pages. Ask counsel to review the response and attendance requirements.',
      'After the interaction, preserve your submission, acknowledgement, attendance record and any written outcome. Upload new notices, referrals, FIRs or orders as separate records.'
    ]
    item['warnings']=['This is a preparation checklist. Missing uploads do not suspend or change any actual notice, obligation or deadline.','No automatic inference that counselling is mandatory, that every matrimonial case follows this route, or that a police request is a court summons.']
    if d['profile']=='delhi_spuwac':
        item['profile_note']='Delhi SPUWAC Standing Order 04/2024 describes complaint scrutiny, counselling allocation and contact with parties by request letter or other means. This profile is limited to the named unit and source; local applicability and later changes require checking.'
        item['profile_source']=SOURCE
    else:item['profile_note']='Local procedural rules have not been verified for this authority. Recordkeeping guidance only.'
    if d.get('appearance_date'):
        item['appointment_days']=(date.fromisoformat(d['appearance_date'])-datetime.now(IST).date()).days
        if item['appointment_days']<0:item['warnings'].append('The recorded appearance date is in the past. Check what actually occurred and whether a later communication supersedes it.')
    return item

def records(c,cid):
    rows=c.execute('SELECT * FROM procedure_intakes WHERE case_id=? ORDER BY id DESC',(cid,)).fetchall()
    superseded={r['previous_id'] for r in rows if r['previous_id'] is not None}
    return [describe({**dict(r),'details':json.loads(r['details']),'superseded':r['id'] in superseded}) for r in rows]

@router.get('/api/cases/{cid}/procedure')
def get_procedure(cid:int):
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        return {'stages':STAGES,'records':records(c,cid),'scope':'Start at your actual stage. These are document tracks, not a compulsory sequence; separate proceedings can run alongside each other.'}

@router.post('/api/cases/{cid}/procedure')
def save_intake(cid:int,data:IntakeIn):
    roles={r[0] for r in STAGES[data.stage]['slots']}
    if {s.role for s in data.slots}!=roles:raise HTTPException(422,'Supply the document slots for the selected stage')
    if data.profile=='delhi_spuwac' and (data.stage!='women_cell' or data.state.strip().casefold() not in ('delhi','nct of delhi','new delhi') or not data.profile_applicability_confirmed):
        raise HTTPException(422,'The Delhi SPUWAC profile requires Delhi, the women-cell stage and explicit confirmation of the named unit/source applicability')
    if data.records_reviewed and any(s.status!='uploaded' for s in data.slots):raise HTTPException(422,'Both requested document copies must be uploaded before marking the records reviewed. Save missing copies as pending instead.')
    with db.connect() as c:
        require(c,'SELECT id FROM cases WHERE id=?',(cid,))
        if data.previous_id:require(c,'SELECT id FROM procedure_intakes WHERE id=? AND case_id=?',(data.previous_id,cid))
        for s in data.slots:
            if s.status=='uploaded':
                if s.document_id is None or s.page is None:raise HTTPException(422,'Select the original document and source page for each uploaded copy')
                require(c,'SELECT p.page FROM document_pages p JOIN documents d ON d.id=p.document_id WHERE d.case_id=? AND p.document_id=? AND p.page=?',(cid,s.document_id,s.page))
            elif s.document_id is not None or s.page is not None:raise HTTPException(422,'A missing copy cannot also carry an uploaded document reference')
        if data.records_reviewed and data.appearance_date and (not data.addressee.strip() or not data.venue.strip()):raise HTTPException(422,'Confirm the addressee and venue from the communication; otherwise save as pending review')
        details=data.model_dump(mode='json')
        cur=c.execute('INSERT INTO procedure_intakes(case_id,previous_id,details,created_at) VALUES(?,?,?,?)',(cid,data.previous_id,json.dumps(details),db.now()))
        db.audit(c,'record','procedure_intake',cur.lastrowid,details)
        return describe({'id':cur.lastrowid,'details':details,'superseded':False})

def summary(c,cid):
    items=[r for r in records(c,cid) if not r['superseded']]
    if not items:return 'No procedure-stage intake recorded. Do not assume a women-cell, FIR or court stage.'
    parts=['PROCEDURE INTAKE — user-transcribed from records; not independently verified legal classification']
    for r in items:
        d=r['details']
        parts.append(f"{STAGES[d['stage']]['title']} | {d['authority']} | {d['state']} / {d['district']}\nReference: {d['reference_number'] or 'Unknown'}\nAddressee: {d['addressee'] or 'Unknown'}\nProvision as printed: {d['provision_as_printed'] or 'Not recorded'}\nIssued: {d['issued_on']} | Received: {d['received_on']}\nAppearance date/time: {d['appearance_date']} {d['appearance_time']} | Venue: {d['venue'] or 'Not recorded'}\nInstructions as transcribed: {d['instructions_as_printed'] or 'Not recorded'}\nReadiness: {r['readiness']}\n"+'\n'.join(f"{s['role']}: {s['status']} | document {s['document_id']}, page {s['page']} | {s['note']}" for s in d['slots'])+'\n'+r['profile_note']+'\n'+'\n'.join(r['warnings']))
    return '\n\n'.join(parts)
