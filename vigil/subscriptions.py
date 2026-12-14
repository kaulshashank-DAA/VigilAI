"""Provider-owned browser authentication. No OAuth token parsing or API key handling."""
import atexit,json,os,queue,shutil,subprocess,sys,threading,time
from pathlib import Path
from fastapi import APIRouter,HTTPException
from .workspace_tools import definitions

router=APIRouter()
NAMES={'codex_subscription':'ChatGPT / Codex','claude_subscription':'Claude Code','gemini_subscription':'Gemini CLI'}
login_processes={}

def root():
    base=Path(os.environ.get('VIGIL_PROVIDER_HOME',str(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'VigilAI'/'provider-auth')))
    base.mkdir(parents=True,exist_ok=True)
    return base

def command(provider):
    name={'codex_subscription':'codex','claude_subscription':'claude','gemini_subscription':'gemini'}[provider]
    executable=shutil.which(name+'.exe') or shutil.which(name)
    if executable and Path(executable).suffix.lower() not in ('.cmd','.ps1','.bat'):return [executable]
    if name=='codex':
        candidates=sorted((Path.home()/'.vscode/extensions').glob('openai.chatgpt-*/bin/windows-x86_64/codex.exe'),reverse=True)
        if candidates:return [str(candidates[0])]
    if name=='claude':
        p=Path.home()/'.local/bin/claude.exe'
        if p.exists():return [str(p)]
    if name=='gemini':
        bundled=Path(sys.executable).parent.parent/'provider-tools'
        if (bundled/'node.exe').is_file() and (bundled/'node_modules/@google/gemini-cli/bundle/gemini.js').is_file():
            return [str(bundled/'node.exe'),str(bundled/'node_modules/@google/gemini-cli/bundle/gemini.js')]
        node=shutil.which('node.exe') or shutil.which('node')
        paths=[root().parent/'provider-tools/node_modules/@google/gemini-cli',Path(os.environ.get('APPDATA',''))/'npm/node_modules/@google/gemini-cli']
        if executable:paths.insert(0,Path(executable).parent/'node_modules/@google/gemini-cli')
        for package in paths:
            for suffix in ('bundle/gemini.js','dist/index.js'):
                p=package/suffix
                if node and p.is_file():return [node,str(p)]
    return None

def environment(provider):
    env={k:v for k,v in os.environ.items() if k not in {'OPENAI_API_KEY','ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','GEMINI_API_KEY','GOOGLE_API_KEY','CODEX_API_KEY','VIGIL_DESKTOP_TOKEN','VIGIL_DATA','CLAUDE_CODE_OAUTH_TOKEN','CLAUDE_CODE_USE_BEDROCK','CLAUDE_CODE_USE_VERTEX','CLAUDE_CODE_USE_FOUNDRY'}}
    home=root()/provider;home.mkdir(exist_ok=True)
    if provider=='codex_subscription':env['CODEX_HOME']=str(home)
    elif provider=='claude_subscription':env['CLAUDE_CONFIG_DIR']=str(home)
    else:
        env['GEMINI_CLI_HOME']=str(home)
        settings=home/'.gemini/settings.json';settings.parent.mkdir(exist_ok=True)
        # The official client owns oauth_creds.json. We write only ordinary settings.
        settings.write_text(json.dumps({'security':{'auth':{'selectedType':'oauth-personal'}},'tools':{'core':[]},'mcp':{'allowed':[]},'context':{'discoveryMaxDirs':0,'includeDirectoryTree':False,'memoryDiscoveryBoundaries':[]},'advanced':{'ignoreLocalEnv':True},'telemetry':{'enabled':False}}))
        policies=home/'.gemini/policies';policies.mkdir(exist_ok=True)
        (policies/'vigilai-no-native-tools.toml').write_text('[[rule]]\ntoolName = "*"\ndecision = "deny"\npriority = 999\ndenyMessage = "Use the structured VigilAI case tools instead."\n')
    return env

def working():
    p=root()/'empty-workspace';p.mkdir(exist_ok=True);return p

