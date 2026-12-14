import json,threading
import io
import pytest
from tests.test_workflows import client,matter
from vigil import subscriptions as s
from vigil.workspace_tools import Workspace

def test_blank_prompt_never_starts_provider(client):
    cid=matter(client)
    for question in ('','   ','\n\t'):
        response=client.post(f'/api/cases/{cid}/workspace-ai',json={'provider':'codex_subscription','model':'default','consent':True,'question':question})
        assert response.status_code==422

def test_codex_keeps_dynamic_tool_host_enabled(monkeypatch,tmp_path):
    captured=[]
    class Process:
        stdout=io.StringIO('')
        stdin=io.StringIO()
        def __init__(self,cmd,**kwargs):captured.extend(cmd)
        def poll(self):return 0
    monkeypatch.setattr(s,'command',lambda provider:['codex.exe'])
    monkeypatch.setattr(s,'environment',lambda provider:{})
    monkeypatch.setattr(s,'working',lambda:tmp_path)
    monkeypatch.setattr(s.subprocess,'Popen',Process)
    monkeypatch.setattr(s.CodexRPC,'ask',lambda *args,**kwargs:{})
    s.CodexRPC().close()
    enabled=[captured[i+1] for i,x in enumerate(captured) if x=='--enable']
    disabled=[captured[i+1] for i,x in enumerate(captured) if x=='--disable']
    assert 'code_mode_host' in enabled and 'code_mode_host' not in disabled
    assert {'shell_tool','unified_exec','browser_use','computer_use'}.issubset(disabled)

def test_browser_provider_runs_use_scoped_tools_without_api_keys(client,monkeypatch,tmp_path):
    monkeypatch.setenv('VIGIL_PROVIDER_HOME',str(tmp_path/'provider-home'))
    monkeypatch.setenv('OPENAI_API_KEY','must-not-be-used')
    monkeypatch.setenv('ANTHROPIC_API_KEY','must-not-be-used')
    monkeypatch.setattr(s,'command',lambda p:['official-client.exe'])
    cid=matter(client);other=matter(client,'Other private case')
    did=client.post(f'/api/cases/{other}/documents',files={'file':('other.txt',b'Other matter private data')}).json()['id']
    responses=[{'calls':[{'name':'matter_context','arguments':{}},{'name':'read_document','arguments':{'document_id':did,'page':1}}],'answer':''},{'calls':[],'answer':'No assertion established; review the original records.'}]
    captured=[]
    class Process:
        returncode=0
        def __init__(self,cmd,**kwargs):captured.append((cmd,kwargs));self.response=responses.pop(0)
        def communicate(self,prompt=None,timeout=None):
            if len(captured)==2:assert 'Other matter private data' not in prompt
            return json.dumps({'result':json.dumps(self.response)}),''
        def poll(self):return 0
    monkeypatch.setattr(s.subprocess,'Popen',Process)
    answer=s.run_cli('claude_subscription','default','Review this matter',Workspace(cid,False),lambda *args:None,threading.Event(),'Use only source-backed claims')
    assert 'No assertion' in answer
    args,options=captured[0]
    assert args[args.index('--tools')+1]=='' and '--safe-mode' in args
    assert 'ANTHROPIC_API_KEY' not in options['env'] and 'OPENAI_API_KEY' not in options['env']

def test_codex_uses_dynamic_tools_and_disabled_environment(client,monkeypatch):
    cid=matter(client);messages=[]
    class RPC:
        def ask(self,method,params):
            messages.append((method,params))
            if method=='account/read':return {'account':{'type':'chatgpt'}}
            if method=='thread/start':return {'thread':{'id':'test-thread'}}
            if method=='turn/start':return {'turn':{'id':'test-turn'}}
        def __init__(self):self.events=iter([{'id':99,'method':'item/tool/call','params':{'tool':'matter_context','arguments':{}}},{'method':'item/completed','params':{'item':{'type':'agentMessage','text':'Verified tool access; facts need review.'}}},{'method':'turn/completed','params':{'turn':{'status':'completed'}}}])
        def next(self):return next(self.events)
        def send(self,m):messages.append(('reply',m))
        def close(self):pass
    monkeypatch.setattr(s,'CodexRPC',RPC)
    result=s.run_codex('default','Review',Workspace(cid,False),lambda *args:None,threading.Event(),'Ground claims')
    assert result.startswith('Verified')
    params=next(v for k,v in messages if k=='thread/start')
    assert params['environments']==[] and params['sandbox']=='read-only'
    assert all(t['type']=='function' for t in params['dynamicTools'])
    assert not any(t['name']=='save_review_draft' for t in params['dynamicTools'])

def test_subscription_session_does_not_require_api_key(client,monkeypatch):
    from vigil import workspace_ai as ai
    cid=matter(client)
    monkeypatch.setattr(s,'command',lambda provider:['official.exe'])
    monkeypatch.setattr(ai.pool,'submit',lambda *args:None)
    sid=client.post(f'/api/cases/{cid}/ai-sessions',json={'provider':'codex_subscription','model':'default','title':'Browser login'}).json()['id']
    response=client.post(f'/api/cases/{cid}/workspace-ai',json={'provider':'codex_subscription','model':'default','session_id':sid,'question':'Check evidence','consent':True})
    assert response.status_code==200
    ai.active.pop(response.json()['id'])
