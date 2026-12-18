"""Optional RIFE interpolation using the upstream Practical-RIFE inference script.
Requires a separately installed upstream checkout and compatible model weights.
"""
import os,pathlib,subprocess,sys,uuid
def interpolate(video,factor=2):
 if factor not in (2,4): raise ValueError('Factor RIFE: 2 o 4')
 directory=os.environ.get('NEXARYS_RIFE_DIR')
 if not directory: raise RuntimeError('RIFE requiere instalación y pesos compatibles en NEXARYS_RIFE_DIR')
 root=pathlib.Path(directory).resolve()
 script=root/'inference_video.py'
 if not script.is_file() or not (root/'train_log').is_dir(): raise RuntimeError('RIFE incompleto: falta script o pesos train_log')
 source=pathlib.Path(video).resolve()
 out=source.with_name(source.stem+'-rife-'+uuid.uuid4().hex[:8]+'.mp4')
 subprocess.run([sys.executable,str(script),'--video',str(source),'--output',str(out),'--exp',str(1 if factor==2 else 2)],cwd=root,check=True)
 if not out.is_file(): raise RuntimeError('RIFE no produjo salida')
 return str(out)
