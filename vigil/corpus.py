"""Public India Code catalogue importer, with checkpoints and content provenance."""
import argparse
import hashlib
import io
import json
import logging
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
import pymupdf
from . import db

API = 'https://indiacode.gov.in/server/api'
CONSTITUTION = 'https://www.legislative.gov.in/static/uploads/2025/08/b9a933fb88c0a5afba254256bc55a3f0.pdf'
logging.getLogger('pypdf').setLevel(logging.ERROR)
_sessions=threading.local()

def fetch(url, binary=False):
    parsed=urlparse(url)
    if parsed.scheme!='https' or not (parsed.hostname.endswith('.gov.in') or parsed.hostname.endswith('.nic.in')):
        raise ValueError('Only official HTTPS government sources are accepted by the corpus importer')
    for attempt in range(4):
        try:
            if not hasattr(_sessions,'http'): _sessions.http=requests.Session()
            r=_sessions.http.get(url,timeout=(15,90),headers={'User-Agent':'VigilAI-LegalLibrary/0.1 (personal archival research)'})
            r.raise_for_status()
            if len(r.content)>100*1024*1024: raise ValueError('Source exceeds 100 MB limit')
            return r.content if binary else r.json()
        except (requests.RequestException,ValueError):
            if attempt==3: raise
            time.sleep(2**attempt)

def value(meta,key):
    return '; '.join(str(v['value']) for v in meta.get(key,[]))

def ingest_item(item, connection=None):
    m=item.get('metadata',{})
    kind=value(m,'dc.identifier.collection') or item.get('type','metadata')
    body_parts=[]
    for k,vs in m.items():
        if any(x in k for x in ('page_note','description.abstract','section_text')):
            body_parts.extend(BeautifulSoup(v['value'],'html.parser').get_text(' ',strip=True) for v in vs)
    raw=json.dumps(item,ensure_ascii=False,sort_keys=True)
    body='\n'.join(body_parts)
    db.put_source(dict(id=item['uuid'],title=item.get('name') or value(m,'dc.title') or ('Untitled '+kind),kind=kind,
      jurisdiction=value(m,'dc.identifier.state_name'),url='https://indiacode.gov.in/handle/'+item['handle'],
      retrieved_at=db.now(),source_modified=item.get('lastModified',''),status='source_text' if body.strip() else 'metadata_only',
      sha256=hashlib.sha256(raw.encode()).hexdigest(),metadata=raw,body=body,
      parent_act=value(m,'dc.identifier.act_name'),locator=value(m,'dc.identifier.section_number')),connection)

def catalog_page(page,size=100):
    result=fetch(f'{API}/discover/search/objects?query=&size={size}&page={page}')['_embedded']['searchResult']
    items=[x['_embedded']['indexableObject'] for x in result.get('_embedded',{}).get('objects',[])]
    expected_count=min(size,result['page']['totalElements']-page*size)
    if len(items)!=expected_count: raise ValueError(f'Incomplete server batch: expected {expected_count}, received {len(items)}')
    with db.connect() as c:
        # Public imports are replayable. WAL NORMAL keeps transactions atomic while
        # avoiding a full disk sync for each batch; user case writes retain FULL.
        c.execute('PRAGMA synchronous=NORMAL')
        for item in items: ingest_item(item,c)
        c.execute('INSERT OR REPLACE INTO sync_batches VALUES(?,?,?,?,?)',(size,page,result['page']['totalElements'],len(items),db.now()))
        c.execute("UPDATE sync_errors SET resolved_at=? WHERE scope=? AND resolved_at=''",(db.now(),f'catalogue page {page}'))
    return result['page']

