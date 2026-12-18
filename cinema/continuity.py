"""Structured plan checks; not visual or semantic recognition."""
def validate(episode,shots):
 errors=[]
 dead=episode>3
 poisoned=episode>12
 awakened=episode>12
 for i,s in enumerate(shots):
  events=s.get('events',[])
  if not isinstance(events,list): errors.append(f'{i}: events debe ser lista');continue
  if s.get('event'): events=[*events,s['event']]
  if 'rhaiven_poisoned' in events:
   if episode!=12 or poisoned: errors.append(f'{i}: envenenamiento fuera de continuidad')
   poisoned=True
  if 'kaeryn_conscious_magic' in events:
   if not poisoned: errors.append(f'{i}: magia consciente prematura')
   awakened=True
  if 'romantic_confession' in events or 'formal_relationship' in events: errors.append(f'{i}: romance formal reservado a temporada 2')
  if 'mutual_love' in events and episode<10: errors.append(f'{i}: enamoramiento prematuro')
  for actor in s.get('actors',[]):
   if actor.get('id')=='VOC-003':
    if actor.get('mode') not in ('present','memory','chronicle','narration'): errors.append(f'{i}: modo Maeryn inválido')
    if dead and actor.get('mode')=='present': errors.append(f'{i}: Maeryn fallecida')
   entry={'VOC-002':2,'ALLY-01':2,'ALLY-02':4,'ALLY-03':5,'ALLY-04':7,'ENEMY-01':3,'ENEMY-02':7,'ENEMY-03':8}.get(actor.get('id'),1)
   if episode<entry: errors.append(f'{i}: aparición prematura')
  if 'maeryn_death' in events:
   if episode!=3 or dead: errors.append(f'{i}: muerte fuera de continuidad')
   dead=True
  if s.get('reveals_parentage'): errors.append(f'{i}: revelación prohibida')
  if s.get('combat'):
   for k in ('type','action','reaction','cost','consequence'):
    if not s['combat'].get(k): errors.append(f'{i}: combate sin {k}')
   if s['combat'].get('type') not in ('sword','magic','mixed'): errors.append(f'{i}: tipo combate inválido')
 if episode==3 and not dead: errors.append('Falta muerte de Maeryn')
 if episode==12 and not (poisoned and awakened): errors.append('Falta envenenamiento o despertar consciente')
 if episode==10 and not any('mutual_love' in s.get('events',[]) for s in shots): errors.append('Falta enamoramiento mutuo')
 return errors
