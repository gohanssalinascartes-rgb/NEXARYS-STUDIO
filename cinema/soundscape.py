"""Original procedural audio, CPU only. Not neural music generation."""
import math, random, wave, array, uuid
import production as prod
def generate(kind,seconds,seed=42):
 seconds=float(seconds)
 if not 0<seconds<=180: raise ValueError('Duración 0–180 s')
 if kind not in ('wind','fire','magic','impact','music'): raise ValueError('Tipo desconocido')
 rng=random.Random(seed);rate=24000;out=array.array('h');low=0
 for i in range(int(seconds*rate)):
  t=i/rate;low=.985*low+.015*rng.uniform(-1,1)
  if kind=='wind': x=low*(.6+.4*math.sin(t*2))
  elif kind=='fire': x=.3*low+(.3*rng.uniform(-1,1) if rng.random()<.012 else 0)
  elif kind=='magic': x=.15*math.sin(2*math.pi*(220*t+30*t*t))*math.exp(-t/2)
  elif kind=='impact': x=.5*math.sin(2*math.pi*65*t)*math.exp(-t*12)+low*math.exp(-t*8)
  else:
   chord=[(110,130.81,164.81),(98,123.47,146.83),(87.31,110,130.81),(98,123.47,146.83)][int(t/4)%4]
   x=sum(math.sin(2*math.pi*f*t) for f in chord)*.045*(.5+.5*math.sin(math.pi*(t%4)/4))
  fade=min(1,t/.05,max(0,(seconds-t)/.08));out.append(int(max(-1,min(1,x*fade))*32767))
 path=prod.ROOT/(uuid.uuid4().hex+'.wav')
 with wave.open(str(path),'wb') as w:w.setparams((1,2,rate,0,'NONE','not compressed'));w.writeframes(out.tobytes())
 return str(path)
