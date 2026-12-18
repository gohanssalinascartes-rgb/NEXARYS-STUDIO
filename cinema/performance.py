import math
PROFILES={'Bajo':(240,416,12),'Medio':(320,576,20),'Alto':(480,832,30)}
def settings(name):
 if name=='Automático':
  import torch
  if not torch.cuda.is_available(): raise RuntimeError('GPU no disponible')
  gb=torch.cuda.mem_get_info()[0]/1024**3
  name='Alto' if gb>=20 else 'Medio' if gb>=12 else 'Bajo'
 return PROFILES[name]
def estimate(minutes,seconds_per_clip,workers=1):
 if minutes<=0 or seconds_per_clip<=0 or workers<1: raise ValueError('Valores positivos requeridos')
 clips=math.ceil(minutes*60/(81/16))
 return {'clips':clips,'serial_minutes':round(clips*seconds_per_clip/60,2),'ideal_parallel_minutes':round(math.ceil(clips/workers)*seconds_per_clip/60,2),'excludes':'Carga de modelos, cola, voz, montaje y reintentos; paralelismo no implementado'}
