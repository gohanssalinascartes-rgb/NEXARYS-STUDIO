"""CPU planning and private audio assembly. No external paid API."""
import os,json,uuid,pathlib,subprocess,math
import production as prod
ROOT=prod.ROOT
def planning_request(prompt,seconds,episode=0,scope=None):
 from schemas import GenerationRequest
 payload={'mode':'video','prompt':prompt,'seconds':seconds,'episode':episode}
 if scope is not None: payload['scope']=scope
 return GenerationRequest.from_dict(payload)

def shot_response_schema():
 def obj(props):
  return {'type':'object','properties':props,'required':list(props),'additionalProperties':False}
 def arr(item):
  return {'type':'array','items':item}
 string={'type':'string'}
 boolean={'type':'boolean'}
 state=obj({'status':{'type':'string','enum':['unknown','proposed']},'characters':{'type':'object'},'location':{'type':['string','null']},'inventory':{'type':'object'},'knowledge':{'type':'object'}})
 shot=obj({'visual':string,'dialogue':arr(obj({'speaker':string,'text':string})),'actors':arr(obj({'id':string,'mode':{'type':'string','enum':['present','memory','chronicle','narration']}})),'events':arr(string),'sound_effects':arr({'type':'string','enum':['wind','fire','magic','impact']}),'music':boolean,'lip_sync':boolean,'visible_speaker':string,'reveals_parentage':boolean,'state_in':state,'state_out':state})
 shot['properties']['combat']=obj({'type':{'type':'string','enum':['sword','magic','mixed']},'action':string,'reaction':string,'cost':string,'consequence':string})
 return obj({'shots':arr(shot)})

class LocalServer:
 def create_chat_completion(self, **payload):
  from urllib.request import Request,urlopen
  payload['max_tokens']=min(payload.get('max_tokens',1200),1200)
  payload['response_format']={'type':'json_object','schema':shot_response_schema()}
  req=Request('http://127.0.0.1:8080/v1/chat/completions',data=json.dumps(payload).encode('utf-8'),headers={'Content-Type':'application/json'})
  with urlopen(req,timeout=900) as response:
   return json.load(response)

