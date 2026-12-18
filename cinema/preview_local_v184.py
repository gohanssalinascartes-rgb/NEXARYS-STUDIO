"""Low-memory animated preview with persistent clip cache."""
import os,pathlib,hashlib,json,subprocess,sys,gc,math
ROOT=pathlib.Path(os.environ.get('NEXARYS_DATA_DIR','production_data')).resolve()/'fast_preview'
_pipe=None
_ready=False
def release():
 global _pipe
 _pipe=None
 gc.collect()
 import torch
 torch.cuda.empty_cache()
def render(d,status):
 status['preview_source']=__file__
 status['preview_revision']='18.4'
 global _pipe,_ready
 import torch
 seconds=int(d['seconds'])
 if not 1<=seconds<=10: raise ValueError('Prueba rápida: 1–10 segundos')
 prompt=str(d['prompt']).strip()
 if not prompt: raise ValueError('Prompt vacío')
 seed=int(d.get('seed',42))
 ROOT.mkdir(parents=True,exist_ok=True)
 key=hashlib.sha256(json.dumps([prompt,seconds,seed,'animated-lcm-v1']).encode()).hexdigest()[:24]
 out=ROOT/(key+'.mp4')
 def valid(p):
  return p.exists() and subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name','-of','csv=p=0',str(p)],capture_output=True).stdout.strip()!=b''
 if valid(out): return str(out)
 if not _ready:
  status['stage']='Instalando dependencias ligeras'
  subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','diffusers==0.35.2','transformers==4.56.2','accelerate==1.10.1','peft==0.17.1','imageio[ffmpeg]'],check=True,timeout=900)
  _ready=True
 from diffusers import AnimateDiffPipeline,MotionAdapter,LCMScheduler
 from diffusers.utils import export_to_video
 if _pipe is None:
  status['stage']='Cargando AnimateLCM y SD 1.5 (FP16)'
  cache='/content/nexarys-model-cache' if pathlib.Path('/content').is_dir() else str(ROOT/'local-model-cache')
  from huggingface_hub import snapshot_download
  from safetensors import safe_open
  def local_snapshot(repo,patterns,folder):
   dest=pathlib.Path(cache)/folder
   status['stage']='Descargando '+repo+' a '+str(dest)
   snapshot_download(repo_id=repo,local_dir=str(dest),allow_patterns=patterns)
   for file in dest.rglob('*.safetensors'):
    if not file.resolve().is_relative_to(dest.resolve()): raise RuntimeError('Peso fuera de caché local: '+str(file))
    try:
     with safe_open(str(file),framework='pt',device='cpu') as w:
      if not list(w.keys()): raise ValueError('Peso vacío')
    except Exception:
     from huggingface_hub import hf_hub_download
     hf_hub_download(repo_id=repo,filename=file.relative_to(dest).as_posix(),local_dir=str(dest),force_download=True)
     with safe_open(str(file),framework='pt',device='cpu') as w:
      if not list(w.keys()): raise ValueError('Peso vacío tras reparación')
   return str(dest)
  motion=local_snapshot('wangfuyun/AnimateLCM',['config.json','diffusion_pytorch_model.safetensors','AnimateLCM_sd15_t2v_lora.safetensors'],'motion')
  status['model_path']=motion
  adapter=MotionAdapter.from_pretrained(motion,torch_dtype=torch.float16,local_files_only=True)
  from diffusers import AutoencoderKL
  from huggingface_hub import hf_hub_download
  from safetensors import safe_open
  model='stable-diffusion-v1-5/stable-diffusion-v1-5'
  status['stage']='Cargando SD 1.5 desde caché local limpia'
  base=local_snapshot(model,['model_index.json','scheduler/*','tokenizer/*','feature_extractor/*','text_encoder/config.json','text_encoder/model.safetensors','unet/config.json','unet/diffusion_pytorch_model.safetensors','vae/config.json','vae/diffusion_pytorch_model.safetensors','safety_checker/config.json','safety_checker/model.safetensors'],'sd15')
  status['model_path']=base
  vae=AutoencoderKL.from_pretrained(base,subfolder='vae',local_files_only=True,torch_dtype=torch.float16)
  p=AnimateDiffPipeline.from_pretrained(base,vae=vae,motion_adapter=adapter,torch_dtype=torch.float16,local_files_only=True)
  p.scheduler=LCMScheduler.from_config(p.scheduler.config,beta_schedule='linear')
  p.load_lora_weights(motion,weight_name='AnimateLCM_sd15_t2v_lora.safetensors',adapter_name='lcm',local_files_only=True)
  p.set_adapters(['lcm'],[0.8])
  p.enable_model_cpu_offload()
  p.enable_vae_slicing()
  _pipe=p
 # Short independent segments bound peak memory; no continuity guarantee.
 parts=[]
 try:
  for i in range(math.ceil(seconds/2)):
   count=min(16,(seconds-i*2)*8)
   part=ROOT/(key+f'.{i}.mp4')
   if not valid(part):
    def progress(p,step,t,kw):
     status['stage']=f'AnimateLCM segmento {i+1}/{math.ceil(seconds/2)} paso {step+1}/6'
     return kw
    frames=_pipe(prompt='Original hand-drawn cinematic 2D anime, dynamic animation, '+prompt,negative_prompt='watermark, text, distorted anatomy, static slideshow',width=384,height=256,num_frames=count,num_inference_steps=6,guidance_scale=1.5,generator=torch.Generator('cpu').manual_seed(seed+i),callback_on_step_end=progress).frames[0]
    tmp=part.with_suffix('.partial.mp4')
    export_to_video(frames,str(tmp),fps=8)
    del frames
    if not valid(tmp): raise RuntimeError('Segmento inválido')
    os.replace(tmp,part)
   parts.append(part)
  manifest=ROOT/(key+'.txt')
  manifest.write_text(''.join("file '"+p.name+"'\n" for p in parts))
  tmp=out.with_suffix('.partial.mp4')
  subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','1','-i',str(manifest),'-c','copy',str(tmp)],check=True)
  if not valid(tmp): raise RuntimeError('Video inválido')
  os.replace(tmp,out)
  return str(out)
 except Exception:
  release()
  raise
