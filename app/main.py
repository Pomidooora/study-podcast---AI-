import json,sqlite3,uuid,threading,time,os,shutil,zipfile,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from urllib.parse import urlsplit
from starlette.concurrency import run_in_threadpool
from . import auth
from fastapi import FastAPI,HTTPException,UploadFile,File,Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from .core import extract,sections,generate_section,parse_script,estimate,DEFAULT_PRONUNCIATIONS
from .audio import render,speech,ROOT
DATA=Path(os.environ.get('STUDY_DATA_DIR',ROOT/'data'));DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'projects.sqlite3';pool=ThreadPoolExecutor(max_workers=1);jobs={};active=set();lock=threading.Lock()
with sqlite3.connect(DB) as c:
    c.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, body TEXT NOT NULL)')
    if 'owner_id' not in [r[1] for r in c.execute('PRAGMA table_info(projects)')]:c.execute('ALTER TABLE projects ADD COLUMN owner_id TEXT')
    c.execute('CREATE INDEX IF NOT EXISTS projects_owner ON projects(owner_id)')
    c.execute('CREATE TABLE IF NOT EXISTS generation_jobs(id TEXT PRIMARY KEY,owner_id TEXT,project_id TEXT,body TEXT,updated REAL)')
    for jid,body in c.execute('SELECT id,body FROM generation_jobs').fetchall():
        j=json.loads(body)
        if j['status'] in ['queued','running']:
            j.update(status='error',message='Server restarted; saved projects/audio remain. Generate again.')
            c.execute('UPDATE generation_jobs SET body=? WHERE id=?',(json.dumps(j),jid))
app=FastAPI(title='Study Podcasts',docs_url=None if auth.ONLINE else '/api/docs',openapi_url=None if auth.ONLINE else '/openapi.json')
app.include_router(auth.router)

@app.middleware('http')
async def access_control(request:Request,call_next):
    JSONResponse=__import__('fastapi').responses.JSONResponse
    host=request.url.netloc if auth.ONLINE else request.url.hostname
    allowed=[urlsplit(auth.PUBLIC_URL).netloc] if auth.ONLINE else ['localhost','127.0.0.1','::1','testserver']
    if host not in allowed:return JSONResponse({'detail':'Unexpected host'},403)
    expected=auth.PUBLIC_URL if auth.ONLINE else str(request.base_url).rstrip('/')
    if request.method not in ['GET','HEAD','OPTIONS']:
        if request.headers.get('origin') not in [None,expected]:return JSONResponse({'detail':'Cross-origin write rejected'},403)
        if auth.ONLINE and (request.headers.get('x-study-client')!='1' or request.headers.get('sec-fetch-site')=='cross-site'):return JSONResponse({'detail':'Same-origin application request required'},403)
        if request.headers.get('transfer-encoding'):return JSONResponse({'detail':'Content-Length required'},411)
        try:length=int(request.headers.get('content-length','0'))
        except ValueError:return JSONResponse({'detail':'Invalid content length'},400)
        if length>22*1024*1024:return JSONResponse({'detail':'Maximum request is 22 MB'},413)
    user=auth.session_user(request.cookies.get(auth.COOKIE)) if auth.ONLINE else None
    token=auth.identity.set(user)
    try:
        if auth.ONLINE and request.url.path.startswith('/api/') and request.url.path not in ['/api/health','/api/auth/me','/api/auth/login'] and not user:return JSONResponse({'detail':'请先登录 / Sign in required'},401)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff';response.headers['X-Frame-Options']='DENY';response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        if auth.ONLINE:response.headers['Cache-Control']='no-store'
        return response
    finally:auth.identity.reset(token)

def save(p):
    uid=auth.user_id()
    with sqlite3.connect(DB,timeout=15) as c:
        row=c.execute('SELECT owner_id FROM projects WHERE id=?',(p['id'],)).fetchone()
        if auth.ONLINE and row and row[0]!=uid:raise HTTPException(404,'Project not found')
        c.execute('INSERT OR REPLACE INTO projects(id,body,owner_id) VALUES (?,?,?)',(p['id'],json.dumps(p,ensure_ascii=False),row[0] if row else uid))

