from pathlib import Path
import requests,concurrent.futures,pymupdf,json,hashlib
out=Path('tmp/authority-verification');out.mkdir(parents=True,exist_ok=True)
urls={
'rajnesh':'https://api.sci.gov.in/supremecourt/2018/37875/37875_2018_39_1501_24602_Judgement_04-Nov-2020.pdf',
'crpc':'https://www.indiacode.nic.in/bitstream/123456789/15272/1/the_code_of_criminal_procedure%2C_1973.pdf',
'bnss':'https://www.indiacode.nic.in/bitstream/123456789/20099/1/a2023-46.pdf',
'hma':'https://www.indiacode.nic.in/bitstream/123456789/12232/1/the_hindu_marriage_act%2C_1955.pdf',
'maintenance2025':'https://api.sci.gov.in/supremecourt/2018/42369/42369_2018_12_2_59169_Judgement_04-Feb-2025.pdf'}
def get(pair):
 name,url=pair
 try:
  r=requests.get(url,timeout=(15,45));r.raise_for_status();assert r.content.startswith(b'%PDF')
  (out/(name+'.pdf')).write_bytes(r.content)
  with pymupdf.open(stream=r.content,filetype='pdf') as d:pages=[p.get_text() for p in d]
  (out/(name+'.txt')).write_text('\n\n'.join(f'PAGE {i+1}\n{p}' for i,p in enumerate(pages)),encoding='utf-8')
  hits=[{'page':i+1,'text':p} for i,p in enumerate(pages) if any(t in ' '.join(p.lower().split()) for t in ['four to six months','sixty days','within a period of 6 months','21b.','531.'])]
  result={'url':url,'sha256':hashlib.sha256(r.content).hexdigest(),'pages':len(pages),'hits':hits}
  (out/(name+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
  print(name,len(pages),'pages; matches',[h['page'] for h in hits],flush=True)
 except Exception as e: print(name,type(e).__name__,str(e),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(get,urls.items()))