def planner(prompt,seconds,episode=0,scope=None):
 from schemas import frame_spans,validate_shot,validate_plan
 from project_config import episode_info,load_config,pending_decisions
 request=planning_request(prompt,seconds,episode,scope)
 seconds=request.seconds;episode=request.episode
 if episode:
  ep=episode_info(episode)
  prompt=ep['prompt']+'\nInstrucciones adicionales compatibles: '+request.prompt
 else: prompt=request.prompt
 config=load_config();fps=config['master']['fps']
 spans=frame_spans(seconds,fps)
 model=os.environ.get('NEXARYS_GGUF')
 local_server=os.environ.get('NEXARYS_LOCAL_SERVER')=='1'
 if local_server:
  llm=LocalServer()
 else:
  if not model or not pathlib.Path(model).is_file(): raise RuntimeError('Configurar NEXARYS_GGUF con modelo local GGUF')
  from llama_cpp import Llama
  llm=Llama(model_path=model,n_ctx=8192,n_threads=max(1,(os.cpu_count() or 2)-1),n_gpu_layers=0,verbose=False)
 shots=[];count=len(spans)
 batch_size=1 if local_server else 8
 for start in range(0,count,batch_size):
  n=min(batch_size,count-start)
  msg=f"""NEXARYS. Crea exactamente {n} planos consecutivos, de índice {start} a {start+n-1}, de una historia de {count} planos. Prompt: {prompt}
Alcance {request.scope}; duración solicitada {seconds} segundos, sin ampliarla al episodio entero. Perfil técnico {config['master']}.
Continuidad previa (solo contexto local, no reconocimiento visual): {json.dumps(shots[-2:],ensure_ascii=False)}
Intervalos obligatorios (inicio,duración en fotogramas): {spans[start:start+n]}
Devuelve JSON objeto con shots: lista de objetos con visual (UNA CADENA DE TEXTO, no objeto ni lista, que describa acción, cámara, iluminación y estilo), dialogue (lista de objetos speaker,text). Identificadores oficiales VOC-001 Kaeryn, VOC-002 pareja, VOC-003 Maeryn. Otros personajes identificados por nombre. Diálogo breve acorde a cada intervalo, usar perfiles vocales sintéticos originales, sin referencias humanas. Añade sound_effects lista de wind/fire/magic/impact, music booleano (sin música prólogo), lip_sync booleano solo un hablante visible y visible_speaker ID. Añade actors (id, mode: present/memory/chronicle/narration; declarar también cada hablante), events lista ORDENADA (maeryn_death episodio 3, mutual_love episodio 10, rhaiven_poisoned ANTES de kaeryn_conscious_magic episodio 12; prohibidos romantic_confession y formal_relationship), reveals_parentage booleano y combat (type sword/magic/mixed,action,reaction,cost,consequence) si hay pelea. Añade state_in y state_out objetos con status proposed o unknown, characters, location, inventory, knowledge; no inventes estados aprobados. Episodio {episode}. Respeta muerte de Maeryn y continuidad. Las decisiones creativas pendientes no se consideran aprobadas: {json.dumps(pending_decisions(),ensure_ascii=False)}"""
  if local_server:
   msg+='\nUsa listas JSON explícitas incluso vacías: events=[], dialogue=[], actors=[], sound_effects=[]. Si no hay hablante visible, visible_speaker es una cadena vacía y lip_sync es false. Estados desconocidos: status unknown, characters {}, location null, inventory {}, knowledge {}.'
  result=llm.create_chat_completion(messages=[{'role':'user','content':msg}],response_format={'type':'json_object'},max_tokens=6000,temperature=.3)
  raw=json.loads(result['choices'][0]['message']['content'])
  batch=raw.get('shots') if isinstance(raw,dict) else None
  if not isinstance(batch,list) or len(batch)!=n: raise ValueError('Plan incompleto: reintentar')
  for offset,s in enumerate(batch):
   if isinstance(s,dict) and isinstance(s.get('visual'),dict):
    s['visual']='; '.join(f'{k}: {v}' for k,v in s['visual'].items() if isinstance(v,str) and v.strip())
   validate_shot(s)
   index=start+offset;begin,length=spans[index]
   s.update(id=f'shot-{index:05d}',start_frame=begin,duration_frames=length)
  shots.extend(batch)
 if episode:
  from continuity import validate
  errors=validate(episode,shots,strict=True,require_milestones=request.scope=='episode')
  if errors: raise ValueError('; '.join(errors))
 plan={'schema_version':1,'shots':shots,'target_seconds':seconds,'fps':fps,
       'episode':episode,'scope':request.scope,'status':'proposed',
       'pending_decisions':pending_decisions(),
       'sequences':[{'id':f'seq-{i//24:03d}','shot_ids':[s['id'] for s in shots[i:i+24]]} for i in range(0,count,24)]}
 return validate_plan(plan)
VOICE_PROFILES={
 'VOC-001':'Young adult male, warm clear tenor, expressive and determined',
 'VOC-002':'Young adult male, warm mellow midrange, affectionate and protective',
 'VOC-003':'Adult female, elegant firm lower register',
 'Kaeryn':'Young adult male, warm clear tenor, expressive and determined',
 'Elytra':'Young adult female, gentle mysterious luminous voice',
 'Abuela':'Elderly female, warm wise storyteller, natural pauses',
 'Maeryn':'Adult female, elegant firm lower register',
}
def register_voice(voice_id,audio,transcript,consent):
 raise ValueError('NEXARYS: referencias humanas y clonación deshabilitadas')
def speak(speaker,text,clone,design):
 if not text.strip(): raise ValueError('Diálogo vacío')
 profile=VOICE_PROFILES.get(speaker)
 path=ROOT/'synthetic'/(uuid.uuid5(uuid.NAMESPACE_URL,speaker).hex+'.json')
 if path.exists():
  d=json.loads(path.read_text(encoding='utf-8'))
  if d.get('origin')=='original_design': profile=d['instruction']
 if not profile: raise ValueError('Registrar perfil original para '+speaker)
 return design(text,profile+'. Natural Latin American Spanish, expressive acting, contextual emotion, natural pauses and pitch variation; no imitation of real people.')
def register_synthetic(speaker,transcript,instruction,design):
 if not speaker.strip() or not instruction.strip(): raise ValueError('Identidad y descripción requeridas')
 audio=design(transcript,instruction)
 folder=ROOT/'synthetic';folder.mkdir(exist_ok=True)
 path=folder/(uuid.uuid5(uuid.NAMESPACE_URL,speaker).hex+'.json')
 path.write_text(json.dumps({'origin':'original_design','instruction':instruction,'preview':import_track(audio)},ensure_ascii=False),encoding='utf-8')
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