def load(pid):
    with sqlite3.connect(DB,timeout=15) as c:r=c.execute('SELECT body,owner_id FROM projects WHERE id=?',(pid,)).fetchone()
    if not r or (auth.ONLINE and r[1]!=auth.user_id()):raise HTTPException(404,'Project not found')
    p=json.loads(r[0]);history=[]
    for manifest in (DATA/pid).glob('*/manifest.json'):
        revision=manifest.parent.name
        if not re.fullmatch(r'[0-9a-f]{32}',revision):continue
        try:
            audio=json.loads(manifest.read_text())
            if not (manifest.parent/'episode.mp3').is_file() or not isinstance(audio.get('files'),list) or not isinstance(audio.get('chapters'),list):continue
            audio.update(revision=revision,created_at=manifest.stat().st_mtime);history.append(audio)
        except (OSError,ValueError,TypeError):continue
    history.sort(key=lambda a:a['created_at'],reverse=True);p['audio_history']=history
    if not p.get('audio') and history:p['audio']=history[0];p['audio_stale']=True
    return p

def available(pid):
    if auth.ONLINE:load(pid)
    if pid in active:raise HTTPException(409,'This project is generating. Wait for completion before editing.')

def ensure_provider(settings):
    if not auth.ONLINE:return
    for name,flag in [('api','STUDY_ENABLE_API'),('ollama','STUDY_ENABLE_OLLAMA')]:
        if settings.get('provider')==name and os.environ.get(flag)!='1':raise ValueError(name+' is not enabled by the host.')

def owner_usage():
    with sqlite3.connect(DB) as c:ids=[r[0] for r in c.execute('SELECT id FROM projects WHERE owner_id=?',(auth.user_id(),))]
    return sum(f.stat().st_size for pid in ids for f in (DATA/pid).rglob('*') if f.is_file())

def submit(pid,fn):
    load(pid);uid=auth.user_id()
    with lock:
        available(pid)
        if auth.ONLINE:
            if len(active)>=8:raise HTTPException(429,'Queue full. Try later.')
            if any(j.get('owner_id')==uid and j['status'] in ['queued','running'] for j in jobs.values()):raise HTTPException(429,'You already have a queued/running task.')
            if owner_usage()>=int(os.environ.get('STUDY_USER_QUOTA_MB','2048'))*1024*1024:raise HTTPException(413,'Storage quota reached. Delete unused projects.')
        active.add(pid)
    jid=uuid.uuid4().hex;jobs[jid]={'status':'queued','progress':0,'message':'任务已排队 / Queued','owner_id':uid,'project_id':pid}
    def persist():
        with sqlite3.connect(DB,timeout=15) as c:c.execute('INSERT OR REPLACE INTO generation_jobs VALUES (?,?,?,?,?)',(jid,uid,pid,json.dumps(jobs[jid],ensure_ascii=False),time.time()))
    try:persist()
    except Exception:
        with lock:active.discard(pid);jobs.pop(jid,None)
        raise
    def progress(n,msg):jobs[jid].update(progress=n,message=msg);persist()
    def task():
        try:
            jobs[jid].update(status='running',message='Generating');persist()
            result=fn(progress);jobs[jid].update(status='complete',progress=1,result=result,message='Complete')
        except Exception as e:jobs[jid].update(status='error',message=str(e))
        finally:
            with lock:active.discard(pid)
            persist()
            with lock:
                done=[k for k,j in jobs.items() if j['status'] in ['complete','error']]
                for k in done[:-100]:jobs.pop(k,None)
            with sqlite3.connect(DB) as c:c.execute('DELETE FROM generation_jobs WHERE updated<?',(time.time()-7*86400,))
    pool.submit(copy_context().run,task);return {'job':jid}

