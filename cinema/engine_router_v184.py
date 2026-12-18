"""Explicit engine selection; automatic mode avoids heavy models on T4."""
import gc
def render(d,status):
 import torch
 import preview_local_v184 as fast_preview
 engine=d.get('engine','auto')
 free=torch.cuda.mem_get_info()[0]/1024**3
 status['free_vram_gib']=round(free,2)
 if engine=='auto': engine='ltx' if free>=22 else 'animatelcm'
 if engine not in ('ltx','wan','animatelcm'): raise ValueError('Motor desconocido')
 status['engine']=engine
 if engine=='animatelcm': return fast_preview.render(d,status)
 fast_preview.release()
 try:
  if engine=='ltx':
   import subprocess,sys
   subprocess.run([sys.executable,'-m','pip','install','diffusers==0.35.2','transformers==4.56.2','accelerate==1.10.1','sentencepiece','imageio[ffmpeg]'],check=True,timeout=900)
   import ltx_preview
   return ltx_preview.render(d,status)
  import wan_preview
  return wan_preview.render(d,status)
 except (torch.cuda.OutOfMemoryError,MemoryError):
  status['stage']='Memoria insuficiente; cambiando a AnimateLCM'
 # Outside exception scope, release traceback references before retry.
 gc.collect();torch.cuda.empty_cache()
 status['engine']='animatelcm'
 return fast_preview.render(d,status)
