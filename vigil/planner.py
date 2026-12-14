"""Evidence review and conditional litigation planning. No findings of guilt."""
import difflib
import json
import re
from . import db

def detect_candidates(case_id):
    """Find near-identical statements with changed numeric/negation tokens.

    Candidates are explicitly not determinations of deceit. Page references and
    both quotations allow the user to reject ordinary differences in context.
    """
    with db.connect() as c:
        rows=c.execute('SELECT d.id,d.name,p.page,p.text FROM documents d JOIN document_pages p ON p.document_id=d.id WHERE d.case_id=? ORDER BY d.id,p.page',(case_id,)).fetchall()
    groups={};candidates=[];seen=set();scanned=0;truncated=False
    for r in rows:
        for sentence in re.split(r'(?<=[.!?])\s+|\n\s*\n',r['text']):
            sentence=' '.join(sentence.split())
            if not 60<=len(sentence)<=1000:continue
            scanned+=1
            if scanned>12000:truncated=True;break
            numbers=tuple(re.findall(r'\b\d[\d,./-]*\b',sentence))
            negation=bool(re.search(r'\b(not|never|no)\b',sentence,re.I))
            normal=re.sub(r'\b\d[\d,./-]*\b',' NUMBER ',sentence.lower())
            normal=re.sub(r'\b(not|never|no)\b','',normal)
            words=re.findall(r'[a-z]{3,}',normal)
            key=' '.join(words[:8])
            if len(words)<10:continue
            current={'document_id':r['id'],'document':r['name'],'page':r['page'],'quote':sentence}
            for prior,old_numbers,old_neg,old_normal in groups.get(key,[])[:8]:
                if prior['document_id']==r['id']:continue
                if numbers==old_numbers and negation==old_neg:continue
                if difflib.SequenceMatcher(None,normal,old_normal).ratio()<.92:continue
                fingerprint=(prior['document_id'],prior['page'],r['id'],r['page'],key)
                if fingerprint in seen:continue
                seen.add(fingerprint)
                candidates.append({'kind':'Changed numeric detail' if numbers!=old_numbers else 'Possible change in assertion',
                    'status':'unverified_candidate','a':prior,'b':current,
                    'question':'Do both passages refer to the same event, person and period? Check whether this is a correction, quotation, different event, OCR error or genuine inconsistency.'})
                if len(candidates)>=50:truncated=True;break
            groups.setdefault(key,[]).append((current,numbers,negation,normal))
            if len(candidates)>=50:break
        if truncated:break
    return {'candidates':candidates,'sentences_checked':min(scanned,12000),'limited':truncated,
            'scope':'English text only. Near-identical passages with differing numbers or negation. This does not detect every contradiction or prove fraud; scanned pages without text cannot be assessed.'}

