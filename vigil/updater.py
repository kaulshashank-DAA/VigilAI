"""Daily updater, suitable for pythonw and Windows Task Scheduler."""
import argparse
from contextlib import contextmanager,redirect_stdout,redirect_stderr
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import traceback
from . import db
from .corpus import CONSTITUTION,import_pdf,sync_catalog,download_acts,report

IST=timezone(timedelta(hours=5,minutes=30))

def due_day(at=None):
    local=at or datetime.now(IST)
    if local.hour<3:local-=timedelta(days=1)
    return local.date().isoformat()

def read_status():
    try:return json.loads((db.DATA/'update-status.json').read_text(encoding='utf-8'))
    except (FileNotFoundError,ValueError):return {'state':'not_run','last_success':None}

def write_status(status):
    target=db.DATA/'update-status.json'; temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(status,indent=2),encoding='utf-8');temp.replace(target)

@contextmanager
def lock():
    db.DATA.mkdir(parents=True,exist_ok=True)
    f=(db.DATA/'update.lock').open('a+b')
    f.seek(0);f.write(b'0');f.flush();f.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:yield False;return
        else:
            import fcntl
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:yield False;return
        yield True
    finally:f.close()

def run(force=False,check_only=False):
    db.init()
    with lock() as acquired:
        if not acquired:return 0
        previous=read_status();target=due_day()
        if not force and previous.get('completed_day')==target:return 0
        if check_only:
            print(json.dumps({'due':previous.get('completed_day')!=target,'target_day':target,'status':previous}));return 0
        status={**previous,'state':'running','started_at':db.now(),'target_day':target,'stage':'constitution','error':None}
        write_status(status)
        from .compliance import alerts
        (db.DATA/'compliance-alerts.json').write_text(json.dumps({'checked_at':db.now(),'items':alerts()},indent=2),encoding='utf-8')
        logs=db.DATA/'update-logs';logs.mkdir(exist_ok=True)
        with (logs/(datetime.now(IST).strftime('%Y-%m-%d-%H%M%S')+'.log')).open('w',encoding='utf-8',buffering=1) as log,redirect_stdout(log),redirect_stderr(log):
            try:
                # Re-fetch the official edition URL: changed bytes create a new file version.
                import_pdf('constitution-india-2026','Constitution of India — official edition',CONSTITUTION,'CONSTITUTION')
                status['stage']='india_code_catalogue';write_status(status)
                sync_catalog(workers=3,refresh=True)
                status['stage']='priority_laws_and_judgments';write_status(status)
                from scripts.import_priority import run as import_priority
                import_priority()
                from scripts.import_accountability import run as import_accountability
                import_accountability()
                from scripts.seed_precedents import run as seed_precedents
                seed_precedents()
                status['stage']='expand_pdf_archive';write_status(status)
                # Grow the full-PDF archive every day without an unbounded download job.
                download_acts(limit=100)
                coverage=report()
                with db.connect() as c:
                    remaining=c.execute("SELECT count(*) FROM sync_errors WHERE created_at>=? AND resolved_at=''",(status['started_at'],)).fetchone()[0]
                    records=c.execute("SELECT count(*) FROM sources WHERE url LIKE 'https://indiacode.gov.in/handle/%'").fetchone()[0]
                if remaining or records<(coverage['catalogue_expected'] or 0):
                    status.update(state='partial',error=f'{remaining} unresolved errors in this run; {records} catalogue records locally. Review coverage and log.')
                    write_status(status);return 1
                status.update(state='succeeded',stage='complete',last_success=db.now(),completed_day=target,finished_at=db.now())
                write_status(status);return 0
            except Exception as e:
                traceback.print_exc()
                status.update(state='failed',error=f'{type(e).__name__}: {e}',finished_at=db.now())
                write_status(status);return 1

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--force',action='store_true');p.add_argument('--check',action='store_true');a=p.parse_args()
    raise SystemExit(run(a.force,a.check))