class Settings(BaseModel):
    mode:str='qa';language:str='english';duration:int=10;detail:str='standard';examples:bool=True;repeat_definitions:bool=False;exact_definitions:bool=True
    recall_pause:float=Field(5,ge=3,le=6);provider:str='offline';model:str='qwen2.5:3b';api_consent:bool=False
    engine:str='espeak';speed:float=Field(1,ge=.75,le=2);voice_a:str='af_heart';voice_b:str='am_michael';kokoro_ready:bool=False
    pronunciations:dict[str,str]=Field(default_factory=lambda:DEFAULT_PRONUNCIATIONS.copy())
class Create(BaseModel):
    title:str='Revision episode';course:str='University revision';text:str=Field(min_length=1,max_length=200000)
class Edit(BaseModel):
    title:str;script:str
class ProjectEdit(BaseModel):
    text:str=Field(min_length=1,max_length=200000);title:str;course:str

@app.get('/api/health')
def health():return {'ok':True,'ffmpeg':bool(shutil.which('ffmpeg')),'mode':'online' if auth.ONLINE else 'local'}
@app.get('/api/projects')
def listing():
    with sqlite3.connect(DB) as c:rows=[json.loads(r[0]) for r in c.execute('SELECT body FROM projects WHERE owner_id=? ORDER BY rowid DESC',(auth.user_id(),))] if auth.ONLINE else [json.loads(r[0]) for r in c.execute('SELECT body FROM projects ORDER BY rowid DESC')]
    return [{'id':p['id'],'title':p['title'],'course':p['course']} for p in rows]
@app.post('/api/projects')
def create(body:Create):
    if auth.ONLINE:
        with sqlite3.connect(DB) as c:count=c.execute('SELECT COUNT(*) FROM projects WHERE owner_id=?',(auth.user_id(),)).fetchone()[0]
        if count>=20:raise HTTPException(413,'Maximum 20 projects per account.')
    p={'id':uuid.uuid4().hex,'title':body.title,'course':body.course,'text':body.text,'warnings':[],'settings':Settings().model_dump(),'sections':[],'audio':None}
    if auth.ONLINE and auth.me()['kokoro_ready']:p['settings'].update(engine='kokoro',kokoro_ready=True)
    save(p);return p
@app.post('/api/upload')
async def upload(file:UploadFile=File(...)):
    data=await file.read(20*1024*1024+1)
    if len(data)>20*1024*1024:raise HTTPException(413,'Maximum upload is 20 MB.')
    if Path(file.filename or '').suffix.lower()=='.docx':
        try:
            with zipfile.ZipFile(__import__('io').BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist())>100*1024*1024:raise HTTPException(413,'Unpacked DOCX is too large.')
        except zipfile.BadZipFile:raise HTTPException(400,'Invalid DOCX archive')
    try:result=await run_in_threadpool(extract,file.filename or '',data)
    except Exception as e:raise HTTPException(400,str(e))
    if len(result['text'])>200000:raise HTTPException(413,'Extracted text exceeds 200,000 characters. Split the notes into smaller files.')
    p=create(Create(title=Path(file.filename).stem,text=result['text']));p.update(warnings=result['warnings'],pages=result['pages']);save(p);return p
@app.get('/api/projects/{pid}')
def get_project(pid:str):return load(pid)
@app.put('/api/projects/{pid}')
def edit_project(pid:str,body:ProjectEdit):
    available(pid);p=load(pid);changed=body.text!=p['text'];p.update(body.model_dump())
    if changed:p['sections']=[];p['audio_stale']=True
    save(p);return p
@app.put('/api/projects/{pid}/settings')
def settings(pid:str,s:Settings):
    available(pid)
    if s.mode not in ['solo','qa','rapid','recall'] or s.language not in ['english','bilingual'] or s.duration not in [5,10,15,20,30] or s.provider not in ['offline','ollama','api'] or s.engine not in ['espeak','kokoro']:raise HTTPException(400,'Unsupported setting')
    if s.engine=='kokoro' and s.mode!='solo' and s.voice_a==s.voice_b:raise HTTPException(400,'Choose two different Kokoro voices for a two-host mode.')
    try:ensure_provider(s.model_dump())
    except ValueError as e:raise HTTPException(400,str(e))
    if auth.ONLINE:s.kokoro_ready=auth.me()['kokoro_ready']
    p=load(pid);p['audio_stale']=p.get('audio_stale',False) or s.model_dump()!=p['settings'];p['settings']=s.model_dump();save(p)
    with sqlite3.connect(DB) as c:c.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',('defaults:'+auth.user_id(),json.dumps(s.model_dump())))
    return p