def sync_catalog(workers=3, max_pages=None, refresh=False):
    first=catalog_page(0)
    total=first['totalPages']
    if max_pages: total=min(total,max_pages)
    with db.connect() as c:
        c.execute('INSERT OR IGNORE INTO sync_batches SELECT 100,page,expected,items,completed_at FROM sync_pages')
        done={r[0] for r in c.execute('SELECT page FROM sync_batches WHERE size=100')}
    pending=[p for p in range(1,total) if refresh or p not in done]
    print(f"Catalogue: {first['totalElements']} records, {first['totalPages']} pages; {len(pending)} pages pending",flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(catalog_page,p):p for p in pending}
        for n,f in enumerate(as_completed(futures),1):
            p=futures[f]
            try: f.result()
            except Exception as e:
                with db.connect() as c: c.execute('INSERT INTO sync_errors(scope,error,created_at) VALUES(?,?,?)',(f'catalogue page {p}',str(e),db.now()))
                print(f'Page {p} failed: {e}',flush=True)
            if n%20==0 or n==len(pending): print(f'Catalogue pages processed {n}/{len(pending)}',flush=True)
    report()

def import_pdf(source_id,title,url,kind='ACT',jurisdiction='CENTRAL',local=None):
    data=Path(local).read_bytes() if local else fetch(url,True)
    if not data.startswith(b'%PDF'): raise ValueError('Source did not return a PDF')
    sha=hashlib.sha256(data).hexdigest()
    with db.connect() as c:
        old=c.execute('SELECT id FROM files WHERE source_id=? AND sha256=?',(source_id,sha)).fetchone()
    if old: return old[0]
    with pymupdf.open(stream=data,filetype='pdf') as reader:
        if reader.needs_pass: raise ValueError('Encrypted source PDF')
        texts=[p.get_text() or '' for p in reader]
    if not texts: raise ValueError('PDF has no pages')
    folder=db.DATA/'library'; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(sha+'.pdf'); dest.write_bytes(data)
    with db.connect() as c: source=c.execute('SELECT id FROM sources WHERE id=?',(source_id,)).fetchone()
    if not source:
        db.put_source(dict(id=source_id,title=title,kind=kind,jurisdiction=jurisdiction,url=url,retrieved_at=db.now(),
          source_modified='',status='pdf_downloaded',sha256=sha,metadata=json.dumps({'url':url}),body='',parent_act='',locator=''))
    text_status='text_extracted' if all(len(t.strip())>30 for t in texts) else 'extraction_review'
    with db.connect() as c:
        cur=c.execute('INSERT INTO files(source_id,sha256,path,url,pages,status,retrieved_at) VALUES(?,?,?,?,?,?,?)',
                      (source_id,sha,str(dest.relative_to(db.DATA)),url,len(texts),text_status,db.now()))
        fid=cur.lastrowid
        c.executemany('INSERT INTO pages VALUES(?,?,?)',[(fid,i+1,t) for i,t in enumerate(texts)])
        # Preserve official item metadata and its content hash. PDF versions are in files.
        all_pages=c.execute('SELECT p.file_id,p.page,p.text FROM pages p JOIN files f ON p.file_id=f.id WHERE f.source_id=? AND f.id IN (SELECT max(id) FROM files WHERE source_id=? GROUP BY url) ORDER BY f.id,p.page',(source_id,source_id)).fetchall()
        combined='\n\n'.join(f'[Local file {p[0]}, PDF page {p[1]}]\n{p[2]}' for p in all_pages)
        c.execute('UPDATE sources SET body=?,status=? WHERE id=?',(combined,text_status,source_id))
    print(f'PDF: {title}: {len(texts)} pages, {text_status}',flush=True)
    return fid

def item_pdfs(item_id):
    bundles=fetch(f'{API}/core/items/{item_id}/bundles?size=100').get('_embedded',{}).get('bundles',[])
    found=[]
    for b in bundles:
        if b.get('name')!='ORIGINAL': continue
        url=b['_links']['bitstreams']['href']+'?size=100'
        while url:
            result=fetch(url)
            for bit in result.get('_embedded',{}).get('bitstreams',[]):
                if bit['name'].lower().endswith('.pdf'): found.append((bit['name'],bit['_links']['content']['href']))
            url=result.get('_links',{}).get('next',{}).get('href')
    return found

