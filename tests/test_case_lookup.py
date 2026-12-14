import pytest,requests
from tests.test_workflows import client,matter
from vigil import case_lookup as lookup
from vigil.workspace_tools import Workspace

CNR='ZZZZ000000000001'

def response(monkeypatch,content,status=200,kind='text/html'):
    class Response:
        status_code=status
        headers={'Content-Type':kind}
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def iter_content(self,size):yield content
    def get(self,url,**kwargs):
        assert url=='https://ecourtsindia.com/cnr/'+CNR
        assert kwargs['allow_redirects'] is False
        return Response()
    monkeypatch.setattr(requests.Session,'get',get)

def test_cnr_page_is_labelled_and_bounded(client,monkeypatch):
    cid=matter(client)
    client.put(f'/api/cases/{cid}/ecourts',json={'cnr':CNR})
    response(monkeypatch,('<main>'+CNR+'<script>hidden script</script>'+'Case text '*2000+'</main>').encode())
    workspace=Workspace(cid)
    assert workspace.call('matter_context',{})['ecourts_cnr']==CNR
    result=workspace.call('lookup_case_record',{'cnr':CNR})
    assert result['status']=='retrieved' and 'third-party' in result['source_type']
    assert len(result['text'])==12000 and result['next_offset']==12000
    assert 'hidden script' not in result['text'] and len(result['sha256'])==64
    assert workspace.references and 'unverified' in result['case_match']

@pytest.mark.parametrize('status',[302,403,404,429,500])
def test_access_failure_is_not_a_case_record(monkeypatch,status):
    response(monkeypatch,CNR.encode(),status)
    result=lookup.lookup(CNR)
    assert result['status']=='unavailable' and 'text' not in result

def test_challenge_and_unmatched_pages_not_case_records(monkeypatch):
    for body in [b'<main>Verify you are human</main>',b'<main>Different case</main>']:
        response(monkeypatch,body)
        assert lookup.lookup(CNR)['status']=='unverified_page'

def test_cnr_cannot_be_an_arbitrary_url(client,monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('Must not make network request')
    monkeypatch.setattr(requests.Session,'get',forbidden)
    with pytest.raises(ValueError):Workspace(matter(client)).call('lookup_case_record',{'cnr':'https://127.0.0.1/'})

def test_network_failure_and_download_limit(monkeypatch):
    def failed(*args,**kwargs):raise requests.Timeout()
    monkeypatch.setattr(requests.Session,'get',failed)
    assert lookup.lookup(CNR)['status']=='unavailable'
    response(monkeypatch,b'x'*(lookup.MAX_BYTES+1))
    with pytest.raises(ValueError,match='2 MB'):lookup.lookup(CNR)
