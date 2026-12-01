import os,re,shutil,subprocess,wave,json,hashlib
from pathlib import Path
from .core import parse_script,DEFAULT_PRONUNCIATIONS
ROOT=Path(__file__).resolve().parent.parent

def run(args):
    p=subprocess.run([str(a) for a in args],capture_output=True,text=True,timeout=600)
    if p.returncode:raise RuntimeError((p.stderr or p.stdout)[-2500:])
    return p.stdout

def espeak():
    exe=shutil.which('espeak-ng') or shutil.which('espeak')
    env=os.environ.copy()
    if not exe:
        base=ROOT/'vendor/espeak/usr'; exe=str(base/'bin/espeak-ng')
        env['LD_LIBRARY_PATH']=str(base/'lib/x86_64-linux-gnu')
        env['ESPEAK_DATA_PATH']=str(base/'lib/x86_64-linux-gnu/espeak-ng-data')
    if not Path(exe).exists():raise ValueError('Install eSpeak NG for baseline speech, or install and configure Kokoro. See README.')
    return exe,env

def silence(path,seconds):
    with wave.open(str(path),'wb') as w:w.setparams((1,2,24000,0,'NONE','not compressed'));w.writeframes(b'\0\0'*round(24000*seconds))

def pronounce(text,dictionary):
    if not dictionary:return text
    pattern=r'(?<!\w)('+ '|'.join(re.escape(k) for k in sorted(dictionary,key=len,reverse=True) if k)+r')(?!\w)'
    return re.sub(pattern,lambda m:dictionary[m[0]],text)

_PIPELINES={}
def speech(text,path,speaker,settings):
    text=pronounce(text,settings.get('pronunciations',DEFAULT_PRONUNCIATIONS));speed=float(settings.get('speed',1))
    if settings.get('engine','espeak')=='kokoro':
        if not settings.get('kokoro_ready'):raise ValueError('Before Kokoro: read the download notice, install dependencies and prefetch models. Then enable the readiness checkbox.')
        import numpy as np
        import soundfile as sf
        voice=settings.get('voice_a','af_heart') if speaker in ['Host A','Teacher'] else settings.get('voice_b','am_michael')
        models=Path(os.environ.get('STUDY_MODEL_DIR',ROOT/'models'));model=models/'kokoro-v1.0.onnx'; voices=models/'voices-v1.0.bin'
        if not re.search(r'[\u3400-\u9fff]',text):
            from kokoro_onnx import Kokoro
            import onnxruntime as ort
            if not model.exists() or not voices.exists():raise ValueError('Kokoro model files are missing. Run python setup_kokoro.py after reviewing its size notice.')
            if 'onnx' not in _PIPELINES:
                options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
                if hasattr(Kokoro,'from_session'):
                    session=ort.InferenceSession(str(model),sess_options=options,providers=['CPUExecutionProvider'])
                    _PIPELINES['onnx']=Kokoro.from_session(session,str(voices))
                else:_PIPELINES['onnx']=Kokoro(str(model),str(voices))
            engine=_PIPELINES['onnx']
            # Bound chunks below the model phoneme limit; never allow backend silent truncation.
            words=text.split();pieces=[' '.join(words[i:i+35]) for i in range(0,len(words),35)]
            parts=[]
            for piece in pieces:
                phonemes=engine.tokenizer.phonemize(piece,lang='en-us')
                if len(phonemes)>480:raise ValueError('A technical sentence exceeds Kokoro phoneme capacity. Split it into shorter sentences in the editor.')
                audio,sr=engine.create(phonemes,voice=voice,speed=speed,is_phonemes=True,trim=False);parts.append(audio)
            sf.write(str(path),np.concatenate(parts),24000)
        else:
            # Mandarin is an explicitly installed extra; no implicit model downloads.
            os.environ['HF_HUB_OFFLINE']='1'
            from kokoro import KPipeline
            if 'z' not in _PIPELINES:_PIPELINES['z']=KPipeline(lang_code='z')
            parts=[np.asarray(a) for _,_,a in _PIPELINES['z'](text,voice='zf_xiaobei',speed=speed) if a is not None]
            if not parts:raise ValueError('Kokoro returned no Mandarin speech. See bilingual setup in README.')
            sf.write(str(path),np.concatenate(parts),24000)
    else:
        if re.search(r'[\u3400-\u9fff]',text):raise ValueError('Chinese speech needs Kokoro Mandarin dependencies and voice. eSpeak baseline is English only.')
        exe,env=espeak();voice='en-us' if speaker in ['Host A','Teacher'] else 'en-gb'
        proc=subprocess.run([exe,'-v',voice,'-s',str(round(155*speed)),'-w',str(path),'--stdin'],input=text,text=True,capture_output=True,env=env,timeout=180)
        if proc.returncode:raise RuntimeError(proc.stderr)
    # Standard PCM for concatenation; small fades avoid hard discontinuities without trimming words.
    fixed=path.with_suffix('.fixed.wav')
    run(['ffmpeg','-v','error','-y','-i',path,'-ar','24000','-ac','1','-af','afade=t=in:d=0.005',fixed]);fixed.replace(path)

