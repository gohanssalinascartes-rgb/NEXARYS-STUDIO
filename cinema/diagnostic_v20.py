"""Standalone low-resource GPU smoke test. No Gradio, Drive or planner."""
import os,sys,pathlib,subprocess,time,hashlib,gc
os.environ['HF_HOME']='/content/nexarys-v19-cache'
os.environ['HF_HUB_CACHE']='/content/nexarys-v19-cache/hub'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS']='0'
os.environ['HF_HUB_DISABLE_XET']='1'
os.environ.pop('TRANSFORMERS_CACHE',None)
def log(s): print(time.strftime('%H:%M:%S'),s,flush=True)
def main():
 import torch
 assert torch.cuda.is_available(),'GPU no asignada'
 log('GPU: '+torch.cuda.get_device_name(0))
 log('Preparando dependencias; no reinstalar torch')
 subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','diffusers==0.35.2','transformers==4.56.2','accelerate==1.10.1','peft==0.17.1','imageio[ffmpeg]'],check=True,timeout=600)
 from huggingface_hub import hf_hub_download
 from safetensors import safe_open
 from diffusers import AnimateDiffPipeline,MotionAdapter,LCMScheduler
 from diffusers.utils import export_to_video
 cache=pathlib.Path('/content/nexarys-v19-models')
 motion=cache/'motion';base=cache/'sd15'
 def fetch(repo,name,dest):
  log('Archivo: '+name)
  p=hf_hub_download(repo,name,local_dir=str(dest))
  if name.endswith('.safetensors'):
   with safe_open(p,framework='pt',device='cpu') as w:
    if not list(w.keys()): raise RuntimeError('Peso vacío: '+p)
  return p
 for name in ['config.json','diffusion_pytorch_model.safetensors','AnimateLCM_sd15_t2v_lora.safetensors']:
  fetch('wangfuyun/AnimateLCM',name,motion)
 repo='stable-diffusion-v1-5/stable-diffusion-v1-5'
 from huggingface_hub import list_repo_files
 names=set(list_repo_files(repo))
 for name in ['model_index.json','scheduler/scheduler_config.json','tokenizer/vocab.json','tokenizer/merges.txt','tokenizer/tokenizer_config.json','tokenizer/special_tokens_map.json','text_encoder/config.json','unet/config.json','vae/config.json','feature_extractor/preprocessor_config.json']:
  if name in names: fetch(repo,name,base)
 for component,stem in [('text_encoder','model'),('unet','diffusion_pytorch_model'),('vae','diffusion_pytorch_model')]:
  choices=[f'{component}/{stem}.fp16.safetensors',f'{component}/{stem}.safetensors']
  name=next((n for n in choices if n in names),None)
  if not name: raise RuntimeError('No hay pesos safetensors para '+component)
  path=pathlib.Path(fetch(repo,name,base))
  standard=base/choices[1]
  if path!=standard and not standard.exists(): standard.symlink_to(path.name)
 log('Cargando adaptador local')
 adapter=MotionAdapter.from_pretrained(str(motion),torch_dtype=torch.float16,local_files_only=True)
 log('Cargando pipeline FP16')
 pipe=AnimateDiffPipeline.from_pretrained(str(base),motion_adapter=adapter,torch_dtype=torch.float16,local_files_only=True,safety_checker=None,feature_extractor=None)
 pipe.scheduler=LCMScheduler.from_config(pipe.scheduler.config,beta_schedule='linear')
 pipe.load_lora_weights(str(motion),weight_name='AnimateLCM_sd15_t2v_lora.safetensors',adapter_name='lcm',local_files_only=True)
 pipe.set_adapters(['lcm'],[0.8])
 pipe.vae.to(dtype=torch.float32)
 pipe.enable_model_cpu_offload()
 pipe.enable_vae_slicing()
 def step(p,i,t,kw):
  log(f'Inferencia {i+1}/8; VRAM libre {torch.cuda.mem_get_info()[0]/1024**3:.2f} GiB')
  return kw
 prompt=sys.argv[1] if len(sys.argv)>1 else 'sword duel, dynamic motion, sparks'
 key=hashlib.sha256(('v20-30s:'+prompt).encode()).hexdigest()[:16]
 root=pathlib.Path('/content/nexarys-v20-segments')/key
 root.mkdir(parents=True,exist_ok=True)
 parts=[]
 for i in range(15):
  part=root/f'{i:02d}.mp4'
  if not part.exists() or subprocess.run(['ffprobe','-v','error',str(part)],capture_output=True).returncode:
   log(f'Segmento {i+1}/15')
   frames=pipe(prompt='Hand drawn 2D anime, '+prompt,height=288,width=512,num_frames=16,num_inference_steps=8,guidance_scale=1.5,generator=torch.Generator('cpu').manual_seed(42+i),callback_on_step_end=step).frames[0]
   import numpy as np
   arr=np.asarray([np.asarray(frame.convert('RGB'),dtype=np.float32)/255 for frame in frames])
   if not np.isfinite(arr).all(): raise RuntimeError('Fotogramas no finitos')
   dx=float(np.abs(np.diff(arr,axis=2)).mean())
   dy=float(np.abs(np.diff(arr,axis=1)).mean())
   contrast=float(arr.std())
   log(f'QC: contraste={contrast:.3f}, variación espacial={dx:.3f}/{dy:.3f}')
   if contrast<0.015 or (dx>0.20 and dy>0.20):
    export_to_video(frames,'/content/nexarys-v20-rejected.mp4',fps=8)
    raise RuntimeError('QC: posible ruido extremo o imagen plana; detenido antes de continuar')
   tmp=part.with_suffix('.partial.mp4')
   export_to_video(frames,str(tmp),fps=8)
   subprocess.run(['ffprobe','-v','error',str(tmp)],check=True)
   os.replace(tmp,part)
   del frames
   gc.collect()
  if i==0:
   import shutil
   shutil.copyfile(part,'/content/nexarys-v20-first.mp4')
   log('Primer segmento disponible: /content/nexarys-v20-first.mp4')
   if os.environ.get('NEXARYS_FIRST_ONLY')=='1': return
  parts.append(part)
  log(f'Progreso: {i+1}/15 segmentos, {(i+1)*2}/30 segundos')
 manifest=root/'concat.txt'
 manifest.write_text(''.join("file '"+p.name+"'\n" for p in parts))
 out='/content/nexarys-v20-preview.mp4'
 subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','1','-i',str(manifest),'-c','copy',out],check=True)
 subprocess.run(['ffprobe','-v','error','-show_entries','format=duration',out],check=True)
 log('LISTO: '+out)
if __name__=='__main__': main()
