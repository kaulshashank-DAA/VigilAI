from pathlib import Path
import requests
from concurrent.futures import ThreadPoolExecutor

urls = {
 'central':'https://indiacode.gov.in/server/api/core/communities/f467b316-98f0-4c08-a722-a2627e45bc19/collections?size=100',
 'central_search':'https://indiacode.gov.in/server/api/discover/search/objects?scope=f467b316-98f0-4c08-a722-a2627e45bc19&size=100',
}
def run(pair):
 k,u=pair
 try:
  r=requests.get(u,timeout=60); Path('tmp',k+('.pdf' if r.content.startswith(b'%PDF') else '.txt')).write_bytes(r.content)
  print(k,r.status_code,r.headers.get('content-type'),len(r.content),r.url,flush=True)
 except Exception as e: print(k,str(e),flush=True)
with ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(run,urls.items()))