def duration(path):
    return float(run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',path]).strip())

def concat(files,out):
    with wave.open(str(out),'wb') as target:
        target.setparams((1,2,24000,0,'NONE','not compressed'))
        for path in files:
            with wave.open(str(path),'rb') as part:
                if part.getparams()[:3]!=(1,2,24000):raise ValueError('Unexpected audio chunk format.')
                target.writeframes(part.readframes(part.getnframes()))

def encode(source,out,title,course,track,chapter,cover=None):
    args=['ffmpeg','-v','error','-y','-i',source]
    if cover:args+=['-i',cover,'-map','0:a','-map','1:v','-c:v','mjpeg','-disposition:v','attached_pic']
    args+=['-af','loudnorm=I=-16:TP=-1.5:LRA=11','-ar','44100','-ac','1']
    args+=['-c:a','libmp3lame','-b:a','128k','-id3v2_version','3'] if out.suffix=='.mp3' else ['-c:a','aac','-b:a','128k','-movflags','+faststart']
    args+=['-metadata','title='+title,'-metadata','artist='+course,'-metadata','album=Study Podcasts','-metadata','track='+str(track),'-metadata','comment=Chapter: '+chapter,out]
    run(args)

def render(project,out,progress=lambda a,b:None):
    if not shutil.which('ffmpeg'):raise ValueError('FFmpeg is missing; install it and restart.')
    out.mkdir(parents=True,exist_ok=True);chunks=out/'chunks';chunks.mkdir(exist_ok=True)
    settings=project['settings']; chapters=project['sections']; manifest=[]; masters=[];timeline=[];offset=0
    total=sum(len(parse_script(c['script'])) for c in chapters);done=0
    cover=project.get('cover')
    for index,c in enumerate(chapters,1):
        paths=[];turns=parse_script(c['script'])
        for ti,t in enumerate(turns):
            if 'pause' in t:
                path=chunks/f'{index}_{ti}_pause.wav';silence(path,t['pause']);paths.append(path);timeline.append({'chapter':index,'start':offset,'pause':t['pause']});offset+=t['pause']
            else:
                sentences=re.split(r'(?<=[.!?。！？])\s+|(?<=[。！？])',t['text'])
                timeline.append({'chapter':index,'start':offset,'speaker':t['speaker'],'text':t['text']})
                for si,sentence in enumerate(sentences):
                    if not sentence.strip():continue
                    digest=hashlib.sha256(json.dumps([sentence,t['speaker'],settings],sort_keys=True).encode()).hexdigest()[:24]
                    path=chunks/(digest+'.wav')
                    if not path.exists():speech(sentence,path,t['speaker'],settings)
                    paths.append(path);offset+=duration(path)
                # No added gap when an explicit recall pause follows: silence duration stays exact.
                if ti+1>=len(turns) or 'pause' not in turns[ti+1]:
                    path=chunks/'gap.wav'
                    if not path.exists():silence(path,.4)
                    paths.append(path);offset+=.4
            done+=1;progress(done/total*.85,f'Chapter {index}/{len(chapters)}, turn {done}/{total}')
        master=out/f'{index:02d}.wav';concat(paths,master);masters.append(master)
        filename=f'chapter-{index:02d}.mp3';encode(master,out/filename,c['title'],project['course'],index,c['title'],cover)
        manifest.append({'title':c['title'],'file':filename,'duration':duration(out/filename)})
    combined=out/'episode.wav';concat(masters,combined)
    progress(.9,'Normalizing and encoding full episode')
    encode(combined,out/'episode.mp3',project['title'],project['course'],1,'Full episode',cover)
    warnings=[]
    try:encode(combined,out/'episode.m4a',project['title'],project['course'],1,'Full episode',cover)
    except Exception as e:warnings.append('M4A export unavailable: '+str(e))
    transcript='\n\n'.join('## '+c['title']+'\n\n'+c['script'] for c in chapters)
    (out/'transcript.md').write_text('# '+project['title']+'\n\n'+transcript)
    (out/'transcript.txt').write_text(transcript)
    (out/'chapters.m3u').write_text('#EXTM3U\n'+'\n'.join(f'#EXTINF:{round(c["duration"])},{c["title"]}\n{c["file"]}' for c in manifest)+'\n')
    (out/'timeline.json').write_text(json.dumps(timeline,indent=2,ensure_ascii=False))
    result={'chapters':manifest,'duration':duration(out/'episode.mp3'),'warnings':warnings,'files':['episode.mp3']+(['episode.m4a'] if (out/'episode.m4a').exists() else [])+['transcript.md','transcript.txt','chapters.m3u','timeline.json']}
    (out/'manifest.json').write_text(json.dumps(result,indent=2));progress(1,'Ready to listen and export');return result
