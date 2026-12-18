"""CPU planning and private audio assembly. No external paid API."""
import os,json,uuid,pathlib,subprocess,math
import production as prod
ROOT=prod.ROOT
def planner(prompt,seconds,episode=0):
 seconds=int(seconds)
 episode=int(episode)
 if not 0<=episode<=15: raise ValueError('Episodio inválido')
 if episode:
  season=json.loads(pathlib.Path(__file__).with_name('season01.json').read_text())
  ep=season['episodes'][episode-1]
  prompt=ep['prompt']+'\nInstrucciones adicionales compatibles: '+prompt
  seconds=ep['duration']*60
 if not 5<=seconds<=2700: raise ValueError('Duración 5–2700 s')
 model=os.environ.get('NEXARYS_GGUF')
 if not model or not pathlib.Path(model).is_file(): raise RuntimeError('Configurar NEXARYS_GGUF con modelo local GGUF')
 from llama_cpp import Llama
 llm=Llama(model_path=model,n_ctx=8192,n_threads=max(1,(os.cpu_count() or 2)-1),n_gpu_layers=0,verbose=False)
 shots=[]
 count=math.ceil(seconds/(81/16))
 for start in range(0,count,8):
  n=min(8,count-start)
  msg=f"""NEXARYS. Crea exactamente {n} planos consecutivos, de índice {start} a {start+n-1}, de una historia de {count} planos. Prompt: {prompt}
Continuidad previa: {json.dumps(shots[-2:],ensure_ascii=False)}
Devuelve JSON objeto con shots: lista de objetos con visual (acción, cámara, iluminación, estilo), dialogue (lista de objetos speaker,text). Identificadores oficiales VOC-001 Kaeryn, VOC-002 pareja, VOC-003 Maeryn. Otros personajes identificados por nombre. Diálogo breve para 5 segundos, no inventar voces autorizadas. Añade sound_effects lista de wind/fire/magic/impact, music booleano (sin música prólogo), lip_sync booleano solo un hablante visible y visible_speaker ID. Añade actors (id, mode: present/memory/chronicle/narration), events (lista: maeryn_death episodio 3, mutual_love episodio 10, rhaiven_poisoned y luego kaeryn_conscious_magic episodio 12; prohibidos romantic_confession y formal_relationship), reveals_parentage booleano y combat (type sword/magic/mixed,action,reaction,cost,consequence) si hay pelea. Episodio {episode}. Respeta muerte de Maeryn y continuidad."""
  result=llm.create_chat_completion(messages=[{'role':'user','content':msg}],response_format={'type':'json_object'},max_tokens=3500,temperature=.3)
  batch=json.loads(result['choices'][0]['message']['content'])['shots']
  if len(batch)!=n: raise ValueError('Plan incompleto: reintentar')
  for s in batch:
   if not isinstance(s.get('visual'),str) or not isinstance(s.get('dialogue'),list): raise ValueError('Plano inválido')
   for d in s['dialogue']:
    if not isinstance(d.get('speaker'),str) or not isinstance(d.get('text'),str): raise ValueError('Diálogo inválido')
  shots.extend(batch)
 if episode:
  from continuity import validate
  errors=validate(int(episode),shots)
  if errors: raise ValueError('; '.join(errors))
 return {'shots':shots,'target_seconds':seconds}
def register_voice(voice_id,audio,transcript,consent):
 if not consent or not transcript.strip() or not audio: raise ValueError('Autorización, audio y transcripción obligatorios')
 if voice_id not in ('VOC-001','VOC-002','VOC-003'): raise ValueError('Identidad no admitida')
 clean=prod.clean(audio)
 path=ROOT/(voice_id+'.json')
 path.write_text(json.dumps({'audio':clean,'transcript':transcript,'consent':True},ensure_ascii=False))
 return voice_id
