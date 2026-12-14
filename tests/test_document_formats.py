import io,zipfile,pymupdf
from tests.test_workflows import client,matter

def word(xml):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('word/document.xml',xml)
    return out.getvalue()

def test_docx_preserves_bytes_and_discloses_no_page_mapping(client):
    cid=matter(client)
    original=word('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Original statement requiring review.</w:t></w:r></w:p></w:body></w:document>')
    r=client.post(f'/api/cases/{cid}/documents',files={'file':('statement.docx',original)})
    assert r.status_code==200,r.text
    assert r.json()['status']=='unpaginated_docx_review_required'
    did=r.json()['id'];text=client.get(f'/api/documents/{did}').json()['text']
    assert 'not a physical Word page' in text and 'Original statement' in text
    assert client.get(f'/api/documents/{did}/original').content==original
    dangerous=word('<!DOCTYPE x [<!ENTITY ext SYSTEM "file:///secret">]><x>&ext;</x>')
    assert client.post(f'/api/cases/{cid}/documents',files={'file':('unsafe.docx',dangerous)}).status_code==422

def test_image_upload_ocr_and_original_preservation(client):
    cid=matter(client);pdf=pymupdf.open();p=pdf.new_page();p.insert_text((50,60),'APPEARANCE NOTICE TEST',fontsize=18)
    original=p.get_pixmap(dpi=150).tobytes('png')
    r=client.post(f'/api/cases/{cid}/documents',files={'file':('notice.png',original)})
    assert r.status_code==200,r.text
    did=r.json()['id'];assert r.json()['status']=='needs_ocr_or_review'
    proposal=client.post(f'/api/documents/{did}/pages/1/ocr',json={'languages':['eng']})
    assert proposal.status_code==200,proposal.text
    assert 'APPEARANCE NOTICE' in proposal.json()['candidate']
    assert client.get(f'/api/documents/{did}/original').content==original
    assert client.get(f'/api/documents/{did}/pages/1/image').status_code==200
    assert client.post(f'/api/cases/{cid}/documents',files={'file':('bad.png',b'not an image')}).status_code==422
