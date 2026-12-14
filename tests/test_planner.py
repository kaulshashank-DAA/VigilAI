from tests.test_workflows import client,matter,upload

def test_discrepancy_and_revision_workflow(client):
    cid=matter(client)
    text='The petitioner states that a payment of Rs 5000 was transferred to the respondent on the agreed date for the stated purpose.'
    d1=client.post(f'/api/cases/{cid}/documents',files={'file':('first.txt',text.encode())}).json()['id']
    d2=client.post(f'/api/cases/{cid}/documents',files={'file':('second.txt',text.replace('5000','7000').encode())}).json()['id']
    result=client.get(f'/api/cases/{cid}/candidates').json()
    assert len(result['candidates'])==1
    assert result['candidates'][0]['a']['document_id']==d1
    assert result['candidates'][0]['b']['document_id']==d2
    assert result['candidates'][0]['status']=='unverified_candidate'
    person=client.post(f'/api/cases/{cid}/people',json={'name':'Example petitioner','role':'Petitioner'}).json()['id']
    inputs={'title':'Payment discrepancy review','person_id':person,'concern':'Two similar statements give different amounts.','objective':'Clarification of the transaction','evidence':[{'document_id':d1,'page':1},{'document_id':d2,'page':1}]}
    first=client.post(f'/api/cases/{cid}/plans',json=inputs)
    assert first.status_code==200,first.text
    p=first.json()
    assert len(p['output']['steps'])==6
    assert len(p['output']['opposing_scenarios'])==4
    assert p['output']['status']=='proposal_for_advocate_review'
    assert client.get(f'/api/cases/{cid}/plans').json()[0]['needs_review'] is False
    d3,_=upload(client,cid)
    assert client.get(f'/api/cases/{cid}/plans').json()[0]['needs_review'] is True
    revised=client.post(f'/api/cases/{cid}/plans',json={**inputs,'previous_id':p['id'],'contrary_evidence':'The second statement could concern a different transaction.'}).json()
    assert revised['revision']==2
    assert revised['output']['changes_since_previous']['new_documents']==[d3]
    assert len(client.get(f'/api/cases/{cid}/plans').json())==2

def test_plan_invalid_evidence_and_cross_case_previous(client):
    a=matter(client);b=matter(client,'Other matter');did,_=upload(client,a)
    base={'title':'Test','concern':'Test concern'}
    assert client.post(f'/api/cases/{b}/plans',json={**base,'evidence':[{'document_id':did,'page':1}]}).status_code==422
    p=client.post(f'/api/cases/{a}/plans',json=base).json()
    assert client.post(f'/api/cases/{b}/plans',json={**base,'previous_id':p['id']}).status_code==404
