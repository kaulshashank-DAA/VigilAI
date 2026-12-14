"""Local persistence. Originals and extracted text remain separate."""
import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('VIGIL_DATA', ROOT / 'data'))

def now():
    return datetime.now(timezone.utc).isoformat()

@contextmanager
def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DATA / 'vigilai.sqlite3', timeout=60)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    # Avoid thousands of small file reads when querying the local legal corpus.
    # SQLite maps pages read-only; writes retain the normal WAL transaction path.
    c.execute('PRAGMA mmap_size=2147483648')
    try:
        yield c
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()

def init():
    with connect() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''
        CREATE TABLE IF NOT EXISTS sources(
          id TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL,
          jurisdiction TEXT NOT NULL DEFAULT '', url TEXT NOT NULL,
          retrieved_at TEXT NOT NULL, source_modified TEXT DEFAULT '',
          status TEXT NOT NULL, sha256 TEXT NOT NULL, metadata TEXT NOT NULL,
          body TEXT NOT NULL DEFAULT '', parent_act TEXT DEFAULT '', locator TEXT DEFAULT '');
        CREATE VIRTUAL TABLE IF NOT EXISTS source_fts USING fts5(title,body,content='sources',content_rowid='rowid',tokenize='unicode61');
        CREATE TRIGGER IF NOT EXISTS sources_ai AFTER INSERT ON sources BEGIN
          INSERT INTO source_fts(rowid,title,body) VALUES(new.rowid,new.title,new.body); END;
        CREATE TRIGGER IF NOT EXISTS sources_ad AFTER DELETE ON sources BEGIN
          INSERT INTO source_fts(source_fts,rowid,title,body) VALUES('delete',old.rowid,old.title,old.body); END;
        CREATE TRIGGER IF NOT EXISTS sources_au AFTER UPDATE ON sources BEGIN
          INSERT INTO source_fts(source_fts,rowid,title,body) VALUES('delete',old.rowid,old.title,old.body);
          INSERT INTO source_fts(rowid,title,body) VALUES(new.rowid,new.title,new.body); END;
        CREATE TABLE IF NOT EXISTS source_versions(
          source_id TEXT,sha256 TEXT,metadata TEXT,body TEXT,retrieved_at TEXT,
          PRIMARY KEY(source_id,sha256));
        CREATE TABLE IF NOT EXISTS files(
          id INTEGER PRIMARY KEY,source_id TEXT REFERENCES sources(id),sha256 TEXT NOT NULL,
          path TEXT NOT NULL,url TEXT NOT NULL,pages INTEGER NOT NULL,status TEXT NOT NULL,
          retrieved_at TEXT NOT NULL,UNIQUE(source_id,sha256));
        CREATE TABLE IF NOT EXISTS pages(
          file_id INTEGER REFERENCES files(id),page INTEGER,text TEXT NOT NULL,
          PRIMARY KEY(file_id,page));
        CREATE TABLE IF NOT EXISTS sync_pages(page INTEGER PRIMARY KEY,expected INTEGER,items INTEGER,completed_at TEXT);
        CREATE TABLE IF NOT EXISTS sync_batches(size INTEGER,page INTEGER,expected INTEGER,items INTEGER,completed_at TEXT,PRIMARY KEY(size,page));
        CREATE TABLE IF NOT EXISTS sync_errors(id INTEGER PRIMARY KEY,scope TEXT,error TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY,title TEXT NOT NULL,court TEXT,state TEXT,number TEXT,incident_date TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),name TEXT,kind TEXT,issued_on TEXT,sha256 TEXT,path TEXT,text TEXT,pages INTEGER,status TEXT,created_at TEXT,UNIQUE(case_id,sha256));
        CREATE TABLE IF NOT EXISTS document_pages(document_id INTEGER REFERENCES documents(id),page INTEGER,text TEXT,PRIMARY KEY(document_id,page));
        CREATE TABLE IF NOT EXISTS ocr_reviews(id INTEGER PRIMARY KEY,document_id INTEGER REFERENCES documents(id),page INTEGER,languages TEXT,model_hashes TEXT,original_hash TEXT,previous_text TEXT,candidate TEXT,reviewed_text TEXT,status TEXT,created_at TEXT,reviewed_at TEXT);
        CREATE TABLE IF NOT EXISTS people(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),name TEXT,role TEXT,organisation TEXT,contact TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),kind TEXT,event_date TEXT,title TEXT,detail TEXT,person_id INTEGER REFERENCES people(id),document_id INTEGER REFERENCES documents(id),page INTEGER,created_at TEXT);
        CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),title TEXT,body TEXT,status TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS ai_runs(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),provider TEXT,model TEXT,question TEXT,status TEXT,answer TEXT DEFAULT '',events TEXT DEFAULT '[]',error TEXT DEFAULT '',created_at TEXT,completed_at TEXT);
        CREATE TABLE IF NOT EXISTS ai_sessions(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),provider TEXT,model TEXT,title TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),revision INTEGER,previous_id INTEGER REFERENCES plans(id),title TEXT,inputs TEXT,output TEXT,document_ids TEXT,entry_ids TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS obligations(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),title TEXT,rule_type TEXT,trigger_date TEXT,target_date TEXT,document_id INTEGER REFERENCES documents(id),page INTEGER,source_id TEXT,qualification TEXT,status TEXT DEFAULT 'active',created_at TEXT);
        CREATE TABLE IF NOT EXISTS precedents(id INTEGER PRIMARY KEY,source_id TEXT REFERENCES sources(id),file_id INTEGER REFERENCES files(id),page INTEGER,details TEXT NOT NULL,source_hash TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS case_precedents(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),precedent_id INTEGER REFERENCES precedents(id),assessment TEXT NOT NULL,snapshot TEXT NOT NULL,status TEXT DEFAULT 'included',created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS precedent_sources ON precedents(source_id);
        CREATE INDEX IF NOT EXISTS precedent_cases ON case_precedents(case_id,status);
        CREATE TABLE IF NOT EXISTS exhibits(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),document_id INTEGER REFERENCES documents(id),page_start INTEGER,page_end INTEGER,details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS filing_steps(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS procedure_intakes(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),previous_id INTEGER REFERENCES procedure_intakes(id),details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS ecourt_links(case_id INTEGER PRIMARY KEY REFERENCES cases(id),cnr TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS court_retrievals(id INTEGER PRIMARY KEY,case_id INTEGER NOT NULL REFERENCES cases(id),cnr TEXT NOT NULL,status TEXT NOT NULL,details TEXT NOT NULL DEFAULT '{}',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS conduct_profiles(id INTEGER PRIMARY KEY,case_id INTEGER NOT NULL REFERENCES cases(id),person_id INTEGER NOT NULL REFERENCES people(id),details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS conduct_records(id INTEGER PRIMARY KEY,profile_id INTEGER NOT NULL REFERENCES conduct_profiles(id),details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS conduct_reviews(id INTEGER PRIMARY KEY,profile_id INTEGER NOT NULL REFERENCES conduct_profiles(id),record_id INTEGER NOT NULL REFERENCES conduct_records(id),details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS document_origins(id INTEGER PRIMARY KEY,case_id INTEGER REFERENCES cases(id),document_id INTEGER REFERENCES documents(id),source_url TEXT NOT NULL,method TEXT NOT NULL,retrieved_at TEXT NOT NULL,details TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS document_details(document_id INTEGER PRIMARY KEY REFERENCES documents(id),details TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,action TEXT,entity TEXT,entity_id TEXT,payload TEXT,created_at TEXT,previous_hash TEXT,hash TEXT);
        CREATE INDEX IF NOT EXISTS source_titles ON sources(title);
        CREATE INDEX IF NOT EXISTS source_kind ON sources(kind,jurisdiction);
        CREATE INDEX IF NOT EXISTS source_status_url ON sources(status,url);
        CREATE INDEX IF NOT EXISTS file_sources ON files(source_id);
        ''')
        if 'resolved_at' not in {r[1] for r in c.execute('PRAGMA table_info(sync_errors)')}:
            c.execute("ALTER TABLE sync_errors ADD COLUMN resolved_at TEXT DEFAULT ''")
        if 'session_id' not in {r[1] for r in c.execute('PRAGMA table_info(ai_runs)')}:
            c.execute('ALTER TABLE ai_runs ADD COLUMN session_id INTEGER REFERENCES ai_sessions(id)')
        c.execute('CREATE INDEX IF NOT EXISTS ai_session_runs ON ai_runs(session_id,id)')
        c.execute('CREATE INDEX IF NOT EXISTS ai_sessions_case_provider ON ai_sessions(case_id,provider)')
        for matter in c.execute('SELECT id,title FROM cases').fetchall():
            ensure_matter_sessions(c,matter['id'],matter['title'])

def ensure_matter_sessions(c,cid,title):
    """Create missing provider conversations; preserve existing sessions and history."""
    for provider in ('codex_subscription','claude_subscription','gemini_subscription'):
        cur=c.execute('''INSERT INTO ai_sessions(case_id,provider,model,title,created_at)
            SELECT ?,?,'default',?,? WHERE NOT EXISTS
            (SELECT 1 FROM ai_sessions WHERE case_id=? AND provider=?)''',
            (cid,provider,title[:150],now(),cid,provider))
        if cur.rowcount:
            audit(c,'ai_session_created','case',cid,{'session_id':cur.lastrowid,'provider':provider,'automatic':True})

def audit(c, action, entity, entity_id, payload):
    prev = c.execute('SELECT hash FROM audit ORDER BY id DESC LIMIT 1').fetchone()
    prev = prev[0] if prev else ''
    stamp = now()
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(json.dumps([prev,action,entity,str(entity_id),encoded,stamp],ensure_ascii=False).encode()).hexdigest()
    c.execute('INSERT INTO audit(action,entity,entity_id,payload,created_at,previous_hash,hash) VALUES(?,?,?,?,?,?,?)',
              (action,entity,str(entity_id),encoded,stamp,prev,digest))

def put_source(record, connection=None):
    from contextlib import nullcontext
    with (nullcontext(connection) if connection is not None else connect()) as c:
        old = c.execute('SELECT * FROM sources WHERE id=?',(record['id'],)).fetchone()
        if old and old['sha256'] == record['sha256']:
            return
        if old:
            c.execute('INSERT OR IGNORE INTO source_versions VALUES(?,?,?,?,?)',
                      (old['id'],old['sha256'],old['metadata'],old['body'],old['retrieved_at']))
            if c.execute('SELECT 1 FROM files WHERE source_id=? LIMIT 1',(record['id'],)).fetchone():
                record=dict(record,body=old['body'],status=old['status'])
        columns = list(record)
        c.execute(f"INSERT INTO sources({','.join(columns)}) VALUES({','.join('?' for _ in columns)}) ON CONFLICT(id) DO UPDATE SET " +
                  ','.join(f'{k}=excluded.{k}' for k in columns if k!='id'),list(record.values()))

def search(q='', kind='', jurisdiction='', limit=50, offset=0):
    import re
    tokens = re.findall(r'\w+',q,flags=re.UNICODE)[:16]
    with connect() as c:
        where, args = [], []
        if tokens:
            where.append('source_fts MATCH ?')
            args.append(' AND '.join('"'+x+'"' for x in tokens))
        if kind: where.append('s.kind=?'); args.append(kind)
        if jurisdiction: where.append('s.jurisdiction=?'); args.append(jurisdiction)
        table = 'source_fts JOIN sources s ON s.rowid=source_fts.rowid' if tokens else 'sources s'
        clause = ' WHERE '+' AND '.join(where) if where else ''
        fields = 's.id,s.title,s.kind,s.jurisdiction,s.url,s.status,s.parent_act,s.locator,s.retrieved_at'
        snippet = "snippet(source_fts,1,'','',' ... ',40)" if tokens else 'substr(s.body,1,250)'
        rows = c.execute(f'SELECT {fields},{snippet} AS excerpt FROM {table}{clause} ORDER BY '+('rank' if tokens else 's.title')+' LIMIT ? OFFSET ?',args+[limit,offset])
        return [dict(r) for r in rows]
