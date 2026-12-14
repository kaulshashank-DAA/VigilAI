import json,threading,time
import pytest
from tests.test_workflows import client,matter,upload
from vigil import db
from vigil.workspace_tools import Workspace
from vigil.workspace_ai import run_provider

def test_case_tools_restrict_scope_and_optional_draft_creation(client):
    a=matter(client);b=matter(client);did,_=upload(client,a);other,_=upload(client,b)
    workspace=Workspace(a)
    with pytest.raises(Exception):workspace.call('read_document',{'document_id':other,'page':1})
    with pytest.raises(ValueError):workspace.call('save_review_draft',{'title':'Blocked','body':'not authorized'})
    with pytest.raises(ValueError):workspace.call('execute_sql',{'query':'anything'})
    with pytest.raises(ValueError):workspace.call('matter_context',{'case_id':b})
    workspace.allow_drafts=True
    result=workspace.call('read_document',{'document_id':did,'page':1})
    draft=workspace.call('save_review_draft',{'title':'Review draft','body':f'Supplied statement [D:{did}:p1]'})
    assert result['reference']==f'D:{did}:p1' and draft['review']['issues']==[]
    assert client.get(f'/api/cases/{b}').json()['drafts']==[]

@pytest.mark.parametrize('provider,key',[('openai','OPENAI_API_KEY'),('anthropic','ANTHROPIC_API_KEY'),('gemini','GEMINI_API_KEY')])
def test_all_provider_loops_read_then_save_in_same_matter(client,monkeypatch,provider,key):
    cid=matter(client);did,_=upload(client,cid);monkeypatch.setenv(key,'synthetic-credential')
    requests=[]
    def fake(url,headers,payload):
        requests.append(payload);n=len(requests)
        name='read_document' if n==1 else 'save_review_draft'
        args={'document_id':did,'page':1} if n==1 else {'title':'Tool-created draft','body':f'Review this evidence [D:{did}:p1]'}
        if provider=='openai':
            if n<3:return {'output':[{'type':'function_call','call_id':str(n),'name':name,'arguments':json.dumps(args)}]}
            assert any(x.get('type')=='function_call_output' for x in payload['input'])
            return {'output':[{'type':'message','content':[{'type':'output_text','text':'Draft saved for review.'}]}]}
        if provider=='anthropic':
            if n<3:return {'content':[{'type':'tool_use','id':str(n),'name':name,'input':args}]}
            assert payload['messages'][-1]['content'][0]['type']=='tool_result'
            return {'content':[{'type':'text','text':'Draft saved for review.'}]}
        if n<3:return {'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'id':str(n),'name':name,'args':args},'thoughtSignature':'preserve-me'}]}}]}
        assert any(p.get('thoughtSignature')=='preserve-me' for c in payload['contents'] for p in c['parts'])
        return {'candidates':[{'content':{'role':'model','parts':[{'text':'Draft saved for review.'}]}}]}
    monkeypatch.setattr('vigil.workspace_ai.request_json',fake)
    events=[];result=run_provider(provider,'test-model','Read and draft',Workspace(cid,True),lambda *args:events.append(args),threading.Event())
    assert result=='Draft saved for review.' and len(requests)==3
    assert len(client.get(f'/api/cases/{cid}').json()['drafts'])==1

def test_background_run_consent_history_and_case_isolation(client,monkeypatch):
    a=matter(client);b=matter(client);monkeypatch.setenv('OPENAI_API_KEY','test')
    monkeypatch.setattr('vigil.workspace_ai.request_json',lambda *args:{'output':[{'type':'message','content':[{'type':'output_text','text':'No source retrieved; research remains incomplete.'}]}]})
    data={'provider':'openai','model':'test','question':'Review the matter'}
    assert client.post(f'/api/cases/{a}/workspace-ai',json=data).status_code==422
    r=client.post(f'/api/cases/{a}/workspace-ai',json={**data,'consent':True});assert r.status_code==200
    rid=r.json()['id']
    for _ in range(100):
        result=client.get(f'/api/cases/{a}/workspace-ai/{rid}').json()
        if result['status']=='complete':break
        time.sleep(.02)
    assert result['status']=='complete'
    assert client.get(f'/api/cases/{b}/workspace-ai/{rid}').status_code==404
    assert client.post(f'/api/cases/{b}/workspace-ai',json={**data,'consent':True,'previous_run_id':rid}).status_code==404
    assert result['events'][-1]['result']['issues']

def test_cancelled_run_never_calls_provider(client,monkeypatch):
    cid=matter(client);monkeypatch.setenv('OPENAI_API_KEY','test')
    monkeypatch.setattr('vigil.workspace_ai.request_json',lambda *args:pytest.fail('Cancelled request reached provider'))
    stop=threading.Event();stop.set()
    with pytest.raises(InterruptedError):run_provider('openai','test','test',Workspace(cid),lambda *args:None,stop)

def wait_done(client,cid,rid):
    for _ in range(200):
        r=client.get(f'/api/cases/{cid}/workspace-ai/{rid}').json()
        if r['status'] not in ('queued','running'):return r
        time.sleep(.02)
    raise AssertionError('Run did not finish')

def test_sessions_preserve_separate_history_and_scope(client,monkeypatch):
    a=matter(client);b=matter(client);monkeypatch.setenv('OPENAI_API_KEY','test')
    prompts=[]
    def fake(provider,model,question,workspace,event,stop):prompts.append(question);return 'Reviewed response for '+question[-40:]
    monkeypatch.setattr('vigil.workspace_ai.run_provider',fake)
    ids=[client.post(f'/api/cases/{a}/ai-sessions',json={'provider':'openai','model':'test','title':title}).json()['id'] for title in ['Session A','Session B']]
    base={'provider':'openai','model':'test','consent':True}
    for sid,question in zip(ids,['ONLY_ALPHA','ONLY_BETA']):
        r=client.post(f'/api/cases/{a}/workspace-ai',json={**base,'session_id':sid,'question':question});assert r.status_code==200,r.text
        assert wait_done(client,a,r.json()['id'])['status']=='complete'
    r=client.post(f'/api/cases/{a}/workspace-ai',json={**base,'session_id':ids[0],'question':'Continue'})
    assert wait_done(client,a,r.json()['id'])['status']=='complete'
    assert 'ONLY_ALPHA' in prompts[-1] and 'ONLY_BETA' not in prompts[-1]
    assert client.get(f'/api/cases/{b}/ai-sessions/{ids[0]}').status_code==404
    assert client.post(f'/api/cases/{b}/workspace-ai',json={**base,'session_id':ids[0],'question':'Cross-case'}).status_code==404
    assert client.post(f'/api/cases/{a}/workspace-ai',json={**base,'model':'wrong-model','session_id':ids[0],'question':'Mismatch'}).status_code==422
    assert len(client.get(f'/api/cases/{a}/ai-sessions/{ids[0]}').json()['runs'])==2

def test_parallel_sessions_and_same_session_busy_guard(client,monkeypatch):
    cid=matter(client);monkeypatch.setenv('OPENAI_API_KEY','test');release=threading.Event()
    def fake(*args):
        assert release.wait(10)
        return 'Completed synthetic task'
    monkeypatch.setattr('vigil.workspace_ai.run_provider',fake)
    ids=[client.post(f'/api/cases/{cid}/ai-sessions',json={'provider':'openai','model':'test','title':str(n)}).json()['id'] for n in range(2)]
    base={'provider':'openai','model':'test','consent':True,'question':'Parallel test'}
    runs=[]
    try:
        for sid in ids:
            r=client.post(f'/api/cases/{cid}/workspace-ai',json={**base,'session_id':sid});assert r.status_code==200;runs.append(r.json()['id'])
        assert client.post(f'/api/cases/{cid}/workspace-ai',json={**base,'session_id':ids[0]}).status_code==409
        assert all(s['running'] for s in client.get(f'/api/cases/{cid}/ai-sessions').json() if s['id'] in ids)
    finally:release.set()
    for rid in runs:assert wait_done(client,cid,rid)['status']=='complete'

def test_new_matter_creates_provider_sessions_atomically(client):
    cid=matter(client,'Automatic conversations')
    sessions=client.get(f'/api/cases/{cid}/ai-sessions').json()
    assert {s['provider'] for s in sessions}=={'codex_subscription','claude_subscription','gemini_subscription'}
    assert len(sessions)==3
    assert all(s['model']=='default' and s['title']=='Automatic conversations' for s in sessions)
    other=matter(client,'Separate matter')
    assert {s['id'] for s in sessions}.isdisjoint(s['id'] for s in client.get(f'/api/cases/{other}/ai-sessions').json())

def test_existing_matter_backfill_preserves_sessions_and_is_idempotent(client):
    from vigil import db
    with db.connect() as c:
        cid=c.execute("INSERT INTO cases(title,created_at) VALUES('Existing matter',?)",(db.now(),)).lastrowid
        sid=c.execute("INSERT INTO ai_sessions(case_id,provider,model,title,created_at) VALUES(?,'codex_subscription','custom-model','Existing conversation',?)",(cid,db.now())).lastrowid
        c.execute("INSERT INTO ai_runs(case_id,provider,model,question,status,answer,created_at,session_id) VALUES(?,'codex_subscription','custom-model','Keep history','complete','Saved answer',?,?)",(cid,db.now(),sid))
    db.init();db.init()
    sessions=client.get(f'/api/cases/{cid}/ai-sessions').json()
    assert len(sessions)==3
    existing=client.get(f'/api/cases/{cid}/ai-sessions/{sid}').json()
    assert existing['model']=='custom-model' and existing['title']=='Existing conversation'
    assert existing['runs'][0]['answer']=='Saved answer'
