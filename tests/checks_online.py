"""Runs in its own process; uses isolated storage and no real API/model."""
import sys,os,tempfile,json,time,sqlite3,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
TEMP=tempfile.TemporaryDirectory();os.environ.update(STUDY_MODE='online',STUDY_PUBLIC_URL='https://testserver',STUDY_DATA_DIR=TEMP.name,STUDY_ENABLE_API='0',STUDY_ENABLE_OLLAMA='0')
from fastapi.testclient import TestClient
from app import auth
from app.main import app,DATA,DB
H={'X-Study-Client':'1','Origin':'https://testserver'}
class Online(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  auth.create_user('alice','alice-test-password-123');auth.create_user('bobby','bobby-test-password-123')
 def login(self,c,user='alice'):
  r=c.post('/api/auth/login',headers=H,json={'username':user,'password':user+'-test-password-123'});self.assertEqual(r.status_code,200,r.text);return r
 def wait(self,c,r):
  self.assertEqual(r.status_code,200,r.text);jid=r.json()['job']
  for _ in range(200):
   j=c.get('/api/jobs/'+jid).json()
   if j.get('status') in ['complete','error']:return jid,j
   time.sleep(.02)
  self.fail('job did not finish')
 def test_ownership_jobs_and_downloads(self):
  with TestClient(app,base_url='https://testserver') as a,TestClient(app,base_url='https://testserver') as b:
   self.assertEqual(a.get('/api/projects').status_code,401);self.login(a);self.login(b,'bobby')
   p=a.post('/api/projects',headers=H,json={'title':'Private notes','text':'# Definitions\nPlanning: Setting goals.'}).json();pid=p['id']
   self.assertEqual(b.get('/api/projects').json(),[])
   for method,path,body in [('GET','',None),('PUT','',{'title':'stolen','text':'notes','course':'c'}),('POST','/script',None),('DELETE','',None)]:
    r=b.request(method,'/api/projects/'+pid+path,headers=H,json=body) if body else b.request(method,'/api/projects/'+pid+path,headers=H)
    self.assertEqual(r.status_code,404,r.text)
   jid,j=self.wait(a,a.post(f'/api/projects/{pid}/script',headers=H));self.assertEqual(j['status'],'complete',j)
   self.assertEqual(b.get('/api/jobs/'+jid).status_code,404)
   rev='a'*32;out=DATA/pid/rev;out.mkdir(parents=True);(out/'episode.mp3').write_bytes(b'private-audio')
   (out/'manifest.json').write_text(json.dumps({'files':['episode.mp3'],'chapters':[],'duration':1,'warnings':[]}))
   url=f'/api/projects/{pid}/files/{rev}/episode.mp3'
   self.assertEqual(a.get(url).content,b'private-audio');self.assertEqual(b.get(url).status_code,404)
   self.assertEqual(a.get(url,headers={'Range':'bytes=0-2'}).status_code,206)
   self.assertEqual(a.delete('/api/projects/'+pid,headers=H).status_code,200);self.assertFalse(out.exists())
 def test_session_csrf_and_password(self):
  with TestClient(app,base_url='https://testserver') as c:
   r=self.login(c);cookie=r.headers['set-cookie'];self.assertIn('HttpOnly',cookie);self.assertIn('Secure',cookie);self.assertIn('SameSite=lax',cookie)
   self.assertEqual(c.post('/api/projects',json={'text':'notes'}).status_code,403)
   self.assertEqual(c.post('/api/projects',headers={**H,'Origin':'https://evil.example'},json={'text':'notes'}).status_code,403)
   self.assertEqual(c.get('/api/health',headers={'Host':'evil.example'}).status_code,403)
   old=c.cookies.get(auth.COOKIE)
   r=c.post('/api/auth/password',headers=H,json={'current_password':'alice-test-password-123','new_password':'alice-changed-password-456'});self.assertEqual(r.status_code,200,r.text)
   self.assertIsNone(auth.session_user(old))
   c.post('/api/auth/logout',headers=H);self.assertEqual(c.get('/api/projects').status_code,401)
   with auth.connect() as db:db.execute('UPDATE users SET password=? WHERE username=?',(auth.hash_password('alice-test-password-123'),'alice'))
 def test_disabled_api_and_legacy_isolation(self):
  with TestClient(app,base_url='https://testserver') as c:
   self.login(c);p=c.post('/api/projects',headers=H,json={'text':'notes'}).json();settings=p['settings'];settings.update(provider='api',api_consent=True)
   self.assertEqual(c.put(f'/api/projects/{p["id"]}/settings',headers=H,json=settings).status_code,400)
   with sqlite3.connect(DB) as db:db.execute('INSERT INTO projects(id,body,owner_id) VALUES (?,?,NULL)',('f'*32,json.dumps({'id':'f'*32,'title':'Legacy private notes','course':'c'})))
   self.assertEqual(c.get('/api/projects/'+'f'*32).status_code,404)
   self.assertFalse(any(row['id']=='f'*32 for row in c.get('/api/projects').json()))
 def test_rate_limit(self):
  with TestClient(app,base_url='https://testserver') as c:
   for _ in range(8):self.assertEqual(c.post('/api/auth/login',headers=H,json={'username':'nobody','password':'bad'}).status_code,401)
   self.assertEqual(c.post('/api/auth/login',headers=H,json={'username':'nobody','password':'bad'}).status_code,429)
if __name__=='__main__':unittest.main(verbosity=2)
