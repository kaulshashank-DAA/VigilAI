"""Seed reviewed holdings only from the exact official PDF bytes inspected."""
from vigil import db
from vigil.precedents import PrecedentIn,insert_precedent
import json

RAJNESH='sc-rajnesh-neha-2020-original'
SEEDS=[
 dict(source_id=RAJNESH,sha256='78f4944d670ad67510ec2f3ef98b8b15d5367b6df013182af3a646ee79a83307',page=37,
  citation='Rajnesh v Neha, (2021) 2 SCC 324',court='Supreme Court of India',decision_date='2020-11-04',bench='Indu Malhotra and R. Subhash Reddy JJ.',
  issues='Interim maintenance; disclosure affidavits; time for reasoned decision',paragraph='Part B-II(j), PDF pages 36-37; reported paragraph 72.10',
  quote='order, within a period of four to six months at the latest, after the Affidavits of Disclosure have been filed before the court.',
  material_facts='The appeal arose from interim maintenance for a wife and minor son under Section 125 CrPC. The Court also issued general maintenance guidelines after considering systemic delay and disclosure practices.',
  holding='Courts must endeavour to decide interim-maintenance applications by a reasoned order within four to six months after disclosure affidavits are filed.',
  limitations='This concerns interim maintenance, not a universal six-month deadline for final disposal. Read the preceding page, affidavit exceptions, and the separate statutory sixty-day target from service. Verify the applicable procedural regime.'),
 dict(source_id=RAJNESH,sha256='78f4944d670ad67510ec2f3ef98b8b15d5367b6df013182af3a646ee79a83307',page=6,
  citation='Rajnesh v Neha, (2021) 2 SCC 324',court='Supreme Court of India',decision_date='2020-11-04',bench='Indu Malhotra and R. Subhash Reddy JJ.',
  issues='Final maintenance disposal; case-specific expedition direction',paragraph='Part A, directions clause (d), PDF page 6',
  quote='The proceedings for payment of interim maintenance u/S. 125 Cr.P.C. have been pending between the parties for a period of over 7 years now.',
  material_facts='Maintenance proceedings between these parties had been pending for more than seven years. The substantive petition identified by the Court was E-443/2013 before the Family Court, Nagpur.',
  holding='The Court directed the Family Court to decide that substantive application within six months from the judgment.',
  limitations='The operative direction identifies a particular petition. It may inform a reasoned request for expedition, but does not itself impose the same final-disposal deadline in every other Section 125 case.'),
 dict(source_id='sc-shahjahan-2025',sha256='1f372427500c6e6ee269612bba705508477fab6f24b3a49880b9907e1c9d0ad0',page=11,
  citation='Shahjahan v State of Uttar Pradesh, 2025 INSC 528',court='Supreme Court of India',decision_date='2025-02-04',bench='Sudhanshu Dhulia and Ahsanuddin Amanullah JJ.',
  issues='Section 125 maintenance; effective date; Rajnesh applied to older orders',paragraph='Paragraph 18, PDF pages 11-12',
  quote='the law would entail that maintenance should be reckoned as awarded from the date of filing of the application in this behalf.',
  material_facts='The wife challenged denial of her maintenance by the Family Court and dismissal of her revision. The Court considered the parties and children, and applied Rajnesh although the challenged orders predated it.',
  holding='Maintenance was awarded from the application date; the Court also specified the treatment of children and payment of arrears on the facts before it.',
  limitations='This is not a universal six-month disposal rule. The quantum and arrears-payment direction are case-specific. Application-date liability may be adverse to a person contesting maintenance and must not be omitted. The judgment bears 4 February 2025 at its conclusion; its digital signature is dated 22 April 2025.')
]

