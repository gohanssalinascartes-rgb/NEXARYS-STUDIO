import os, pathlib, gc, uuid
def render(d,status):
 import torch
 from diffusers import LTXPipeline
 from diffusers.utils import export_to_video
 seconds=int(d['seconds'])
 if not 1<=seconds<=10: raise ValueError('LTX: 1–10 segundos')
 status['stage']='Cargando LTX-Video destilado FP16'
 pipe=LTXPipeline.from_pretrained('Lightricks/LTX-Video-0.9.7-distilled',torch_dtype=torch.float16)
 try:
  pipe.enable_model_cpu_offload()
  pipe.vae.enable_tiling()
  def progress(p,i,t,kw):
   status['stage']=f'LTX: paso {i+1}/8'
   return kw
  frames=pipe(prompt=str(d['prompt']),height=256,width=384,num_frames=8*((seconds*8+7)//8)+1,num_inference_steps=8,guidance_scale=1.0,generator=torch.Generator('cpu').manual_seed(int(d.get('seed',42))),callback_on_step_end=progress).frames[0]
  root=pathlib.Path(os.environ.get('NEXARYS_DATA_DIR','production_data')).resolve()/'ltx'
  root.mkdir(parents=True,exist_ok=True)
  out=root/(uuid.uuid4().hex+'.mp4')
  export_to_video(frames,str(out),fps=8)
  return str(out)
 finally:
  del pipe
  gc.collect();torch.cuda.empty_cache()
