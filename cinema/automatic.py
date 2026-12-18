"""Persistent single-worker audiovisual orchestration."""
import json, pathlib, uuid, shutil, subprocess, threading, time
import production as prod
import pipeline as pipe
LOCK=threading.Lock()
def write(path,data):
 tmp=path.with_suffix('.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2))
 tmp.replace(path)
def folder(j):
 if len(j)!=32 or any(c not in '0123456789abcdef' for c in j): raise ValueError('ID inválido')
 return prod.ROOT/'automatic'/j
def status(j):
 return json.loads((folder(j)/'state.json').read_text())
def create(prompt,seconds,episode,profile):
 j=uuid.uuid4().hex
 d=folder(j);d.mkdir(parents=True)
 write(d/'state.json',{'id':j,'prompt':prompt,'seconds':int(seconds),'episode':int(episode),'profile':profile,'state':'ready','done':0,'total':0})
 return j
def cmd(args):
 subprocess.run(['ffmpeg','-nostdin','-y','-v','error']+args,check=True,capture_output=True)
def valid(path, audio=False):
 if not path.exists(): return False
 try:
  types={s['codec_type'] for s in prod.probe(path)['streams']}
  return 'video' in types and (not audio or 'audio' in types)
 except Exception: return False
def render(j,planner,anime,clone,design):
 if not LOCK.acquire(False): raise RuntimeError('Otro trabajo activo')
 d=folder(j)
 try:
  s=status(j);s.update(state='running',error='');write(d/'state.json',s)
  planpath=d/'plan.json'
  if not planpath.exists(): write(planpath,planner(s['prompt'],s['seconds'],s['episode']))
  plan=json.loads(planpath.read_text());shots=plan['shots'];s['total']=len(shots);write(d/'state.json',s)
  # Check all voices before spending GPU time.
  for shot in shots:
   for line in shot['dialogue']:
    speaker=line['speaker']
    if not (prod.ROOT/(speaker+'.json')).exists() and speaker in ('VOC-001','VOC-002','VOC-003'): raise ValueError('Falta referencia autorizada '+speaker)
    if speaker not in ('VOC-001','VOC-002','VOC-003') and not (prod.ROOT/'synthetic'/ (uuid.uuid5(uuid.NAMESPACE_URL,speaker).hex+'.json')).exists(): raise ValueError('Falta perfil sintético '+speaker)
  for i,shot in enumerate(shots):
   if (d/'pause').exists():
    (d/'pause').unlink();s['state']='paused';write(d/'state.json',s);return s,None
   final=d/f'{i:05d}.mp4'
   if not valid(final,True):
    raw=d/f'{i:05d}-raw.mp4'
    if not valid(raw): shutil.copyfile(anime(shot['visual'],42+i,s['profile']),raw)
    length=min(81/16,plan['target_seconds']-i*81/16)
    tracks=[];cursor=0
    for k,line in enumerate(shot['dialogue']):
     wav=d/f'{i:05d}-{k}.wav'
     if not wav.exists():
      src=pipe.speak(line['speaker'],line['text'],clone,design)
      shutil.copyfile(src,wav)
     dur=float(prod.probe(wav)['format']['duration'])
     tracks.append({'path':str(wav),'start':cursor,'duration':dur,'gain':1})
     cursor+=dur+.12
    if tracks and cursor-.12>length: raise ValueError(f'Plano {i}: diálogo excede duración; editar plan y reintentar')
    from soundscape import generate
    for k,kind in enumerate(shot.get('sound_effects',[])):
     if kind not in ('wind','fire','magic','impact'): raise ValueError('Efecto no admitido')
     tracks.append({'path':generate(kind,length,42+i+k),'start':0,'duration':length,'gain':.18})
    if shot.get('music') is True and not (s['episode']==1 and i*81/16<170):
     tracks.append({'path':generate('music',length,42+i),'start':0,'duration':length,'gain':.12})
    # Only one visible speaker; never lip-sync narration or multiple faces blindly.
    video=raw
    if shot.get('lip_sync') is True:
     if len(shot['dialogue'])!=1 or shot.get('visible_speaker')!=shot['dialogue'][0]['speaker']: raise ValueError('Lip sync requiere un hablante visible')
     video=pathlib.Path(pipe.lipsync(str(raw),tracks[0]['path']))
    mixed=pipe.mix(str(video),tracks) if tracks else str(video)
    tmp=final.with_suffix('.tmp.mp4')
    args=['-i',mixed]
    hasaudio=any(x['codec_type']=='audio' for x in prod.probe(mixed)['streams'])
    if not hasaudio: args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
    args+=['-map','0:v:0','-map','0:a:0' if hasaudio else '1:a:0','-vf','scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,fps=24','-af','apad','-t',str(length),'-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','2',str(tmp)]
    cmd(args)
    if not valid(tmp,True): raise ValueError('Segmento audiovisual inválido')
    tmp.replace(final)
   s['done']=i+1;write(d/'state.json',s)
  listing=d/'concat.txt';listing.write_text(''.join(f"file '{i:05d}.mp4'\n" for i in range(len(shots))))
  out=d/'final.mp4';tmp=d/'final.tmp.mp4'
  cmd(['-f','concat','-safe','1','-i',str(listing),'-c','copy',str(tmp)])
  if not valid(tmp,True): raise ValueError('Exportación inválida')
  tmp.replace(out);s['state']='complete';write(d/'state.json',s);return s,str(out)
 except Exception as e:
  s=status(j);s.update(state='failed',error=str(e));write(d/'state.json',s);return s,None
 finally: LOCK.release()
def pause(j):
 (folder(j)/'pause').touch()
 return 'Pausa solicitada entre planos'