SEEDS.extend([
 dict(source_id='sc-arnesh-kumar-2014',sha256='f2cf583abca63039b7becd6af0fbb5add6ae3e99078ec7ae9a530ce089dfe66b',page=14,
  citation='Arnesh Kumar v State of Bihar, [2014] 8 SCR 128',court='Supreme Court of India',decision_date='2014-07-02',bench='Chandramauli Kr. Prasad and Pinaki Chandra Ghose JJ.',
  issues='Section 498A; arrest safeguards; Section 41 CrPC necessity and reasons',paragraph='SCR paragraph 14, direction (1), PDF page 14 / SCR page 141',
  quote='All the State Governments to instruct its police officers not to automatically arrest when a case under Section 498-A of the IPC is registered but to satisfy themselves about the necessity for arrest',
  material_facts='The appellant faced allegations under Section 498A and the Dowry Prohibition Act and sought anticipatory bail. The Court addressed unnecessary arrests and mechanical authorisation of detention.',
  holding='Registration of a Section 498A case does not itself justify automatic arrest; police must examine statutory necessity, and detention requires judicial scrutiny.',
  limitations='This is an arrest-safeguards decision, not a finding that every matrimonial allegation is false, an immunity from lawful arrest, or a rule requiring acquittal. Verify the governing CrPC/BNSS provision and facts.',
  treatment='Social Action Forum for Manav Adhikar v Union of India (14 September 2018), paragraph 38, expressly directs investigating officers to follow Arnesh Kumar. Later treatment has not been exhaustively verified.'),
 dict(source_id='sc-kahkashan-kausar-2022',sha256='381780dccb8916702deb368d243faa75e7e11408bed32ead6a461f2e590c02e8',page=13,
  citation='Kahkashan Kausar @ Sonam v State of Bihar, Criminal Appeal 195 of 2022',court='Supreme Court of India',decision_date='2022-02-08',
  issues='Section 498A; quashing; omnibus allegations against relatives; specific attributed roles',paragraph='Paragraph 19, PDF pages 12-13',
  quote='However, as far as the Appellants are concerned, the allegations made against them being general and omnibus, do not warrant prosecution.',
  material_facts='Relatives challenged prosecution founded on general allegations without an attributed specific role. The husband had not appealed the High Court order, and the Court expressly did not examine the veracity of allegations against him.',
  holding='The Court found the general and omnibus allegations insufficient to warrant prosecution of those appellants and set aside the challenged order on the facts examined.',
  limitations='The express limitation concerning the husband is important. Compare each accused person, pleaded act, date, corroboration and procedural stage. Specific supported allegations may distinguish the case; family relationship alone does not establish entitlement to quashing.'),
 dict(source_id='sc-social-action-forum-2018',sha256='9444c490e42f19242fadb8e9e4ad9b2687486923db4d1714449bc1209e753a79',page=34,
  citation='Social Action Forum for Manav Adhikar v Union of India, WP(C) 73 of 2015',court='Supreme Court of India',decision_date='2018-09-14',
  issues='Section 498A; limits on extra-statutory family welfare committees; treatment of Rajesh Sharma',paragraph='Paragraphs 38-40, PDF page 34',
  quote='In view of the aforesaid premises, the direction contained in paragraph 19(i) as a whole is not in accord with the statutory framework',
  material_facts='The Court examined the directions issued in Rajesh Sharma, including Family Welfare Committees and the procedure for dealing with Section 498A complaints and settlements.',
  holding='The Family Welfare Committee directions were held inconsistent with the statutory framework; the Court retained the requirement to follow established arrest safeguards and addressed the High Court route for settlements.',
  limitations='Do not propose a mandatory committee or blanket investigative restraint by citing the superseded Rajesh Sharma directions. This does not remove statutory arrest safeguards or establish the merits of any individual complaint.',
  treatment='This judgment itself modifies specified directions in Rajesh Sharma and endorses the named arrest-safeguard decisions. Its own subsequent treatment remains to be checked.')
])

def run():
 db.init();added=0
 with db.connect() as c:
  for seed in SEEDS:
   s=dict(seed);sha=s.pop('sha256')
   f=c.execute('SELECT id FROM files WHERE source_id=? AND sha256=?',(s['source_id'],sha)).fetchone()
   if not f:continue
   exists=False
   for row in c.execute('SELECT details FROM precedents WHERE source_id=? AND source_hash=?',(s['source_id'],sha)):
    if json.loads(row[0])['paragraph']==s['paragraph']:exists=True;break
   if exists:continue
   insert_precedent(c,PrecedentIn(**s,file_id=f[0],original_reviewed=True));added+=1
 print(f'Precedent holdings added: {added}',flush=True)
 return added

if __name__=='__main__':run()