def speak(speaker,text,clone,design):
 if speaker in ('VOC-001','VOC-002','VOC-003'):
  path=ROOT/(speaker+'.json')
  if not path.exists(): raise ValueError('Falta referencia privada '+speaker)
  d=json.loads(path.read_text())
  return clone(d['audio'],d['transcript'],text,d['consent'])
 path=ROOT/'synthetic'/(uuid.uuid5(uuid.NAMESPACE_URL,speaker).hex+'.json')
 if not path.exists(): raise ValueError('Falta perfil sintético '+speaker)
 d=json.loads(path.read_text())
 return clone(d['audio'],d['transcript'],text,True)
def register_synthetic(speaker,transcript,instruction,design):
 if not speaker.strip() or speaker in ('VOC-001','VOC-002','VOC-003'): raise ValueError('Identidad reservada')
 audio=design(transcript,instruction)
 dest=import_track(audio)
 folder=ROOT/'synthetic';folder.mkdir(exist_ok=True)
 path=folder/(uuid.uuid5(uuid.NAMESPACE_URL,speaker).hex+'.json')
 path.write_text(json.dumps({'audio':dest,'transcript':transcript,'instruction':instruction},ensure_ascii=False))
 return speaker
def mix(video,tracks):
 if not video: raise ValueError('Video requerido')
 tracks=json.loads(tracks) if isinstance(tracks,str) else tracks
 duration=float(prod.probe(video)['format']['duration'])
 args=['ffmpeg','-nostdin','-y','-i',video]
 filters=[]; labels=[]
 for t in tracks:
  if t.get('muted'): continue
  path=str(t['path'])
  if not pathlib.Path(path).resolve().is_relative_to(ROOT): raise ValueError('Pista fuera del almacenamiento privado')
  start=float(t.get('start',0)); offset=float(t.get('offset',0)); length=float(t.get('duration',duration)); gain=float(t.get('gain',1))
  if min(start,offset,gain)<0 or length<=0 or gain>4: raise ValueError('Parámetros de pista inválidos')
  i=len(labels)+1; args+=['-i',path]
  label=f'a{i}'; labels.append('['+label+']')
  filters.append(f'[{i}:a]atrim=start={offset}:duration={length},asetpts=PTS-STARTPTS,volume={gain},adelay={int(start*1000)}:all=1[{label}]')
 out=str(ROOT/(uuid.uuid4().hex+'.mp4'))
 if labels:
  filters.append(''.join(labels)+f'amix=inputs={len(labels)}:normalize=0,alimiter=limit=0.95,apad[a]')
  args+=['-filter_complex',';'.join(filters),'-map','0:v:0','-map','[a]','-c:a','aac']
 else: args+=['-map','0:v:0']
 subprocess.run(args+['-c:v','copy','-t',str(duration),out],check=True,capture_output=True)
 return out
def import_track(audio):
 if not audio: raise ValueError('Audio requerido')
 import shutil
 path=ROOT/(uuid.uuid4().hex+pathlib.Path(audio).suffix)
 shutil.copyfile(audio,path)
 return str(path)
def lipsync(video,audio):
 repo=os.environ.get('NEXARYS_WAV2LIP_DIR'); checkpoint=os.environ.get('NEXARYS_WAV2LIP_CHECKPOINT')
 if not repo or not checkpoint: raise RuntimeError('Wav2Lip no instalado; comprobar licencia y compatibilidad anime')
 out=str(ROOT/(uuid.uuid4().hex+'.mp4'))
 python=os.environ.get('NEXARYS_WAV2LIP_PYTHON','python')
 subprocess.run([python,str(pathlib.Path(repo).resolve()/'inference.py'),'--checkpoint_path',str(pathlib.Path(checkpoint).resolve()),'--face',str(pathlib.Path(video).resolve()),'--audio',str(pathlib.Path(audio).resolve()),'--outfile',out],cwd=repo,check=True,capture_output=True)
 prod.probe(out)
 return out
