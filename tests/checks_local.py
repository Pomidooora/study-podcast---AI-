import sys,os,tempfile,json,time,unittest,wave,math,struct,subprocess,io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
TEMP=tempfile.TemporaryDirectory();os.environ.update(STUDY_MODE='local',STUDY_DATA_DIR=TEMP.name)
from app.main import app,DATA
from app.core import extract,parse_script
from fastapi.testclient import TestClient

def fake_speech(text,path,speaker,settings):
 with wave.open(str(path),'wb') as w:
  w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b''.join(struct.pack('<h',int(4000*math.sin(2*math.pi*440*i/24000))) for i in range(6000)))

class Local(unittest.TestCase):
 def wait(self,c,r):
  self.assertEqual(r.status_code,200,r.text)
  for _ in range(1200):
   j=c.get('/api/jobs/'+r.json()['job']).json()
   if j['status']=='error':self.fail(j['message'])
   if j['status']=='complete':return j['result']
   time.sleep(.03)
  self.fail('job timeout')
 def test_pipeline_export_and_saved_history(self):
  with TestClient(app) as c:
   notes='# Definitions\nPlanning: Setting goals.\n\n# Functions\n1. Planning.\n2. Organizing.\n3. Leading.\n4. Controlling.'
   p=c.post('/api/upload',files={'file':('notes.md',notes.encode(),'text/markdown')}).json();pid=p['id'];self.assertEqual(p['text'],notes)
   settings=p['settings'];settings.update(mode='recall',recall_pause=3)
   c.put(f'/api/projects/{pid}/settings',json=settings)
   p=self.wait(c,c.post(f'/api/projects/{pid}/script'));self.assertIn('There are 4 items.',p['sections'][1]['script'])
   turns=parse_script(p['sections'][0]['script']);self.assertEqual(turns[0]['speaker'],'Host A');self.assertEqual(turns[1],{'pause':3.0})
   with patch('app.audio.speech',fake_speech):p=self.wait(c,c.post(f'/api/projects/{pid}/audio'))
   rev=p['audio']['revision'];out=DATA/pid/rev
   for name in ['episode.mp3','episode.m4a']:
    subprocess.run(['ffmpeg','-v','error','-i',str(out/name),'-f','null','-'],check=True,capture_output=True)
   probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-of','json',str(out/'episode.mp3')]))
   self.assertEqual(probe['format']['tags']['album'],'Study Podcasts')
   for pause in (out/'chunks').glob('*pause.wav'):
    with wave.open(str(pause)) as w:self.assertEqual(set(w.readframes(w.getnframes())),{0})
   body={k:p[k] for k in ['title','course','text']};p=c.put('/api/projects/'+pid,json=body).json();self.assertEqual(len(p['sections']),2);self.assertEqual(p['audio']['revision'],rev)
   p=c.put(f'/api/projects/{pid}/sections/0',json={'title':'Definitions','script':'Host B: Edited definition.'}).json();self.assertEqual(p['audio']['revision'],rev)
   # Old-version cleared pointer: recover completed manifest from disk.
   from app.main import save,load
   p['audio']=None;save(p);self.assertEqual(load(pid)['audio']['revision'],rev)
   url=f'/api/projects/{pid}/files/{rev}/episode.mp3';self.assertEqual(c.get(url,headers={'Range':'bytes=0-20'}).status_code,206)
   self.assertEqual(c.get(f'/api/projects/{pid}/files/{rev}/bundle.zip').status_code,200)
 def test_extraction_and_invalid_scripts(self):
  from pypdf import PdfWriter
  writer=PdfWriter();writer.add_blank_page(612,792);b=io.BytesIO();writer.write(b);self.assertTrue(extract('scan.pdf',b.getvalue())['warnings'])
  self.assertEqual(extract('notes.txt',b'One paragraph.\n\nSecond paragraph.')['text'],'One paragraph.\n\nSecond paragraph.')
  with self.assertRaises(ValueError):parse_script('unmarked text')
  with self.assertRaises(ValueError):parse_script('[Pause: 90]')
if __name__=='__main__':unittest.main(verbosity=2)
