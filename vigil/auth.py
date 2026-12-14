"""Optional local password gate. This does not encrypt data on disk."""
import hashlib,hmac,json,secrets,time,threading
from pathlib import Path
from fastapi import APIRouter,HTTPException,Request,Response
from pydantic import BaseModel,Field
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from . import db

router=APIRouter()
COOKIE='vigil_session'
sessions={}
failures=[]
lock=threading.RLock()
IDLE=30*60
LIFETIME=8*60*60

def config_path():return db.DATA/'access.json'

def configured():return config_path().exists()

def configuration():
    try:
        value=json.loads(config_path().read_text(encoding='utf-8'))
        if value['version']!=1 or len(bytes.fromhex(value['salt']))!=16 or len(bytes.fromhex(value['hash']))!=32:raise ValueError()
        return value
    except (OSError,ValueError,KeyError,TypeError):raise HTTPException(503,'Local access configuration needs recovery from the Windows console')

def derive(password,salt):
    return Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(password.encode('utf-8'))

def verify(password,value):return hmac.compare_digest(derive(password,bytes.fromhex(value['salt'])),bytes.fromhex(value['hash']))

def set_password(password,current_password=None):
    if not 12<=len(password)<=256:raise ValueError('Use a password between 12 and 256 characters')
    with lock:
        if configured() and (current_password is None or not verify(current_password,configuration())):raise ValueError('Current password did not match')
        salt=secrets.token_bytes(16)
        value={'version':1,'salt':salt.hex(),'hash':derive(password,salt).hex(),'updated_at':db.now()}
        db.DATA.mkdir(parents=True,exist_ok=True)
        pending=config_path().with_suffix('.pending')
        pending.write_text(json.dumps(value),encoding='utf-8');pending.replace(config_path())
        sessions.clear()

def authenticated(request):
    if not configured():return True
    value=configuration()  # Malformed configuration must fail closed.
    token=request.cookies.get(COOKIE,'')
    digest=hashlib.sha256(token.encode()).hexdigest()
    now=time.monotonic()
    with lock:
        for k,s in list(sessions.items()):
            if now-s['last']>IDLE or now-s['started']>LIFETIME or s['version']!=value['hash']:sessions.pop(k,None)
        session=sessions.get(digest)
        if not session:return False
        session['last']=now
    return True

class Login(BaseModel):
    password:str=Field(min_length=1,max_length=256)

@router.get('/api/auth/status')
def status(request:Request):
    return {'configured':configured(),'authenticated':authenticated(request),'idle_minutes':30,'maximum_hours':8,'active_data_encrypted':False}

@router.post('/api/auth/login')
def login(data:Login,response:Response):
    if not configured():raise HTTPException(409,'Set a local password using Configure-Access.cmd first')
    # A single local account: global throttling cannot be bypassed by changing headers.
    with lock:
        now=time.monotonic();failures[:]=[t for t in failures if now-t<60]
        if len(failures)>=5:raise HTTPException(429,'Too many unsuccessful attempts. Wait one minute.')
        value=configuration()
        if not verify(data.password,value):
            failures.append(now)
            raise HTTPException(401,'Password did not match')
        failures.clear()
        token=secrets.token_urlsafe(32)
        sessions[hashlib.sha256(token.encode()).hexdigest()]={'started':now,'last':now,'version':value['hash']}
    response.set_cookie(COOKIE,token,httponly=True,samesite='strict',path='/',max_age=LIFETIME)
    response.headers['Cache-Control']='no-store'
    return {'ok':True}

@router.post('/api/auth/logout')
def logout(request:Request,response:Response):
    token=request.cookies.get(COOKIE,'')
    with lock:sessions.pop(hashlib.sha256(token.encode()).hexdigest(),None)
    response.delete_cookie(COOKIE,path='/');response.headers['Cache-Control']='no-store'
    return {'ok':True}
