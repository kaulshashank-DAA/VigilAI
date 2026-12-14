from datetime import date
from tests.test_workflows import client,matter,upload
from vigil.compliance import add_months,assess

def test_month_targets_and_qualifications():
    assert add_months(date(2023,8,31),6)==date(2024,2,29)
    row={'target_date':'2026-06-01','rule_type':'hma_21b','status':'active'}
    a=assess(row,date(2026,6,2));assert a['alert']=='target_passed_review'
    assert 'endeavour' in a['legal_note']
    assert assess({**row,'status':'stayed_or_extended'},date(2026,6,2))['alert']=='review_stay_or_extension'
    assert assess({**row,'status':'completed'},date(2026,6,2))['alert']=='completed'

def test_track_direction_and_complaint_draft(client):
    cid=matter(client);did,_=upload(client,cid)
    body={'title':'HMA trial target','rule_type':'hma_21b','trigger_date':'2026-01-31','document_id':did,'page':1,'applicability_confirmed':True}
    r=client.post(f'/api/cases/{cid}/compliance',json=body)
    assert r.status_code==200,r.text
    assert r.json()['target_date']=='2026-07-31'
    oid=r.json()['id']
    assert client.patch(f'/api/cases/{cid}/compliance/{oid}',json={'status':'stayed_or_extended','explanation':'Later order requires review.'}).status_code==200
    assert client.get(f'/api/cases/{cid}/compliance').json()[0]['alert']=='review_stay_or_extension'
    assert client.post(f'/api/cases/{cid}/compliance',json={**body,'applicability_confirmed':False}).status_code==422
    assert client.post(f'/api/cases/{cid}/compliance',json={**body,'rule_type':'specific_order'}).status_code==422
    interim=client.post(f'/api/cases/{cid}/compliance',json={**body,'rule_type':'rajnesh_interim','title':'Interim maintenance review'})
    assert interim.status_code==200
    tracked=next(r for r in client.get(f'/api/cases/{cid}/compliance').json() if r['id']==interim.json()['id'])
    assert tracked['review_window_start']=='2026-05-31'
    assert tracked['target_date']=='2026-07-31'
    assert 'not a universal deadline' in tracked['legal_note']
    judge=client.post(f'/api/cases/{cid}/people',json={'name':'Example judicial officer','role':'Judge'}).json()['id']
    plan=client.post(f'/api/cases/{cid}/plans',json={'title':'Review conduct concern','person_id':judge,'concern':'A recorded procedural concern requiring independent assessment.','objective':'Examination by the competent authority','evidence':[{'document_id':did,'page':1}]}).json()
    endpoint=f'/api/cases/{cid}/plans/{plan["id"]}/complaint'
    assert client.post(endpoint,json={'authority':'Authority to be verified'}).status_code==422
    draft=client.post(endpoint,json={'authority':'Authority to be verified','review_confirmed':True})
    assert draft.status_code==200
    assert 'Example judicial officer' in draft.json()['body']
    assert 'UNSIGNED' in draft.json()['body']
