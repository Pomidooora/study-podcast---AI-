"""Explicit free sharing launcher; importing this module opens no public tunnel."""
import argparse,os,sys,shutil,subprocess,time,re,threading,queue,socket,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent

def validate_url(value):
    value=value.rstrip('/');p=urlsplit(value)
    if p.scheme!='https' or not p.hostname or p.path or p.query or p.fragment or p.username or p.password:raise ValueError('Use an HTTPS origin only, e.g. https://computer.example.ts.net')
    return value

def extract_url(line):
    m=re.search(r'https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com(?=[\s/|]|$)',line,re.I)
    return m.group(0).lower() if m else None

def accounts():
    os.environ['STUDY_MODE']='local';os.environ['STUDY_DATA_DIR']=str(ROOT/'data-online')
    from app import auth
    with auth.connect() as c:exists=c.execute('SELECT 1 FROM users LIMIT 1').fetchone()
    if not exists:
        print('First run: create your website account. Password requires 12+ characters.')
        username=input('Username (3–40 lowercase letters/digits): ').strip().lower()
        import getpass
        password=getpass.getpass('Password: ')
        if password!=getpass.getpass('Repeat password: '):raise ValueError('Passwords do not match.')
        auth.create_user(username,password)
    return auth

def users():
    auth=accounts();action=input('Action [create/reset/list]: ').strip().lower()
    if action=='list':
        with auth.connect() as c:
            for row in c.execute('SELECT username FROM users ORDER BY username'):print(row[0])
        return
    if action not in ['create','reset']:raise ValueError('Choose create, reset or list.')
    username=input('Username: ').strip().lower()
    import getpass
    password=getpass.getpass('Password (12+ characters): ')
    if password!=getpass.getpass('Repeat password: '):raise ValueError('Passwords do not match.')
    if action=='create':auth.create_user(username,password)
    else:
        with auth.connect() as c:
            row=c.execute('SELECT id FROM users WHERE username=?',(username,)).fetchone()
            if not row:raise ValueError('User not found.')
            c.execute('UPDATE users SET password=? WHERE id=?',(auth.hash_password(password),row[0]));c.execute('DELETE FROM sessions WHERE user_id=?',(row[0],))
    print('Account saved. Password was not printed.')

def free_port(port):
    with socket.socket() as s:
        s.settimeout(.5)
        if s.connect_ex(('127.0.0.1',port))==0:raise ValueError(f'Port {port} is in use. Close the previous sharing window.')

def tunnel_url(process):
    lines=queue.Queue()
    def read():
        for line in process.stdout:lines.put(line)
        lines.put(None)
    threading.Thread(target=read,daemon=True).start();deadline=time.monotonic()+60;recent=[]
    while time.monotonic()<deadline:
        try:line=lines.get(timeout=.3)
        except queue.Empty:
            if process.poll() is not None:break
            continue
        if line is None:break
        recent=(recent+[line.rstrip()])[-4:];url=extract_url(line)
        if url:
            def drain():
                for _ in iter(lines.get,None):pass
            threading.Thread(target=drain,daemon=True).start();return url
    raise RuntimeError('Tunnel unavailable. Check network/cloudflared configuration.\n'+'\n'.join(recent))

def stop(process):
    if process is None or process.poll() is not None:return
    process.terminate()
    try:process.wait(timeout=8)
    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)

def start(url=None,port=8766):
    if url:url=validate_url(url)
    free_port(port);exe=None
    if not url:
        exe=next((str(ROOT/n) for n in ['cloudflared.exe','cloudflared'] if (ROOT/n).is_file()),None) or shutil.which('cloudflared')
        if not exe:raise ValueError('Put official cloudflared.exe beside share-online.bat, or install cloudflared on PATH.')
    accounts()
    print('This shares the app through account login. Keep this computer on and online.')
    print('Website notes/audio are saved in data-online. Quick Tunnel links change after restart.')
    if input('Start sharing now? [y/N]: ').strip().lower()!='y':print('Sharing not started.');return
    tunnel=None;server=None
    try:
        if not url:
            tunnel=subprocess.Popen([exe,'tunnel','--url',f'http://127.0.0.1:{port}','--no-autoupdate'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1)
            url=tunnel_url(tunnel)
        env=os.environ.copy();env.update(STUDY_MODE='online',STUDY_PUBLIC_URL=url,STUDY_DATA_DIR=str(ROOT/'data-online'),STUDY_ALLOW_HTTP='0',STUDY_ENABLE_API='0')
        env['PATH']=str(ROOT)+os.pathsep+str(ROOT/'bin')+os.pathsep+env.get('PATH','')
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--workers','1','--no-proxy-headers','--no-access-log'],cwd=ROOT,env=env)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));ready=False
        for _ in range(100):
            if server.poll() is not None:raise RuntimeError('Application failed to start; see the error above.')
            try:
                req=urllib.request.Request(f'http://127.0.0.1:{port}/api/health',headers={'Host':urlsplit(url).netloc})
                with opener.open(req,timeout=1) as response:ready=response.status==200
                if ready:break
            except OSError:time.sleep(.2)
        if not ready:raise RuntimeError('Application did not become ready.')
        print('\nWebsite URL: '+url,flush=True)
        print('Create separate visitor accounts with manage-users.bat. Ctrl+C stops sharing.',flush=True)
        while True:
            if server.poll() is not None or (tunnel and tunnel.poll() is not None):raise RuntimeError('App/tunnel stopped; restart sharing.')
            time.sleep(.5)
    except KeyboardInterrupt:print('\nStopping sharing...')
    finally:stop(server);stop(tunnel)

def main():
    parser=argparse.ArgumentParser(description='Share through your own computer. No cloud service is purchased.')
    sub=parser.add_subparsers(dest='command',required=True);p=sub.add_parser('start');p.add_argument('--url',help='Existing HTTPS tunnel/Funnel origin');p.add_argument('--port',type=int,default=8766);sub.add_parser('users');args=parser.parse_args()
    try:
        if args.command=='users':users()
        else:start(args.url,args.port)
    except (ValueError,RuntimeError,OSError) as e:print('Error: '+str(e),file=sys.stderr);raise SystemExit(1)
if __name__=='__main__':main()
