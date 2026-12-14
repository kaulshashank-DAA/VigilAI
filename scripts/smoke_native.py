"""Native UI acceptance, always isolated from real records; closes its own windows."""
import json,os,subprocess,tempfile,time
from pathlib import Path
from pywinauto import Application

root=Path(__file__).resolve().parents[1]
folder=Path(tempfile.mkdtemp(prefix='winui-acceptance-',dir=root/'tmp'))
exe=root/'dist/VigilAI-Native/VigilAI.Native.exe'
env=dict(os.environ,VIGIL_DATA=str(folder),VIGIL_UI_TEST='1')
password='Synthetic-ui-test-password-2026'
checks=[]
proc=None
window=None

def launch():
    global proc,window
    proc=subprocess.Popen([str(exe)],env=env)
    app=Application(backend='uia').connect(process=proc.pid,timeout=30)
    window=app.window(title='VigilAI — SYNTHETIC TEST DATA')
    window.wait('exists',timeout=90)
    return window

def control(title,kind='Button'):
    deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        matches=[x for x in window.descendants(control_type=kind) if x.element_info.name==title]
        if matches:return matches[0]
        time.sleep(.2)
    raise AssertionError('Missing native control: '+title)

def wait_value(title,value):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        if control(title,'Edit').get_value()==value:return
        time.sleep(.2)
    raise AssertionError('Native value did not settle: '+title)

try:
    launch()
    fields=window.descendants(control_type='Edit')
    # Wait for the first-run dialog rather than relying on machine speed.
    control('Set password')
    fields=window.descendants(control_type='Edit')
    fields[0].set_edit_text('short');fields[1].set_edit_text('short')
    control('Set password').invoke()
    control('Use at least 12 characters. You can keep editing here.','Text')
    checks.append('short password stays in native dialog')
    fields[0].set_edit_text(password);fields[1].set_edit_text(password)
    control('Set password').invoke()
    control('Native desktop ready. Case data remains on this computer.','Text')
    checks.append('native first-run setup')
    control('Matters','ListItem').select()
    control('Create matter').invoke()
    control('Title *','Edit').set_edit_text('Synthetic WinUI acceptance')
    control('Number','Edit').set_edit_text('TEST-ONLY')
    control('Save for review').invoke()
    control('Open workspace').invoke()
    control('Upload original')
    checks.append('native matter creation and workspace')
    control('Workspace section','ComboBox').select('eCourts')
    control('Retrieve by CNR')
    checks.append('automatic official retrieval control in native eCourts workspace')
    control('Workspace section','ComboBox').select('Conduct review')
    control('Add professional profile')
    checks.append('native professional conduct review section')
    control('Legal library','ListItem').select()
    control('Search terms, provision or case name','Edit')
    control('Precedents','ListItem').select()
    control('Record verified precedent')
    checks.append('library and precedents navigation')
    assert not any(x.element_info.name=='New session' for x in window.descendants(control_type='Button'))
    import sqlite3
    with sqlite3.connect(folder/'vigilai.sqlite3') as database:
        rows=database.execute('SELECT provider,model FROM ai_sessions').fetchall()
    assert len(rows)==3 and all(model=='default' for _,model in rows)
    checks.append('matter automatically creates provider conversations; no manual session step')
    assert not control('Send').is_enabled()
    control('Ask about this matter','Edit').set_edit_text('   ')
    time.sleep(.3)
    assert not control('Send').is_enabled()
    control('Ask about this matter','Edit').set_edit_text('Unsent synthetic question')
    time.sleep(.3)
    assert control('Send').is_enabled()
    control('Claude','TabItem').select()
    wait_value('Ask about this matter','')
    assert not control('Send').is_enabled()
    control('ChatGPT / Codex','TabItem').select()
    wait_value('Ask about this matter','Unsent synthetic question')
    assert control('Send').is_enabled()
    checks.append('Send disabled for empty and whitespace prompts across provider tabs')
    checks.append('provider tabs preserve separate composers')
    import hashlib
    fixture=b'Synthetic captured history for native visibility verification.'
    (folder/'casefiles').mkdir(exist_ok=True)
    (folder/'casefiles/native-capture.txt').write_bytes(fixture)
    with sqlite3.connect(folder/'vigilai.sqlite3') as database:
        test_cid=database.execute('SELECT id FROM cases LIMIT 1').fetchone()[0]
        did=database.execute('INSERT INTO documents(case_id,name,kind,issued_on,sha256,path,text,pages,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(test_cid,'Synthetic captured history.txt','eCourts case history','',hashlib.sha256(fixture).hexdigest(),'casefiles/native-capture.txt',fixture.decode(),1,'text_extracted','2026-12-02')).lastrowid
        database.execute('INSERT INTO document_pages VALUES(?,?,?)',(did,1,fixture.decode()))
        database.execute('INSERT INTO court_retrievals(case_id,cnr,status,details,created_at,updated_at) VALUES(?,?,?,?,?,?)',(test_cid,'ZZZZ000000000001','partial',json.dumps({'document_ids':[did],'message':'History saved; order downloads need retry.','warnings':['Synthetic missing order']}),'2026-12-02','2026-12-02'))
    control('Open imported records').invoke()
    control('Synthetic captured history.txt','Text')
    control('Read / OCR')
    checks.append('partial import exposes saved document through sidebar shortcut')
    control('Matters','ListItem').select()
    control('Open workspace').invoke()
    time.sleep(.5)
    try:
        window.set_focus()
        time.sleep(.7)
        image=window.capture_as_image()
        if image:image.save(root/'tmp/native-window.png')
    except ImportError:pass
    window.close();proc.wait(timeout=20);window=None
    launch()
    control('Local password','Edit').set_edit_text(password)
    # The content dialog button is the one identified by PrimaryButton.
    window.child_window(auto_id='PrimaryButton',control_type='Button').invoke()
    control('Native desktop ready. Case data remains on this computer.','Text')
    control('Matters','ListItem').select()
    control('Open workspace')
    checks.append('password login and persisted matter after restart')
    result={'passed':True,'checks':checks,'data':str(folder)}
    (root/'tmp/native-smoke.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))
except Exception:
    if window is not None:
        try:
            print('Native test diagnostics:',[(x.element_info.control_type,x.element_info.name) for x in window.descendants() if x.element_info.control_type in ('Text','Button','Edit')])
            window.set_focus();time.sleep(.7)
            window.capture_as_image().save(root/'tmp/native-failure.png')
        except Exception:pass
    raise
finally:
    if window is not None:
        try:window.close()
        except Exception:pass
    if proc is not None:
        try:proc.wait(timeout=15)
        except subprocess.TimeoutExpired:proc.terminate()
