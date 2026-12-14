"""Fetch the Acts most useful for the initial litigation workspace and real judgments."""
from urllib.parse import quote
import re
from vigil import db
from vigil.corpus import API,fetch,ingest_item,item_pdfs,import_pdf,report

QUERIES=['Bharatiya Nyaya Sanhita','Bharatiya Nagarik Suraksha Sanhita','Bharatiya Sakshya Adhiniyam','Indian Penal Code','Code of Criminal Procedure','Indian Evidence Act','Hindu Marriage Act','Special Marriage Act','Dowry Prohibition Act','Protection of Women from Domestic Violence Act','Family Courts Act','Hindu Adoptions and Maintenance Act','Guardians and Wards Act','Legal Services Authorities Act','Advocates Act','Contempt of Courts Act','Right to Information Act','Code of Civil Procedure','Limitation Act','Information Technology Act']
JUDGMENTS=[
 ('sc-arnesh-kumar-2014','Arnesh Kumar v State of Bihar — 2 July 2014 (High Court archive)','https://www.aphc.gov.in/docs/imp_judgements/Arnesh%20Kumar%20Vs.%20State%20of%20Bihar.pdf'),
 ('sc-rajnesh-neha-2020-original','Rajnesh v Neha — 4 November 2020 (original Supreme Court judgment)','https://api.sci.gov.in/supremecourt/2018/37875/37875_2018_39_1501_24602_Judgement_04-Nov-2020.pdf'),
 ('sc-shahjahan-2025','Shahjahan v State of Uttar Pradesh — 2025 INSC 528','https://api.sci.gov.in/supremecourt/2018/42369/42369_2018_12_2_59169_Judgement_04-Feb-2025.pdf'),
 ('sc-kahkashan-kausar-2022','Kahkashan Kausar @ Sonam v State of Bihar — 8 February 2022','https://api.sci.gov.in/supremecourt/2020/25575/25575_2020_37_1501_33195_Judgement_08-Feb-2022.pdf'),
 ('sc-dara-lakshmi-2024','Dara Lakshmi Narayana v State of Telangana — 2024 INSC 953','https://api.sci.gov.in/supremecourt/2024/2447/2447_2024_8_1501_57746_Judgement_10-Dec-2024.pdf'),
]
def run():
 db.init()
 for sid,title,url in JUDGMENTS:
  try:
   import_pdf(sid,title,url,'JUDGMENT','Supreme Court of India')
   with db.connect() as c:c.execute("UPDATE sync_errors SET resolved_at=? WHERE scope=? AND resolved_at=''",(db.now(),sid))
  except Exception as e:
   with db.connect() as c:c.execute('INSERT INTO sync_errors(scope,error,created_at) VALUES(?,?,?)',(sid,str(e),db.now()))
   print('Judgment import failed:',title,str(e),flush=True)
 for q in QUERIES:
  try:
   result=fetch(f'{API}/discover/search/objects?scope=69a0c1fb-7b22-4481-b16a-1dc59b5d02e6&query={quote(q)}&size=10')
   items=[x['_embedded']['indexableObject'] for x in result['_embedded']['searchResult'].get('_embedded',{}).get('objects',[])]
   pattern=r'^(?:the\s+)?'+re.escape(q)+r'(?:\s*,|\s+\d{4}|$)'
   def match(i):
    collection=i.get('metadata',{}).get('dc.identifier.collection',[{'value':'item'}])[0]['value']
    if collection not in ('ACT','REPEAL_ACTS','SPENT_ACTS','item'):return False
    if not re.search(pattern,i.get('name') or '',re.I):return False
    year={'Indian Penal Code':'1860','Code of Criminal Procedure':'1973','Indian Evidence Act':'1872','Code of Civil Procedure':'1908'}.get(q)
    return not year or year in (i.get('name') or '')
   matches=[i for i in items if match(i)]
   if not matches:
    import json
    with db.connect() as c: local=c.execute("SELECT metadata,title FROM sources WHERE kind IN ('ACT','item','REPEAL_ACTS','SPENT_ACTS') AND jurisdiction='CENTRAL' AND title LIKE ?",('%'+q+'%',)).fetchall()
    matches=[json.loads(r['metadata']) for r in local if match(json.loads(r['metadata']))]
   if not matches:
    broader=fetch(f'{API}/discover/search/objects?scope=f467b316-98f0-4c08-a722-a2627e45bc19&query={quote(chr(34)+q+chr(34))}&size=100')
    candidates=[x['_embedded']['indexableObject'] for x in broader['_embedded']['searchResult'].get('_embedded',{}).get('objects',[])]
    matches=[i for i in candidates if match(i)]
   if not matches: raise ValueError('No matching central Act found for '+q)
   for i in matches:
    ingest_item(i)
    pdfs=item_pdfs(i['uuid'])
    if not pdfs: raise ValueError('No original PDF attached to '+i['name'])
    for name,url in pdfs: import_pdf(i['uuid'],i['name'],url)
   with db.connect() as c:
    c.execute("UPDATE sync_errors SET resolved_at=? WHERE scope IN (?,?) AND resolved_at=''",(db.now(),q,q.removesuffix(' Act')))
  except Exception as e:
   with db.connect() as c:c.execute('INSERT INTO sync_errors(scope,error,created_at) VALUES(?,?,?)',(q,str(e),db.now()))
   print('Act import failed:',q,str(e),flush=True)
 report()

if __name__=='__main__':run()
