"""Deterministic narrative checks, not visual recognition."""
def validate(episode,shots):
 errors=[]
 dead=episode>3
 for i,shot in enumerate(shots):
  for actor in shot.get('actors',[]):
   if actor.get('id')=='VOC-003':
    mode=actor.get('mode')
    if mode not in ('present','memory','chronicle','narration'): errors.append(f'{i}: modo Maeryn inválido')
    if dead and mode=='present': errors.append(f'{i}: Maeryn no puede estar viva')
  if shot.get('event')=='maeryn_death':
   if episode!=3 or dead: errors.append(f'{i}: muerte fuera de continuidad')
   dead=True
  if shot.get('reveals_parentage'): errors.append(f'{i}: revelación prohibida en temporada 1')
  if shot.get('combat'):
   for k in ('action','reaction','cost','consequence'):
    if not shot['combat'].get(k): errors.append(f'{i}: combate sin {k}')
 if episode==3 and not dead: errors.append('Falta muerte de Maeryn')
 return errors
