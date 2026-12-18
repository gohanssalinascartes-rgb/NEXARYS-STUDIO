"""Web adaptation of AresActionPlanner and NovaAgent patterns. Author: jj.ohan1."""
import re, sqlite3
def plan(command):
    return [s.strip() for s in re.split(r'\s+y luego\s+|\s+después\s+',command,flags=re.I) if s.strip()][:10]
class Nova:
    def __init__(self,path='cinema.sqlite'):
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS facts (key TEXT PRIMARY KEY,value TEXT)')
        self.tools={}
    def register(self,name,fn): self.tools[name]=fn
    def dispatch(self,name,**args): return self.tools[name](**args)
    def remember(self,key,value):
        with self.db: self.db.execute('INSERT OR REPLACE INTO facts VALUES (?,?)',(key[:80],value[:500]))
    def recall(self,key):
        row=self.db.execute('SELECT value FROM facts WHERE key=?',(key,)).fetchone()
        return row[0] if row else None
