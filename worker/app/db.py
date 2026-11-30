import json, sqlite3
from datetime import datetime, timezone
from .config import DB_PATH

def now(): return datetime.now(timezone.utc).isoformat()

def connect():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA journal_mode=WAL')
    return c

def init_db():
    with connect() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, url TEXT NOT NULL, status TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
          stage TEXT NOT NULL DEFAULT 'queued', caption_style TEXT NOT NULL, clip_count INTEGER NOT NULL,
          error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, result_json TEXT NOT NULL DEFAULT '[]', client_key TEXT NOT NULL DEFAULT 'unknown'
        )''')

def create_job(job_id, url, style, count, client_key='unknown'):
    t=now()
    with connect() as c:
        c.execute('INSERT INTO jobs(id,url,status,progress,stage,caption_style,clip_count,created_at,updated_at,client_key) VALUES(?,?,?,?,?,?,?,?,?,?)',
                  (job_id,url,'queued',0,'Waiting in queue',style,count,t,t,client_key))

def recent_job_count(client_key):
    from datetime import datetime, timezone, timedelta
    cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
    with connect() as c: return c.execute('SELECT COUNT(*) FROM jobs WHERE client_key=? AND created_at>=?',(client_key,cutoff)).fetchone()[0]

def update_job(job_id, **fields):
    fields['updated_at']=now()
    allowed={'status','progress','stage','error','result_json'}
    fields={k:v for k,v in fields.items() if k in allowed}
    if not fields: return
    sql=', '.join(f'{k}=?' for k in fields)
    with connect() as c: c.execute(f'UPDATE jobs SET {sql} WHERE id=?', (*fields.values(),job_id))

def get_job(job_id):
    with connect() as c: row=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
    if not row: return None
    d=dict(row); d['clips']=json.loads(d.pop('result_json') or '[]'); return d
