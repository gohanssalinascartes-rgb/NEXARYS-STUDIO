import os,sys,pathlib,subprocess,threading,json,secrets
import gradio as gr
import torch
ROOT=pathlib.Path(__file__).resolve().parent
status={'stage':'Servidor listo','version':'18','preview_engine':'AnimateLCM','revision':'21.1-connected'}
lock=threading.Lock()
def hardware():
 return {'gpu_available':torch.cuda.is_available(),'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,**status}
def run(raw):
 with lock:
  try:
   d=json.loads(raw)
   if not torch.cuda.is_available(): raise RuntimeError('GPU no asignada')
   mode=d.get('mode')
   if mode not in ('audio_test','audio','video','fast_preview','pretrained'): raise ValueError('Modo inválido')
   if mode=='pretrained':
    import uuid
    if int(d.get('seconds',30))!=30: raise ValueError('V21: prueba de 30 segundos')
    prompt=str(d.get('prompt','')).strip()
    dialogue=str(d.get('dialogue','')).strip()
    if not prompt or not dialogue: raise ValueError('Introduce descripción y narración')
    root=pathlib.Path(os.environ.get('NEXARYS_DATA_DIR','production_data')).resolve()/'v21'/uuid.uuid4().hex
    status['stage']='Preparando dependencias V21'
    env=dict(os.environ)
    env['HF_HOME']='/content/nexarys-v21-cache' if pathlib.Path('/content').exists() else str(ROOT/'model_cache')
    venv=ROOT/'.v21-env'
    py=venv/'bin/python'
    if not py.exists(): subprocess.run([sys.executable,'-m','venv','--system-site-packages',str(venv)],check=True)
    if not (venv/'.ready').exists():
     subprocess.run([str(py),'-m','pip','install','chatterbox-tts','diffusers','accelerate','sentencepiece','imageio[ffmpeg]'],check=True,timeout=1200,env=env)
     (venv/'.ready').touch()
    status['stage']='Generando V21: imagen, animación y voz'
    cmd=[str(py),'-u',str(ROOT/'pretrained_v21.py'),'--prompt',prompt,'--dialogue',dialogue,'--output',str(root)]
    subprocess.run(cmd,check=True,timeout=5400,env=env)
    out=root/'preview.mp4'
    if not out.is_file(): raise RuntimeError('No se produjo video')
    status['stage']='V21 audiovisual listo'
    return str(out)
   if mode=='fast_preview' or (mode=='video' and int(d.get('episode',-1))==0 and int(d.get('seconds',0))<=10 and d.get('profile')=='Bajo'):
    import engine_router_v184
    status['router_source']=engine_router_v184.__file__
    out=engine_router_v184.render(d,status)
    if d.get('interpolate'):
     import rife_adapter
     out=rife_adapter.interpolate(out,int(d.get('interpolate')))
    status['stage']='Prueba visual sin audio lista'
    return out
   import preview_local_v184 as fast_preview
   fast_preview.release()
   if not (ROOT/'.dependencies-ready').exists():
    status['stage']='Instalando dependencias de inferencia'
    subprocess.run([sys.executable,'-m','pip','install','-r',str(ROOT/'requirements.txt')],check=True)
    (ROOT/'.dependencies-ready').touch()
   if mode!='audio_test' and not os.environ.get('NEXARYS_GGUF'):
    status['stage']='Preparando planificador local'
    subprocess.run([sys.executable,'-m','pip','install','-r',str(ROOT/'requirements-cpu.txt')],check=True)
    from huggingface_hub import hf_hub_download,list_repo_files
    repo='Qwen/Qwen2.5-1.5B-Instruct-GGUF'
    name=next(f for f in list_repo_files(repo) if f.lower().endswith('q4_k_m.gguf'))
    os.environ['NEXARYS_GGUF']=hf_hub_download(repo_id=repo,filename=name)
   status['stage']='Generando '+mode
   from app import anime,clone,design
   import audio_only as ao
   if mode=='audio_test': out=ao.test(d['speaker'],d['text'],clone,design)
   else:
    seconds=int(d['seconds']); episode=int(d['episode'])
    if not 0<=episode<=15 or not 5<=seconds<=(180 if episode==0 else 2700): raise ValueError('Duración inválida')
    if mode=='audio': out=ao.full(d['prompt'],seconds,episode,clone,design)
    else:
     import automatic as auto,pipeline as pipe
     j=auto.create(d['prompt'],seconds,episode,d['profile'])
     state,out=auto.render(j,pipe.planner,anime,clone,design)
     if not out: raise RuntimeError('Producción incompleta: '+str(state))
   status['stage']='Resultado listo'
   return out
  except Exception as e:
   import traceback
   traceback.print_exc()
   status['stage']='Error: '+str(e)
   status['traceback']=traceback.format_exc()[-3500:]
   raise gr.Error(str(e))
def launch():
 password=secrets.token_urlsafe(24)
 with gr.Blocks(title='NEXARYS GPU') as app:
  gr.Markdown('# NEXARYS GPU V21.1 — producción audiovisual')
  gr.Button('Estado GPU').click(hardware,[],gr.JSON(),api_name='gpu_status',queue=False)
  req=gr.Textbox(label='Solicitud',value=json.dumps({'mode':'pretrained','dialogue':'Antes de la luz, solo existía el silencio.','episode':0,'seconds':30,'profile':'Bajo','prompt':'Original cinematic anime sword combat, dynamic camera'}))
  gr.Button('Generar').click(run,req,gr.File(),api_name='web_generate')
 print('Usuario: nexarys | Contraseña temporal:',password,flush=True)
 app.queue(default_concurrency_limit=1).launch(share=True,auth=('nexarys',password),show_error=False)
if __name__=='__main__': launch()
