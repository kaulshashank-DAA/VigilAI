from datetime import datetime
from vigil import db,updater

def test_india_time_cutoff():
    assert updater.due_day(datetime(2026,12,1,2,59,tzinfo=updater.IST))=='2026-11-30'
    assert updater.due_day(datetime(2026,12,1,3,0,tzinfo=updater.IST))=='2026-12-01'

def test_daily_idempotency_and_failure(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DATA',tmp_path);db.init()
    updater.write_status({'state':'succeeded','completed_day':updater.due_day(),'last_success':'previous success'})
    def must_not_run(*a,**k):raise AssertionError('already updated today')
    monkeypatch.setattr(updater,'import_pdf',must_not_run)
    assert updater.run()==0
    def offline(*a,**k):raise RuntimeError('Network unavailable')
    monkeypatch.setattr(updater,'import_pdf',offline)
    assert updater.run(force=True)==1
    status=updater.read_status()
    assert status['state']=='failed'
    assert status['last_success']=='previous success'
    assert 'Network unavailable' in status['error']

def test_completed_and_partial_runs(tmp_path,monkeypatch):
    monkeypatch.setattr(db,'DATA',tmp_path);db.init()
    import scripts.import_priority as priority
    import scripts.import_accountability as accountability
    monkeypatch.setattr(priority,'run',lambda:None)
    monkeypatch.setattr(accountability,'run',lambda:None)
    monkeypatch.setattr(updater,'import_pdf',lambda *a,**k:None)
    monkeypatch.setattr(updater,'sync_catalog',lambda *a,**k:None)
    monkeypatch.setattr(updater,'download_acts',lambda *a,**k:None)
    monkeypatch.setattr(updater,'report',lambda:{'catalogue_expected':0})
    assert updater.run(force=True)==0
    assert updater.read_status()['state']=='succeeded'
    monkeypatch.setattr(updater,'report',lambda:{'catalogue_expected':100})
    assert updater.run(force=True)==1
    assert updater.read_status()['state']=='partial'
