"""Invite-only accounts and opaque cookie sessions for sharing mode."""
import os,sqlite3,secrets,hashlib,hmac,time,re,getpass,importlib.util
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import APIRouter,HTTPException,Request,Response
from pydantic import BaseModel,Field
ROOT=Path(__file__).resolve().parent.parent
DATA=Path(os.environ.get('STUDY_DATA_DIR',ROOT/'data'));DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'projects.sqlite3';ONLINE=os.environ.get('STUDY_MODE','local')=='online'
PUBLIC_URL=os.environ.get('STUDY_PUBLIC_URL','').rstrip('/')
COOKIE='study_session';identity=ContextVar('study_identity',default=None)
if ONLINE:
    parsed=urlsplit(PUBLIC_URL)
    if parsed.scheme not in ['http','https'] or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:raise RuntimeError('STUDY_PUBLIC_URL must be the exact HTTPS site origin.')
    if parsed.scheme!='https' and os.environ.get('STUDY_ALLOW_HTTP')!='1':raise RuntimeError('HTTPS required. STUDY_ALLOW_HTTP=1 is for isolated local tests only.')

def connect():
    c=sqlite3.connect(DB,timeout=15);c.execute('PRAGMA foreign_keys=ON');return c
with connect() as c:
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,username TEXT UNIQUE NOT NULL,password TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,expires REAL NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS login_failures(bucket TEXT PRIMARY KEY,attempts INTEGER NOT NULL,expires REAL NOT NULL)')

def user_id():
    if not ONLINE:return 'local'
    user=identity.get()
    if not user:raise HTTPException(401,'请先登录 / Sign in required')
    return user['id']

def hash_password(password):
    if not 12<=len(password)<=256:raise ValueError('Password must contain 12–256 characters.')
    salt=secrets.token_bytes(16);digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)
    return '600000$'+salt.hex()+'$'+digest.hex()

def verify(password,stored):
    try:
        rounds,salt,digest=stored.split('$');value=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(rounds))
        return hmac.compare_digest(value.hex(),digest)
    except (ValueError,TypeError):return False
DUMMY=hash_password('not-a-real-account-password')

def create_user(username,password):
    username=username.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,39}',username):raise ValueError('Username: 3–40 lowercase letters, digits, dot, dash or underscore.')
    uid=secrets.token_hex(16)
    with connect() as c:c.execute('INSERT INTO users VALUES (?,?,?)',(uid,username,hash_password(password)))
    return uid

def session_user(token):
    if not token or len(token)>128:return None
    with connect() as c:row=c.execute('SELECT u.id,u.username FROM sessions s JOIN users u ON s.user_id=u.id WHERE s.token_hash=? AND s.expires>?',(hashlib.sha256(token.encode()).hexdigest(),time.time())).fetchone()
    return {'id':row[0],'username':row[1]} if row else None

def issue(response,uid):
    token=secrets.token_urlsafe(32)
    with connect() as c:
        c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),));c.execute('INSERT INTO sessions VALUES (?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),uid,time.time()+7*86400))
    response.set_cookie(COOKIE,token,max_age=7*86400,httponly=True,secure=PUBLIC_URL.startswith('https://'),samesite='lax',path='/')

router=APIRouter(prefix='/api/auth')
class Login(BaseModel):
    username:str=Field(min_length=1,max_length=80);password:str=Field(min_length=1,max_length=256)
class Change(BaseModel):
    current_password:str=Field(min_length=1,max_length=256);new_password:str=Field(min_length=12,max_length=256)

@router.get('/me')
def me():
    models=Path(os.environ.get('STUDY_MODEL_DIR',ROOT/'models'))
    ready=bool(importlib.util.find_spec('kokoro_onnx')) and (models/'kokoro-v1.0.onnx').is_file() and (models/'voices-v1.0.bin').is_file()
    return {'mode':'online' if ONLINE else 'local','user':identity.get() if ONLINE else {'id':'local','username':'Local'},'kokoro_ready':ready,'api_enabled':os.environ.get('STUDY_ENABLE_API')=='1','ollama_enabled':os.environ.get('STUDY_ENABLE_OLLAMA')=='1'}

@router.post('/login')
def login(body:Login,request:Request,response:Response):
    if not ONLINE:raise HTTPException(400,'Accounts are enabled only in sharing mode.')
    username=body.username.strip().lower();now=time.time();peer=request.client.host if request.client else 'unknown'
    buckets=[('user:'+username,8),('peer:'+peer,50)]
    with connect() as c:
        c.execute('DELETE FROM login_failures WHERE expires<?',(now,))
        for bucket,limit in buckets:
            row=c.execute('SELECT attempts FROM login_failures WHERE bucket=?',(bucket,)).fetchone()
            if row and row[0]>=limit:raise HTTPException(429,'Too many attempts. Wait 15 minutes.')
        row=c.execute('SELECT id,password FROM users WHERE username=?',(username,)).fetchone()
    valid=verify(body.password,row[1] if row else DUMMY)
    if not row or not valid:
        with connect() as c:
            for bucket,_ in buckets:c.execute('INSERT INTO login_failures VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1',(bucket,now+900))
        raise HTTPException(401,'用户名或密码不正确 / Incorrect username or password')
    with connect() as c:c.execute('DELETE FROM login_failures WHERE bucket=?',('user:'+username,))
    issue(response,row[0]);return {'ok':True}

@router.post('/logout')
def logout(request:Request,response:Response):
    token=request.cookies.get(COOKIE,'')
    with connect() as c:c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
    response.delete_cookie(COOKIE,path='/');return {'ok':True}

@router.post('/password')
def password(body:Change,response:Response):
    uid=user_id()
    with connect() as c:row=c.execute('SELECT password FROM users WHERE id=?',(uid,)).fetchone()
    if not row or not verify(body.current_password,row[0]):raise HTTPException(400,'Current password is incorrect.')
    with connect() as c:
        c.execute('UPDATE users SET password=? WHERE id=?',(hash_password(body.new_password),uid));c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
    issue(response,uid);return {'ok':True}