class CodexRPC:
    def __init__(self):
        cmd=command('codex_subscription')
        if not cmd:raise ValueError('Install the official Codex CLI first')
        for feature in ('shell_tool','unified_exec','apps','plugins','browser_use','computer_use','multi_agent','multi_agent_v2'):
            cmd+=['--disable',feature]
        # Dynamic application tools need the host even with no shell environments.
        cmd+=['--enable','code_mode_host']
        cmd+=['-c','web_search="disabled"','app-server','--listen','stdio://']
        self.process=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',env=environment('codex_subscription'),cwd=working(),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.messages=queue.Queue();self.counter=0;self.pending=[];self.lock=threading.RLock()
        def read():
            for line in self.process.stdout:
                try:self.messages.put(json.loads(line))
                except ValueError:pass
            self.messages.put({'method':'closed'})
        threading.Thread(target=read,daemon=True).start()
        self.ask('initialize',{'clientInfo':{'name':'vigilai','title':'VigilAI','version':'0.2.5'},'capabilities':{'experimentalApi':True}})
        self.send({'method':'initialized'})
    def send(self,message):
        self.process.stdin.write(json.dumps(message)+'\n');self.process.stdin.flush()
    def ask(self,method,params=None,timeout=30):
        with self.lock:
            self.counter+=1;rid=self.counter;self.send({'id':rid,'method':method,'params':params or {}});deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                try:m=self.messages.get(timeout=max(.01,deadline-time.monotonic()))
                except queue.Empty:break
                if m.get('id')==rid and ('result' in m or 'error' in m):
                    if 'error' in m:raise RuntimeError('Codex rejected the request: '+str(m['error'].get('message','Protocol error')))
                    return m['result']
                if m.get('method')=='closed':raise RuntimeError('Codex client closed')
                self.pending.append(m)
            raise RuntimeError('Codex client did not respond in time')
    def next(self):
        if self.pending:return self.pending.pop(0)
        return self.messages.get(timeout=.5)
    def close(self):
        if self.process.poll() is None:self.process.terminate()

_auth=None
_auth_lock=threading.RLock()
def auth_client():
    global _auth
    with _auth_lock:
        if _auth is None or _auth.process.poll() is not None:_auth=CodexRPC()
        return _auth

@router.get('/api/subscriptions')
def status():
    results=[]
    for provider,name in NAMES.items():
        installed=bool(command(provider));state='not_installed';message='Install the official provider client to sign in.'
        if installed:
            state='sign_in_required';message='Sign in through the provider browser flow. No API key is needed.'
            try:
                if provider=='codex_subscription':
                    account=auth_client().ask('account/read',{'refreshToken':False}).get('account')
                    if account and account.get('type')=='chatgpt':state='signed_in';message='Signed in with ChatGPT. Model access remains subject to your plan.'
                elif provider=='claude_subscription':
                    result=subprocess.run(command(provider)+['auth','status'],env=environment(provider),cwd=working(),capture_output=True,text=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    value=json.loads(result.stdout)
                    if value.get('loggedIn') and value.get('authMethod') in ('oauth','claude.ai','claudeAi'):state='signed_in';message='Signed in through the official Claude Code client.'
                elif (root()/provider/'.gemini/oauth_creds.json').exists():
                    state='cached_sign_in';message='Google sign-in cached by Gemini CLI. The next response will verify access.'
            except Exception:message='Client installed; sign in or refresh connection status.'
        results.append({'id':provider,'name':name,'installed':installed,'state':state,'message':message})
    return results

@router.post('/api/subscriptions/{provider}/login')
def login(provider:str):
    if provider not in NAMES:raise HTTPException(404,'Unknown provider')
    cmd=command(provider)
    if not cmd:raise HTTPException(422,'Install the official provider client first')
    if provider=='codex_subscription':
        value=auth_client().ask('account/login/start',{'type':'chatgpt'})
        return {'url':value['authUrl'],'message':'Complete ChatGPT sign-in in your browser, then refresh the connection.'}
    old=login_processes.get(provider)
    if old and old.poll() is None:return {'message':'The provider sign-in window is already open.'}
    args=['auth','login','--claudeai'] if provider=='claude_subscription' else []
    login_processes[provider]=subprocess.Popen(cmd+args,env=environment(provider),cwd=working(),creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0))
    return {'message':'Complete sign-in in the provider browser window. For Gemini, choose Login with Google in its client, then close that client and refresh here.'}

