"""External engine source registry and WanGP CLI adapter."""
import os,json,pathlib,subprocess,sys,uuid
import production as prod
REPOS=json.loads(pathlib.Path(__file__).with_name('external-engines.json').read_text())
ROOT=pathlib.Path(os.environ.get('NEXARYS_ENGINES_DIR',str(prod.ROOT/'engines'))).resolve()
def inventory():
 result={}
 for name,url in REPOS.items():
  d=ROOT/name
  rev=subprocess.run(['git','-C',str(d),'rev-parse','HEAD'],capture_output=True,text=True) if (d/'.git').exists() else None
  result[name]={'source':url,'revision':rev.stdout.strip() if rev and rev.returncode==0 else None,'environment':(d/'.venv/bin/python').is_file(),'state':'source present' if rev and rev.returncode==0 else 'not installed'}
 return result
def fetch(name):
 if name not in REPOS: raise ValueError('Motor desconocido')
 ROOT.mkdir(parents=True,exist_ok=True)
 d=ROOT/name
 if not (d/'.git').exists(): subprocess.run(['git','clone','--depth','1',REPOS[name],str(d)],check=True)
 return inventory()[name]
def wangp(prompt,seed,profile):
 d=ROOT/'wangp'
 python=d/'.venv/bin/python'
 config=os.environ.get('NEXARYS_WANGP_SETTINGS')
 if not config or not python.is_file(): raise RuntimeError('WanGP requiere entorno instalado y configuración exportada desde su interfaz')
 settings=json.loads(pathlib.Path(config).read_text())
 if not isinstance(settings,dict) or not settings.get('model_type'): raise ValueError('Configuración WanGP inválida')
 settings['prompt']=prompt;settings['seed']=int(seed)
 out=prod.ROOT/'wangp'/uuid.uuid4().hex;out.mkdir(parents=True)
 req=out/'settings.json';req.write_text(json.dumps(settings))
 subprocess.run([str(python),'wgp.py','--process',str(req),'--dry-run'],cwd=d,check=True)
 subprocess.run([str(python),'wgp.py','--process',str(req),'--output-dir',str(out)],cwd=d,check=True)
 videos=[p for p in out.rglob('*.mp4') if any(s['codec_type']=='video' for s in prod.probe(p)['streams'])]
 if len(videos)!=1: raise RuntimeError('WanGP debe producir exactamente un video válido por plano')
 return str(videos[0])
def render(prompt,seed,profile,fallback):
 if os.environ.get('NEXARYS_VIDEO_ENGINE','native')=='wangp': return wangp(prompt,seed,profile)
 return fallback(prompt,seed,profile)
