"""Verify archive hashes, page counts, database integrity and snapshot coverage."""
import hashlib
import json
import pymupdf
from vigil import db
from vigil.precedents import normalized

def run():
 db.init();failures=[]
 with db.connect() as c:
  c.execute('PRAGMA mmap_size=2147483648')
  print('Checking SQLite integrity...',flush=True)
  integrity=c.execute('PRAGMA quick_check').fetchone()[0]
  if integrity!='ok':failures.append(integrity)
  failures.extend(str(tuple(r)) for r in c.execute('PRAGMA foreign_key_check'))
  files=c.execute('SELECT * FROM files').fetchall()
  print(f'Checking {len(files)} archived originals...',flush=True)
  for f in files:
   path=db.DATA/f['path']
   if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=f['sha256']:failures.append(f'Original hash mismatch: file {f["id"]}')
   pages=c.execute('SELECT count(*) FROM pages WHERE file_id=?',(f['id'],)).fetchone()[0]
   if pages!=f['pages']:failures.append(f'Page count mismatch: file {f["id"]}')
  constitution=c.execute("SELECT s.body,f.pages FROM sources s JOIN files f ON f.source_id=s.id WHERE s.id='constitution-india-2026' ORDER BY f.id DESC LIMIT 1").fetchone()
  if not constitution or constitution['pages']!=402:failures.append('Initial Constitution 402-page check failed')
  if constitution:
   for term in ['WE, THE PEOPLE','TWELFTH SCHEDULE','APPENDIX III']:
    if term not in constitution['body']:failures.append('Constitution marker missing: '+term)
  expected=c.execute('SELECT max(expected) FROM sync_batches WHERE size=100').fetchone()[0]
  actual=c.execute("SELECT count(*) FROM sources WHERE url LIKE 'https://indiacode.gov.in/handle/%'").fetchone()[0]
  if expected and actual!=expected:failures.append(f'Catalogue coverage mismatch: {actual} local / {expected} expected')
  # Previously failed pages that were subsequently imported are resolved.
  for r in c.execute("SELECT page,completed_at FROM sync_batches WHERE size=100").fetchall():
   c.execute("UPDATE sync_errors SET resolved_at=? WHERE scope=? AND resolved_at=''",(r['completed_at'],'catalogue page '+str(r['page'])))
  c.execute("INSERT INTO source_fts(source_fts) VALUES('integrity-check')")
  precedents=c.execute('SELECT p.*,f.path FROM precedents p JOIN files f ON f.id=p.file_id').fetchall()
  for p in precedents:
   details=json.loads(p['details']);data=(db.DATA/p['path']).read_bytes()
   if hashlib.sha256(data).hexdigest()!=p['source_hash']:failures.append(f'Precedent original hash mismatch: {p["id"]}')
   with pymupdf.open(stream=data,filetype='pdf') as original:
    if normalized(details['quote']) not in normalized(original[p['page']-1].get_text()):failures.append(f'Precedent quotation mismatch in original PDF: {p["id"]}')
  result={'checked_at':db.now(),'database_integrity':integrity,'pdf_files_checked':len(files),'precedent_passages_checked_against_originals':len(precedents),'catalogue_expected':expected,'catalogue_records':actual,'failures':failures}
 (db.DATA/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps(result,indent=2));return not failures
if __name__=='__main__':raise SystemExit(0 if run() else 1)