def run_codex(model,question,workspace,event,cancelled,instructions):
    client=CodexRPC();calls=0;answer=[]
    try:
        account=client.ask('account/read',{'refreshToken':False}).get('account')
        if not account or account.get('type')!='chatgpt':raise ValueError('Sign in with ChatGPT first')
        params={'cwd':str(working()),'approvalPolicy':'never','sandbox':'read-only','environments':[], 'selectedCapabilityRoots':[], 'ephemeral':True,'developerInstructions':instructions,'dynamicTools':[{'type':'function','name':s['name'],'description':s['description'],'inputSchema':s['parameters']} for s in definitions(workspace.allow_drafts)]}
        if model not in ('','default'):params['model']=model
        tid=client.ask('thread/start',params)['thread']['id']
        turn=client.ask('turn/start',{'threadId':tid,'input':[{'type':'text','text':question}]})['turn']['id']
        deadline=time.monotonic()+600
        while time.monotonic()<deadline:
            if cancelled.is_set():
                client.ask('turn/interrupt',{'threadId':tid,'turnId':turn});raise InterruptedError('Run stopped by user')
            try:m=client.next()
            except queue.Empty:continue
            method=m.get('method');p=m.get('params',{})
            if method=='item/tool/call' and 'id' in m:
                calls+=1
                if calls>24:raise RuntimeError('Tool limit reached; narrow the task')
                name=p.get('tool');args=p.get('arguments',{})
                event('tool_call',{'name':name})
                try:result=workspace.call(name,args);ok=True
                except Exception as e:result={'error':str(e.detail) if isinstance(e,HTTPException) else str(e)};ok=False
                event('tool_completed' if ok else 'tool_rejected',{'tool':name,'arguments':args,'result':result})
                client.send({'id':m['id'],'result':{'contentItems':[{'type':'inputText','text':json.dumps(result,ensure_ascii=False)}],'success':ok}})
            elif 'id' in m and method:
                # Never grant arbitrary commands, file writes, external connectors or permissions.
                client.send({'id':m['id'],'error':{'code':-32601,'message':'Only VigilAI case-scoped tools are supported'}})
            elif method=='item/completed' and p.get('item',{}).get('type')=='agentMessage':answer.append(p['item'].get('text',''))
            elif method=='turn/completed':
                if p['turn']['status']!='completed':raise RuntimeError('Codex turn did not complete. Check sign-in, plan limits and selected model.')
                if not answer:raise RuntimeError('Codex returned no answer')
                return '\n'.join(answer)
            elif method=='closed':raise RuntimeError('Codex client closed before completion')
        raise RuntimeError('Codex response timed out')
    finally:client.close()

def run_cli(provider,model,question,workspace,event,cancelled,instructions):
    cmd=command(provider)
    if not cmd:raise ValueError('Install the official provider client first')
    history=[];calls=0
    protocol='Return only JSON: {"answer":"...","calls":[]} or {"answer":"","calls":[{"name":"tool_name","arguments":{...}}]}. Tool requests are data for VigilAI to validate. Do not invoke built-in tools. Available tools: '+json.dumps(definitions(workspace.allow_drafts))
    for round_number in range(8):
        if cancelled.is_set():raise InterruptedError('Run stopped by user')
        prompt=instructions+'\n'+protocol+'\nUser request:\n'+question+'\nPrior tool results:\n'+json.dumps(history,ensure_ascii=False)
        if len(prompt)>250000:raise RuntimeError('Context limit reached; narrow the task')
        if provider=='claude_subscription':args=['-p','--output-format','json','--tools','','--safe-mode','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--no-session-persistence']
        else:args=['--output-format','json','--prompt','Respond to the input using the required JSON protocol.']
        if model not in ('','default'):args+=['--model',model]
        event('provider_request',{'round':round_number+1,'connection':'provider browser sign-in'})
        process=subprocess.Popen(cmd+args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',env=environment(provider),cwd=working(),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            deadline=time.monotonic()+300;first=True
            while True:
                try:stdout,stderr=process.communicate(prompt if first else None,timeout=.5);break
                except subprocess.TimeoutExpired:
                    first=False
                    if cancelled.is_set():raise InterruptedError('Run stopped by user')
                    if time.monotonic()>deadline:raise RuntimeError('Provider client timed out')
            if process.returncode:raise RuntimeError('Provider client could not complete the request. Check browser sign-in, plan access and model selection. No API key is required.')
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)
        value=json.loads(stdout);text=value.get('result') if provider=='claude_subscription' else value.get('response')
        if not isinstance(text,str):raise RuntimeError('Provider returned no text response')
        text=text.strip()
        if text.startswith('```'):text=text.split('\n',1)[1].rsplit('```',1)[0]
        try:reply=json.loads(text)
        except ValueError:raise RuntimeError('Provider did not follow the structured response protocol; no tools were executed')
        requests=reply.get('calls',[])
        if not requests:
            if not reply.get('answer'):raise RuntimeError('Provider returned an empty answer')
            return reply['answer']
        for call in requests:
            if cancelled.is_set():raise InterruptedError('Run stopped by user')
            calls+=1
            if calls>24:raise RuntimeError('Tool limit reached; narrow the task')
            event('tool_call',{'name':call.get('name')})
            try:result=workspace.call(call['name'],call.get('arguments',{}));ok=True
            except Exception as e:result={'error':str(e.detail) if isinstance(e,HTTPException) else str(e)};ok=False
            event('tool_completed' if ok else 'tool_rejected',{'tool':call.get('name'),'arguments':call.get('arguments',{}),'result':result})
            history.append({'call':call,'result':result})
    raise RuntimeError('Provider round limit reached; narrow the task')

def run(provider,model,question,workspace,event,cancelled,instructions):
    if provider=='codex_subscription':return run_codex(model,question,workspace,event,cancelled,instructions)
    return run_cli(provider,model,question,workspace,event,cancelled,instructions)

@atexit.register
def cleanup():
    if _auth is not None:_auth.close()
