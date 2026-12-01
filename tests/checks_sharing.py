import sys,unittest,tempfile,subprocess,os,socket,time,urllib.request,signal,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from share import validate_url,extract_url,free_port,stop
ROOT=Path(__file__).resolve().parent.parent
class Sharing(unittest.TestCase):
 def test_url_parser(self):
  self.assertEqual(extract_url('| https://one-two-three-four.trycloudflare.com |'),'https://one-two-three-four.trycloudflare.com')
  self.assertIsNone(extract_url('https://api.trycloudflare.com/tunnel'))
  for value in ['http://example.com','https://user:password@example.com','https://example.com/path']:
   with self.assertRaises(ValueError):validate_url(value)
 def test_start_and_stop_no_public_tunnel(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);shutil.copytree(ROOT/'app',root/'app',ignore=shutil.ignore_patterns('__pycache__'));shutil.copy(ROOT/'share.py',root/'share.py')
   env=os.environ.copy();env.update(STUDY_MODE='local',STUDY_DATA_DIR=str(root/'data-online'),STUDY_ENABLE_API='1')
   seeded=subprocess.run([sys.executable,'-c',"from app.auth import create_user;create_user('tester','launcher-test-password-123')"],cwd=root,env=env,capture_output=True,text=True);self.assertEqual(seeded.returncode,0,seeded.stderr)
   with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
   process=subprocess.Popen([sys.executable,'share.py','start','--url','https://unit.example','--port',str(port)],cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
   try:
    process.stdin.write('y\n');process.stdin.flush();opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));ready=False
    for _ in range(150):
     try:
      r=urllib.request.Request(f'http://127.0.0.1:{port}/api/auth/me',headers={'Host':'unit.example'})
      with opener.open(r,timeout=.4) as reply:body=json.load(reply);ready=True
      if ready:break
     except OSError:pass
     time.sleep(.1)
    self.assertTrue(ready);self.assertFalse(body['api_enabled']);self.assertIsNone(body['user'])
    time.sleep(.5);process.send_signal(signal.SIGINT);stdout=process.communicate(timeout=20)[0];self.assertEqual(process.returncode,0,stdout);self.assertIn('Website URL:',stdout);free_port(port)
   finally:stop(process)
if __name__=='__main__':unittest.main(verbosity=2)
