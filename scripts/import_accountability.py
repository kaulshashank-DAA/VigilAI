from vigil import db
from vigil.corpus import import_pdf,report

SOURCES=[
 ('delhi-spuwac-standing-order-04-2024','Delhi Police SPUWAC Standing Order 04/2024','https://delhipolice.gov.in/StandingOrderFiles/84625_SPUWAC-04-2024.pdf','PROCEDURE','Delhi Police SPUWAC'),
 ('sc-arnesh-kumar-2014','Arnesh Kumar v State of Bihar — 2 July 2014 (High Court archive)','https://www.aphc.gov.in/docs/imp_judgements/Arnesh%20Kumar%20Vs.%20State%20of%20Bihar.pdf','JUDGMENT','Supreme Court of India'),
 ('law-commission-report-195','Law Commission Report 195 — Judges (Inquiry) Bill, 2005; includes Restatement of Values of Judicial Life','https://cdnbbsr.s3waas.gov.in/s3ca0daec69b5adc880fb464895726dbdf/uploads/2022/08/2022081013-1.pdf','COMMISSION_REPORT','India — report, not enacted law'),
 ('sc-social-action-forum-2018','Social Action Forum for Manav Adhikar v Union of India — 14 September 2018','https://api.sci.gov.in/supremecourt/2014/40984/40984_2014_Judgement_14-Sep-2018.pdf','JUDGMENT','Supreme Court of India'),
]
def run():
 db.init()
 for sid,title,url,kind,jurisdiction in SOURCES:
  try:
   import_pdf(sid,title,url,kind,jurisdiction)
   with db.connect() as c:c.execute("UPDATE sync_errors SET resolved_at=? WHERE scope=?",(db.now(),sid))
  except Exception as e:
   with db.connect() as c:c.execute('INSERT INTO sync_errors(scope,error,created_at) VALUES(?,?,?)',(sid,str(e),db.now()))
   print('Source unavailable:',sid,str(e),flush=True)
 report()
if __name__=='__main__':run()
