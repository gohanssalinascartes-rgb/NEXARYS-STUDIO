"""Short silent preview, no planner or voice model. Persistent completed clips."""
import os,pathlib,hashlib,json,subprocess,sys,gc,time
ROOT=pathlib.Path(os.environ.get('NEXARYS_DATA_DIR','production_data')).resolve()/'fast_preview'
def render(d,status):
 import torch
 seconds=int(d['seconds'])
 if not 1<=seconds<=10: raise ValueError('Prueba rápida: 1–10 segundos')
 prompt=str(d['prompt']).strip()
 if not prompt: raise ValueError('Prompt vacío')
 ROOT.mkdir(parents=True,exist_ok=True)
 key=hashlib.sha256(json.dumps([prompt,seconds,'wan-fast-v1'],ensure_ascii=False).encode()).hexdigest()[:24]
 out=ROOT/(key+'.mp4')
 def valid(p):
  return p.exists() and subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name','-of','csv=p=0',str(p)],capture_output=True).stdout.strip()!=b''
 if valid(out): return str(out)
 status['stage']='Preparando dependencias mínimas de video'
 subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','diffusers>=0.35.2','transformers','accelerate','imageio[ffmpeg]','sentencepiece'],check=True,timeout=900)
 from diffusers import WanPipeline,AutoencoderKLWan
 from diffusers.utils import export_to_video
 status['stage']='Cargando Wan 1.3B; reutilizando caché de Drive si existe'
 model='Wan-AI/Wan2.1-T2V-1.3B-Diffusers'
 dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
 vae=AutoencoderKLWan.from_pretrained(model,subfolder='vae',torch_dtype=torch.float32)
 pipe=WanPipeline.from_pretrained(model,vae=vae,torch_dtype=dtype)
 pipe.enable_model_cpu_offload()
 if hasattr(pipe.vae,'enable_tiling'): pipe.vae.enable_tiling()
 try:
  # 4n+1 frames, 8 fps preview; lower temporal quality than production.
  frames_count=4*((seconds*8+3)//4)+1
  def progress(p,i,t,kw):
   status['stage']=f'Render rápido: paso {i+1}/8'
   return kw
  frames=pipe(prompt='Original cinematic hand-drawn 2D anime, dynamic motion, '+prompt,negative_prompt='static slideshow, watermark, text, distorted anatomy',height=240,width=416,num_frames=frames_count,num_inference_steps=8,generator=torch.Generator('cpu').manual_seed(42),callback_on_step_end=progress).frames[0]
  status['stage']='Guardando video de prueba'
  tmp=out.with_suffix('.partial.mp4')
  export_to_video(frames,str(tmp),fps=8)
  if not valid(tmp): raise RuntimeError('Video inválido')
  os.replace(tmp,out)
  return str(out)
 finally:
  del pipe,vae
  gc.collect();torch.cuda.empty_cache()
