import pymupdf
from tests.test_workflows import client,matter
from vigil import db

def test_real_ocr_requires_review_and_preserves_original(client):
    cid=matter(client)
    pdf=pymupdf.open();p=pdf.new_page();p.insert_text((50,60),'NOTICE TO APPEAR ON 10 DECEMBER 2026',fontsize=18)
    image=p.get_pixmap(dpi=150).tobytes('png')
    scanned=pymupdf.open();q=scanned.new_page();q.insert_image(q.rect,stream=image);original=scanned.tobytes()
    did=client.post(f'/api/cases/{cid}/documents',files={'file':('scan.pdf',original,'application/pdf')}).json()['id']
    plan=client.post(f'/api/cases/{cid}/plans',json={'title':'Before transcript review','concern':'Review the notice'}).json()['id']
    r=client.post(f'/api/documents/{did}/pages/1/ocr',json={'languages':['eng']})
    assert r.status_code==200,r.text
    proposal=r.json();assert 'NOTICE TO APPEAR' in proposal['candidate']
    assert client.get(f'/api/documents/{did}').json()['text']==''
    url=f'/api/documents/{did}/ocr-reviews/{proposal["id"]}'
    assert client.post(url,json={'decision':'accepted','text':proposal['candidate']}).status_code==422
    assert client.post(url,json={'decision':'accepted','text':proposal['candidate'],'compared_with_original':True}).status_code==200
    assert client.get(f'/api/documents/{did}/original').content==original
    assert 'NOTICE TO APPEAR' in client.get(f'/api/documents/{did}').json()['text']
    assert client.get(f'/api/cases/{cid}/plans').json()[0]['needs_review']
    assert client.post(f'/api/cases/{cid}/plans/{plan}/defence',json={'review_confirmed':True}).status_code==422
    assert client.get(f'/api/cases/{cid}/export').status_code==200
    assert client.post(url,json={'decision':'rejected'}).status_code==409
    with db.connect() as c:
        assert c.execute('SELECT COUNT(*) FROM entries WHERE case_id=?',(cid,)).fetchone()[0]==1
    assert client.get(f'/api/documents/{did}/pages/1/image').headers['content-type']=='image/png'
    assert client.post(f'/api/documents/{did}/pages/1/ocr',json={'languages':['../bad']}).status_code==422
    assert client.post(f'/api/documents/{did}/pages/2/ocr',json={}).status_code==404
