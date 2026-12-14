"""Reviewable target dates, never automatic findings of misconduct."""
import calendar
from datetime import date,datetime,timedelta,timezone
from . import db

IST=timezone(timedelta(hours=5,minutes=30))
HMA_SOURCE='https://www.indiacode.nic.in/bitstream/123456789/12232/1/the_hindu_marriage_act%2C_1955.pdf'

def add_months(start,months):
    total=start.year*12+start.month-1+months
    year,month=divmod(total,12);month+=1
    return date(year,month,min(start.day,calendar.monthrange(year,month)[1]))

def assess(row,today=None):
    today=today or datetime.now(IST).date()
    item=dict(row);target=date.fromisoformat(item['target_date'])
    days=(target-today).days
    if item['status']=='completed':alert='completed'
    elif item['status']=='stayed_or_extended':alert='review_stay_or_extension'
    elif days<0:alert='order_date_passed_review' if item['rule_type']=='specific_order' else 'target_passed_review'
    elif days<=14:alert='approaching'
    else:alert='tracking'
    item.update(alert=alert,days_to_target=days)
    item['next_steps']=[
        'Verify applicability, actual service/trigger date, the complete order and any later stay, extension or modification.',
        'Prepare the order-sheet chronology and identify recorded adjournment reasons and which party sought each adjournment.',
        'Ask your advocate to assess a supported request before the court for early hearing, compliance or clarification, as appropriate.',
        'If unresolved, ask counsel to verify the competent supervisory/judicial route and any applicable High Court registry or grievance procedure. Check the forum-specific official requirements before addressing a representation.',
        'Consider a separate conduct complaint only if specific evidence supports misconduct and the applicable complaint procedure is satisfied. Delay alone does not establish misconduct or contempt.'
    ]
    item['legal_note']='Section 21B(2) is an endeavour target from service of notice, not an unconditional disposal deadline or proof of misconduct.' if item['rule_type']=='hma_21b' else 'The date and scope are user-confirmed from a specific order. Whether non-compliance has occurred, and its remedy, requires legal review.'
    if item['rule_type']=='rajnesh_interim':
        item['legal_note']='Rajnesh v Neha (4 November 2020), paragraph 72.10: endeavour to decide interim maintenance by a reasoned order within four to six months after disclosure affidavits are filed. This six-month review target is not a universal deadline for final disposal of every Section 125 application. Confirm that the required affidavits have been filed and verify the applicable procedural regime.'
        item['authority_url']='https://api.sci.gov.in/supremecourt/2018/37875/37875_2018_39_1501_24602_Judgement_04-Nov-2020.pdf'
        if item.get('trigger_date'):
            item['review_window_start']=add_months(date.fromisoformat(item['trigger_date']),4).isoformat()
        item['legal_note']+=' Read alongside the separate statutory 60-day target from service of notice; do not treat the affidavit-based window as extending that target. Original judgment Part B-II(j), PDF pages 36-37 (reported paragraph 72.10).'
    if item['rule_type'] in ('crpc_125_interim','bnss_144_interim'):
        law='CrPC section 125(1)' if item['rule_type']=='crpc_125_interim' else 'BNSS section 144(1)'
        item['legal_note']=law+' third proviso: interim-maintenance/expenses applications should, as far as possible, be disposed of within sixty days from service of notice of the application. This is a qualified statutory target, not an automatic finding of misconduct or a deadline for the whole case. Confirm the applicable CrPC/BNSS regime and savings provisions. Calculation is service date plus 60 calendar days, subject to counsel checking applicable computation rules.'
        item['authority_url']='https://indiacode.gov.in/server/api/core/bitstreams/73f93470-5f6a-4f0f-bc23-1309e32b9554/content' if item['rule_type']=='bnss_144_interim' else 'https://api.sci.gov.in/supremecourt/2018/37875/37875_2018_39_1501_24602_Judgement_04-Nov-2020.pdf#page=18'
    return item

def alerts(cid=None):
    with db.connect() as c:
        rows=c.execute('SELECT o.*,c.title AS case_title FROM obligations o JOIN cases c ON c.id=o.case_id'+(' WHERE case_id=?' if cid is not None else '')+' ORDER BY target_date',() if cid is None else (cid,)).fetchall()
    return [assess(r) for r in rows]
