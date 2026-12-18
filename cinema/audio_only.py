"""Audio-only production; no video inference."""
import pathlib, uuid, subprocess
import production as prod
import pipeline as pipe
def hardware():
 import torch,os
 return {'cpu_threads':os.cpu_count(),'gpu_available':torch.cuda.is_available(),'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
def require_gpu():
 info=hardware()
 if not info['gpu_available']: raise RuntimeError('GPU no asignada por proveedor. Seleccionar acelerador GPU y reiniciar sesión.')
 return info
def test(speaker,text,clone,design):
 require_gpu()
 if not text.strip() or len(text)>1200: raise ValueError('Texto de prueba: 1–1200 caracteres')
 return pipe.speak(speaker,text,clone,design)
def full(prompt,seconds,episode,clone,design):
 require_gpu()
 plan=pipe.planner(prompt,int(seconds),int(episode))
 d=prod.ROOT/'audio'/uuid.uuid4().hex;d.mkdir(parents=True)
 clips=[]
 for i,shot in enumerate(plan['shots']):
  for k,line in enumerate(shot['dialogue']):
   src=pipe.speak(line['speaker'],line['text'],clone,design)
   dest=d/f'{i:05d}-{k:03d}.wav'
   subprocess.run(['ffmpeg','-y','-v','error','-i',src,'-ac','1','-ar','24000','-c:a','pcm_s16le',str(dest)],check=True)
   clips.append(dest)
 if not clips: raise ValueError('Plan sin diálogos')
 listing=d/'concat.txt';listing.write_text(''.join("file '"+p.name+"'\n" for p in clips))
 out=d/'dialogues.wav'
 subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','1','-i',str(listing),'-c:a','pcm_s16le',str(out)],check=True)
 return str(out)
