"""Loopback-only browser fixture. Generates a PCM tone, not real speech."""
import sys,os,tempfile,wave,math,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
folder=tempfile.TemporaryDirectory()
os.environ.update(STUDY_MODE='online',STUDY_PUBLIC_URL='http://127.0.0.1:8877',STUDY_ALLOW_HTTP='1',STUDY_DATA_DIR=folder.name,STUDY_ENABLE_API='0',STUDY_ENABLE_OLLAMA='0')
from app import auth,audio
from app.main import app
for username in ['alice','bobby']:auth.create_user(username,'browser-test-password-123')
def tone(text,path,speaker,settings):
 with wave.open(str(path),'wb') as w:
  w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b''.join(struct.pack('<h',int(4000*math.sin(2*math.pi*440*i/24000))) for i in range(12000)))
audio.speech=tone
if __name__=='__main__':
 import uvicorn
 uvicorn.run(app,host='127.0.0.1',port=8877,access_log=False)