@app.post('/api/projects/{pid}/script')
def script(pid:str):
    def work(progress):
        p=load(pid);ensure_provider(p['settings']);parts=sections(p['text'])
        if not parts:raise ValueError('No study sections found after removing references and page markers.')
        if sum(len(x['source']) for x in parts)>200000:raise ValueError('Split this project into smaller revision topics.')
        generated=[]
        for i,part in enumerate(parts):
            if p['settings']['provider']!='offline' and len(part['source'])>18000:raise ValueError(f'Section {part["title"]} is too long. Add Markdown headings to split it; no text was silently truncated.')
            part['script']=generate_section(part,p['settings'],round(p['settings']['duration']*145/len(parts)));part['estimate']=estimate(part['script'],p['settings']['speed']);generated.append(part);progress((i+1)/len(parts),f'Script section {i+1}/{len(parts)}')
        p['sections']=generated;p['audio_stale']=True;p['script_notice']='Offline baseline preserves source content and ignores target duration/detail. AI output requires factual review; duration is an estimate.' if p['settings']['provider']=='offline' else 'Review every generated fact and exact definition against the notes before audio generation. Target duration is approximate.';save(p);return p
    return submit(pid,work)
@app.put('/api/projects/{pid}/sections/{index}')
def edit(pid:str,index:int,body:Edit):
    available(pid);p=load(pid)
    if not 0<=index<len(p['sections']):raise HTTPException(404,'Section not found')
    try:parse_script(body.script)
    except ValueError as e:raise HTTPException(400,str(e))
    p['sections'][index].update(title=body.title,script=body.script,estimate=estimate(body.script,p['settings']['speed']));p['audio_stale']=True;save(p);return p
@app.post('/api/projects/{pid}/sections/{index}/regenerate')
def regenerate(pid:str,index:int):
    p=load(pid)
    if not 0<=index<len(p['sections']):raise HTTPException(404,'Section not found')
    def work(progress):
        p=load(pid);ensure_provider(p['settings']);part=p['sections'][index];part['script']=generate_section(part,p['settings'],round(p['settings']['duration']*145/len(p['sections'])));part['estimate']=estimate(part['script'],p['settings']['speed']);p['audio_stale']=True;save(p);return p
    return submit(pid,work)
@app.post('/api/projects/{pid}/preview/{speaker}')
def preview(pid:str,speaker:str):
    if speaker not in ['a','b']:raise HTTPException(400,'Choose voice a or b')
    def work(progress):
        p=load(pid);out=DATA/pid/'preview';out.mkdir(parents=True,exist_ok=True);path=out/(speaker+'.wav');speech('What are the four functions of management? Planning, organizing, leading, and controlling.',path,'Host A' if speaker=='a' else 'Host B',p['settings']);return {'url':f'/api/projects/{pid}/preview-file/{speaker}'}
    return submit(pid,work)
@app.get('/api/projects/{pid}/preview-file/{speaker}')
def preview_file(pid:str,speaker:str):
    load(pid)
    if speaker not in ['a','b']:raise HTTPException(404)
    return FileResponse(DATA/pid/'preview'/(speaker+'.wav'),media_type='audio/wav')
