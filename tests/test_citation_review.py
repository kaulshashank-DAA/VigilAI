from tests.test_workflows import client,matter,upload

def test_imported_answer_flags_invented_and_foreign_references(client):
    a=matter(client);b=matter(client);did,_=upload(client,a);foreign,_=upload(client,b)
    ref=f'D:{did}:p1';bad=f'D:{foreign}:p1'
    result=client.post(f'/api/cases/{a}/research-import',json={'body':f'Claim [{ref}]. Other [{bad}]. Invented [L:fake].','prompt':f'[{ref}] Provided excerpt.'})
    assert result.status_code==200
    review=result.json()['review'];assert len(review['issues'])==4
    valid=next(r for r in review['references'] if r['reference']==ref)
    assert valid['exists_in_case_or_library'] and valid['included_in_supplied_prompt']
    assert review['legal_verification']=='not_performed'
    draft=client.get(f'/api/cases/{a}').json()['drafts'][0]
    assert draft['status']=='ai_unverified' and 'MECHANICAL REFERENCE REVIEW' in draft['body']