def download_acts(limit=None):
    with db.connect() as c:
        rows=c.execute("SELECT id,title,jurisdiction FROM sources WHERE kind='ACT' AND NOT EXISTS(SELECT 1 FROM files f WHERE f.source_id=sources.id) ORDER BY COALESCE((SELECT max(created_at) FROM sync_errors WHERE scope=sources.id),''), CASE WHEN title LIKE '%Bharatiya%' OR title LIKE '%Marriage%' OR title LIKE '%Dowry%' OR title LIKE '%Evidence%' OR title LIKE '%Penal%' OR title LIKE '%Criminal Procedure%' OR title LIKE '%Domestic Violence%' OR title LIKE '%Family Court%' THEN 0 ELSE 1 END,title").fetchall()
    if limit: rows=rows[:limit]
    for r in rows:
        try:
            pdfs=item_pdfs(r['id'])
            if not pdfs: raise ValueError('No ORIGINAL PDF available')
            for name,url in pdfs: import_pdf(r['id'],r['title'],url,jurisdiction=r['jurisdiction'])
        except Exception as e:
            with db.connect() as c: c.execute('INSERT INTO sync_errors(scope,error,created_at) VALUES(?,?,?)',(r['id'],str(e),db.now()))
            print(f"Unavailable PDF: {r['title']}: {e}",flush=True)
    report()

def report():
    with db.connect() as c:
        data={'generated_at':db.now(),'scope':'Public India Code catalogue; source coverage is not proof of all Indian law',
              'records':c.execute('SELECT count(*) FROM sources').fetchone()[0],
              'by_kind':[dict(r) for r in c.execute('SELECT kind,count(*) AS count FROM sources GROUP BY kind')],
              'jurisdictions':[r[0] for r in c.execute("SELECT DISTINCT jurisdiction FROM sources WHERE jurisdiction!='' ORDER BY jurisdiction")],
              'by_status':[dict(r) for r in c.execute('SELECT status,count(*) AS count FROM sources GROUP BY status')],
              'pdf_files':c.execute('SELECT count(*) FROM files').fetchone()[0],
              'pdf_pages':c.execute('SELECT count(*) FROM pages').fetchone()[0],
              'catalogue_pages':c.execute('SELECT count(*) FROM sync_batches WHERE size=100').fetchone()[0],
              'catalogue_expected':c.execute('SELECT max(expected) FROM sync_batches').fetchone()[0],
              'errors':c.execute("SELECT count(*) FROM sync_errors WHERE resolved_at=''").fetchone()[0],
              'limitations':['No automatic current-law or precedent-treatment certification.','Metadata-only records do not contain full law text.','Scanned or empty PDF pages need OCR and comparison with originals.','State rules, local notifications and amendments missing from the source remain gaps.']}
    pending=db.DATA/'coverage.pending.json'
    pending.write_text(json.dumps(data,indent=2),encoding='utf-8')
    pending.replace(db.DATA/'coverage.json')
    print(json.dumps(data,indent=2),flush=True)
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['constitution','catalogue','acts','report']); p.add_argument('--max-pages',type=int);p.add_argument('--limit',type=int);p.add_argument('--workers',type=int,default=3);p.add_argument('--refresh',action='store_true')
    args=p.parse_args(); db.init()
    if args.command=='constitution': import_pdf('constitution-india-2026','Constitution of India — as on 10 September 2026',CONSTITUTION,'CONSTITUTION',local=db.ROOT/'tmp/constitution_pdf.pdf' if (db.ROOT/'tmp/constitution_pdf.pdf').exists() else None);report()
    elif args.command=='catalogue':sync_catalog(min(max(args.workers,1),4),args.max_pages,args.refresh)
    elif args.command=='acts':download_acts(args.limit)
    else:report()