def make_plan(case,person,inputs,documents,entries,sources,previous=None):
    role=person['role'] if person else 'Other'
    if role in ('Own counsel','Opposing counsel','Law firm'):
        path='Ask counsel to distinguish a litigation disagreement from evidence of professional misconduct. Consider a documented request for explanation/correction, and assess the competent State Bar Council route for an advocate where facts and applicable rules support it. Preserve engagement terms, instructions and delivery records.'
        counter='The advocate may rely on professional judgment, incomplete instructions, privilege, a disputed retainer or the absence of misconduct.'
        answer='Compare contemporaneous written instructions, engagement terms, court records and actual acts. Obtain an independent opinion before a disciplinary complaint; do not equate losing a case with misconduct.'
    elif role=='Judge':
        path='Separate correction/appeal/review of an order from a conduct complaint. Ask counsel to verify the appropriate judicial remedy, any objectively supported recusal issue, and the competent administrative or in-house channel for the level of court. Record the challenged words or act precisely.'
        counter='The issue may be a judicial determination within discretion, a misunderstanding of the order, an incomplete record or an incorrect complaint forum.'
        answer='Use the certified order and full hearing context. Identify the exact procedural or conduct standard and jurisdiction. Do not infer bias or misconduct solely from an adverse ruling.'
    else:
        path='Ask counsel to assess an evidence-based rebuttal, production of originals, appropriate questioning, correction/recall where available, and costs or false-evidence remedies only where statutory conditions and the competent court permit them. Identify who made, signed or adopted each statement.'
        counter='The person may dispute authorship, authenticity, knowledge, materiality or intent, or explain the passage as an error, estimate or a different event.'
        answer='Prove attribution, context and materiality before alleging deliberate falsity. Compare original records and independent evidence; preserve reasonable alternative explanations.'
    refs=[f'D:{d["document_id"]}:p{d["page"]}' for d in inputs['evidence']]
    authority=[f'L:{s["id"]}' for s in sources]
    missing=[]
    if not refs:missing.append('No source page selected. Treat the concern as an unsupported lead.')
    if not sources:missing.append('No legal authority selected. Counsel must identify the current rule, forum, threshold and procedure before escalation.')
    if not inputs.get('contrary_evidence','').strip():missing.append('No contrary evidence or alternative explanation recorded. Test the other side before relying on this plan.')
    steps=[
      {'step':1,'action':'Preserve and authenticate the record','detail':'Keep complete originals, provenance and dates. Obtain legible/certified records where appropriate. Check transcription and OCR against each cited page.','evidence_needed':'Complete documents, signatures/attribution, original electronic records and applicable proof requirements.','possible_counter':'The excerpts are incomplete, unauthenticated, altered or taken out of context.','response':'Produce the complete source and independently supported chronology. Remove any allegation whose underlying record cannot be substantiated.','gate':'Evidence review'},
      {'step':2,'action':'Test the alleged wrongdoing','detail':inputs['concern']+'\nSeparate recorded fact, inference, legal breach and disputed intention.','evidence_needed':'Exact passages, dates, the applicable duty, material effect, and contrary evidence.','possible_counter':'The two statements concern different events or dates, or a later statement corrects an earlier error.','response':'Compare like with like. Ask a neutral reviewer to test the strongest innocent explanation. Reclassify or withdraw the concern if the difference is immaterial or explained.','gate':'Do not label fraud or misconduct at this stage'},
      {'step':3,'action':'Choose the legally competent route','detail':path,'evidence_needed':'Current law, applicable conduct rule, jurisdiction, standing, limitation and any court-controlled complaint requirements.','possible_counter':counter,'response':answer,'gate':'Advocate must approve legal basis and forum'},
      {'step':4,'action':'Prepare a proportionate, documented response','detail':'Prepare a factual chronology, allegation/evidence matrix, pinpoint citations and narrowly stated relief: '+inputs.get('objective','Seek an appropriate lawful remedy')+'. Separate the main defence from any accountability application.','evidence_needed':'A reviewed draft and indexed annexures, including adverse material relevant to the issue.','possible_counter':'The application is retaliatory, premature, repetitive or an abuse of process; costs may be sought.','response':'Explain relevance and procedural basis, avoid unsupported intent allegations, and narrow or defer relief that does not meet its legal threshold.','gate':'Unsigned draft only; counsel approval before issue or filing'},
      {'step':5,'action':'Prepare for the strongest opposing response','detail':'Rehearse the scenarios below. Do not predict undisclosed facts as if they exist. Make each proposed answer conditional on evidence actually available.','evidence_needed':'Originals, independent corroboration, the full procedural history and a list of missing records.','possible_counter':'New documents, a different chronology, maintainability objections or authority distinguishable from your cited cases.','response':'Request time or directions through counsel where needed; test new evidence and read the cited authorities in full. Revise the plan instead of concealing adverse facts.','gate':'Hypothesis review'},
      {'step':6,'action':'Track the court response and revise','detail':'Record filing/service only after it actually occurs. Track orders and manually confirmed deadlines. Upload each new submission or order and generate a new plan version.','evidence_needed':'Filed copy, acknowledgement/service proof, complete order and next hearing details.','possible_counter':'Non-service, non-compliance, limitation, waiver or a subsequent order changes the available route.','response':'Reconcile the actual record with counsel and update the sequence. A previous plan is not authority to ignore an order.','gate':'Confirm the next step with counsel'}
    ]
    scenarios=[
      {'scenario':'They dispute your evidence','trigger':'A denial of authorship, authenticity, completeness or admissibility.','prepare_now':'Preserve originals and the full document trail; identify independent corroboration.','change_if_confirmed':'Pause claims dependent on the disputed material until authenticity and proof requirements are assessed.'},
      {'scenario':'They supply an innocent explanation or corrective record','trigger':'A clarified date, corrected amount, different transaction or full passage.','prepare_now':'List plausible alternative explanations and evidence that would support or refute each.','change_if_confirmed':'Narrow or remove the contradiction; do not maintain a disproven allegation.'},
      {'scenario':'They challenge the legal route','trigger':'An objection to forum, standing, limitation, statutory preconditions or premature escalation.','prepare_now':'Have counsel identify the actual enabling provision and procedural requirements.','change_if_confirmed':'Reassess the forum, timing and relief; pursue the competent remedy rather than repeat an invalid filing.'},
      {'scenario':'They introduce adverse evidence or authority','trigger':'A new filing, order, witness statement or relevant judgment.','prepare_now':'Record known weaknesses and distinguish supportive authorities on facts and dates.','change_if_confirmed':'Upload the material, assess its reliability and weight, and generate a new version of the defence plan.'}
    ]
    return {'title':inputs['title'],'status':'proposal_for_advocate_review','target':person['name'] if person else 'Not specified','role':role,
       'concern':inputs['concern'],'objective':inputs.get('objective',''),'evidence_refs':refs,'authority_refs':authority,
       'contrary_evidence':inputs.get('contrary_evidence',''),'gaps':missing,'steps':steps,'opposing_scenarios':scenarios,
       'limitations':'This is a conditional preparation framework, not a finding of wrongdoing, prediction of actual filings, or approved legal advice. Authorities are user-selected and their applicability is not automatically established.',
       'changes_since_previous':{'new_documents':[d['id'] for d in documents if d['id'] not in (previous or {}).get('document_ids',[])],
                                  'new_records':[e['id'] for e in entries if e['id'] not in (previous or {}).get('entry_ids',[])]} if previous else None}