@app.post('/api/projects/{pid}/audio')
def audio(pid:str):
    def work(progress):
        p=load(pid)
        if not p['sections']:raise ValueError('Generate and review a script first.')
        if auth.ONLINE:
            seconds=sum(estimate(c['script'],p['settings']['speed']) for c in p['sections'])
            if seconds>2700:raise ValueError('Split scripts longer than 45 estimated minutes.')
            if owner_usage()+seconds*192000>int(os.environ.get('STUDY_USER_QUOTA_MB','2048'))*1024*1024:raise ValueError('Not enough quota for temporary audio. Delete unused projects.')
        revision=uuid.uuid4().hex;out=DATA/pid/revision
        result=render(p,out,progress)
        if auth.ONLINE:
            shutil.rmtree(out/'chunks',ignore_errors=True)
            for wav in out.glob('*.wav'):wav.unlink()
        p['audio']={**result,'revision':revision};p['audio_stale']=False;save(p);return load(pid)
    return submit(pid,work)
@app.post('/api/projects/{pid}/cover')
async def cover(pid:str,file:UploadFile=File(...)):
    available(pid);p=load(pid);data=await file.read(5*1024*1024+1)
    if len(data)>5*1024*1024:raise HTTPException(413,'Cover maximum is 5 MB')
    ext=Path(file.filename or '').suffix.lower()
    if ext not in ['.jpg','.jpeg','.png']:raise HTTPException(400,'Choose PNG or JPEG')
    path=DATA/pid/('cover'+ext);path.parent.mkdir(exist_ok=True);path.write_bytes(data);p['cover']=str(path);save(p);return {'ok':True}
@app.get('/api/jobs/{jid}')
def job(jid:str):
    with sqlite3.connect(DB) as c:row=c.execute('SELECT owner_id,body FROM generation_jobs WHERE id=?',(jid,)).fetchone()
    if not row or (auth.ONLINE and row[0]!=auth.user_id()):raise HTTPException(404,'Job not found')
    result=json.loads(row[1]);return {k:v for k,v in result.items() if k not in ['owner_id','project_id']}
@app.get('/api/projects/{pid}/files/{revision}/{name}')
def file(pid:str,revision:str,name:str):
    p=load(pid)
    audio=next((a for a in p['audio_history'] if a['revision']==revision),None)
    if audio is None:raise HTTPException(404,'Saved audio not found')
    allowed=audio['files']+[c['file'] for c in audio['chapters']]
    out=DATA/pid/revision
    if name=='bundle.zip':
        dest=out/name
        if not dest.exists():
            with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
                for f in allowed:z.write(out/f,f)
        return FileResponse(dest,filename=p['title'][:80]+'.zip')
    if name not in allowed:raise HTTPException(404)
    return FileResponse(out/name,filename=name)
@app.put('/api/projects/{pid}/audio-version/{revision}')
def audio_version(pid:str,revision:str):
    available(pid);p=load(pid);audio=next((a for a in p['audio_history'] if a['revision']==revision),None)
    if audio is None:raise HTTPException(404,'Saved audio not found')
    p['audio']=audio;p['audio_stale']=True;save(p);return p

@app.get('/api/projects/{pid}/active-job')
def active_job(pid:str):
    load(pid)
    with sqlite3.connect(DB) as c:rows=c.execute('SELECT id,body FROM generation_jobs WHERE project_id=? ORDER BY updated DESC',(pid,)).fetchall()
    return {'job':next((jid for jid,body in rows if json.loads(body)['status'] in ['queued','running']),None)}

@app.delete('/api/projects/{pid}')
def delete_project(pid:str):
    available(pid);load(pid);original=DATA/pid;trash=DATA/('trash-'+uuid.uuid4().hex)
    if original.exists():original.rename(trash)
    try:
        with sqlite3.connect(DB) as c:
            c.execute('DELETE FROM projects WHERE id=?',(pid,));c.execute('DELETE FROM generation_jobs WHERE project_id=?',(pid,))
    except Exception:
        if trash.exists():trash.rename(original)
        raise
    shutil.rmtree(trash,ignore_errors=True)
    for key in [k for k,v in jobs.items() if v.get('project_id')==pid]:jobs.pop(key,None)
    return {'ok':True}

app.mount('/',StaticFiles(directory=ROOT/'app/static',html=True),name='ui')
