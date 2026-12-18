import json,sqlite3,uuid,pathlib,subprocess,threading,shutil,os
ROOT=pathlib.Path(os.environ.get('NEXARYS_DATA_DIR','production_data')).resolve()
ROOT.mkdir(parents=True,exist_ok=True)
def db():
 c=sqlite3.connect(ROOT/'studio.db',timeout=30)
 c.row_factory=sqlite3.Row
 c.executescript("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, title TEXT, state TEXT, error TEXT);
 CREATE TABLE IF NOT EXISTS shots(job TEXT,n INTEGER,prompt TEXT,state TEXT,video TEXT,error TEXT,PRIMARY KEY(job,n));
 CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY,data TEXT);""")
 return c
def create(title,shots):
 lines=[x.strip() for x in shots.splitlines() if x.strip()]
 if not lines: raise ValueError('Se requieren planos')
 j=uuid.uuid4().hex
 with db() as c:
  c.execute("INSERT INTO jobs VALUES (?,?,'paused','')",(j,title))
  c.executemany("INSERT INTO shots VALUES (?,?,?,'pending','','')",[(j,i,x) for i,x in enumerate(lines)])
 return j
def status(j):
 with db() as c:
  row=c.execute('SELECT * FROM jobs WHERE id=?',(j,)).fetchone()
  if not row: raise ValueError('Trabajo inexistente')
  return {'job':dict(row),'shots':[dict(x) for x in c.execute('SELECT * FROM shots WHERE job=? ORDER BY n',(j,))]}
def control(j,state):
 if state not in ('paused','cancelled'): raise ValueError(state)
 with db() as c: c.execute('UPDATE jobs SET state=? WHERE id=?',(state,j))
 return status(j)
def retry(j,n):
 with db() as c: c.execute("UPDATE shots SET state='pending',error='' WHERE job=? AND n=? AND state!='running'",(j,int(n)))
 return status(j)
def probe(path):
 return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)]))
lock=threading.Lock()
def run(j,render):
 status(j)
 if not lock.acquire(False): raise RuntimeError('Otro trabajo activo')
 try:
  with db() as c:
   c.execute("UPDATE shots SET state='pending' WHERE job=? AND state='running'",(j,))
   c.execute("UPDATE jobs SET state='running',error='' WHERE id=?",(j,))
  while True:
   with db() as c:
    if c.execute('SELECT state FROM jobs WHERE id=?',(j,)).fetchone()[0]!='running': break
    s=c.execute("SELECT * FROM shots WHERE job=? AND state='pending' ORDER BY n LIMIT 1",(j,)).fetchone()
    if not s:
     failed=c.execute("SELECT count(*) FROM shots WHERE job=? AND state='failed'",(j,)).fetchone()[0]
     c.execute("UPDATE jobs SET state=? WHERE id=?",('failed' if failed else 'complete',j));break
    c.execute("UPDATE shots SET state='running' WHERE job=? AND n=?",(j,s['n']))
   try:
    dest=ROOT/f"{j}-{s['n']}.mp4"
    tmp=dest.with_suffix('.tmp.mp4')
    shutil.copyfile(render(s['prompt'],42+s['n']),tmp)
    info=probe(tmp)
    if not any(x['codec_type']=='video' for x in info['streams']) or float(info['format']['duration'])<=0: raise ValueError('Video inválido')
    tmp.replace(dest)
    with db() as c: c.execute("UPDATE shots SET state='done',video=?,error='' WHERE job=? AND n=?",(str(dest),j,s['n']))
   except Exception as e:
    with db() as c:
     c.execute("UPDATE shots SET state='failed',error=? WHERE job=? AND n=?",(str(e),j,s['n']))
     c.execute("UPDATE jobs SET state='failed',error=? WHERE id=? AND state='running'",(str(e),j))
    break
 finally: lock.release()
 return status(j)
def export(j):
 s=status(j)['shots']
 if not s or any(x['state']!='done' for x in s): raise ValueError('Segmentos incompletos')
 listing=ROOT/f'{j}.txt'
 listing.write_text(''.join("file '"+pathlib.Path(x['video']).name+"'\n" for x in s))
 out=ROOT/f'{j}-final.mp4'
 subprocess.run(['ffmpeg','-y','-f','concat','-safe','1','-i',str(listing),'-c','copy',str(out)],check=True,capture_output=True)
 return str(out)
def profile(raw):
 d=json.loads(raw)
 if not d.get('name'): raise ValueError('Nombre requerido')
 i=d.get('id') or uuid.uuid4().hex
 d['id']=i
 with db() as c: c.execute('INSERT OR REPLACE INTO profiles VALUES (?,?)',(i,json.dumps(d,ensure_ascii=False)))
 return d
def clean(audio):
 if not audio: raise ValueError('Audio requerido')
 out=ROOT/(uuid.uuid4().hex+'.wav')
 subprocess.run(['ffmpeg','-y','-i',audio,'-vn','-af','highpass=f=70,afftdn=nf=-25,loudnorm=I=-19:TP=-2:LRA=7','-ac','1','-ar','24000',str(out)],check=True,capture_output=True)
 return str(out)
