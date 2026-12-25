import re,csv,io,json,html,time,urllib.request,urllib.parse
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)','Accept':'*/*'}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60) as r: return r.status,r.read(40_000_000).decode('utf-8-sig','replace')
    except Exception as e: return type(e).__name__+str(e)[:60],''
s,r=get('https://escs.opm.gov/escs-net/api/pbpub/download-data')
R=list(csv.DictReader(io.StringIO(r)))
for x in R:
    if x['Position Status']=='Filled' and (re.search(r'department of the (army|navy|air force)',x['Agency'],re.I) and x['Appointment Type']=='PAS' or re.search('trade rep|national security council|white house office|economic adv|drug control|energy dominance',x['Agency']+x['Organization'],re.I) and re.search(r'^(chief of staff|deputy|director|assistant to the president|press sec|chair|united states trade|chief agri|national sec)',x['Position Title'],re.I)): print('W|'+'|'.join([x['Agency'][:40],x['Organization'][:40],x['Position Title'][:90],x['First Name']+' '+x['Last Name'],x['Begin Date']]))
import urllib
for t in ('Political_appointments_of_the_second_Trump_administration',):
    s,w=get('https://en.wikipedia.org/w/index.php?action=raw&title='+t); print('WK',t,s,len(w)); 
    open('w.txt','w').write(w)
    for sec in re.split(r'\n==+',w):
        if re.match(r' ?(Department|Office|Executive|Cabinet|White)',sec): print('SEC',sec[:60].replace('\n',' '),len(sec))
    print(w[20000:23000])

def oe(h):
    s,t=get('https://publish.twitter.com/oembed?omit_script=1&url='+urllib.parse.quote('https://x.com/'+h)); return h,s,(re.search(r'Posts by (.*?)\\u003C',t) or re.search(r'Posts by (.{0,30})',t) or [0,''])[1]
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as p:
    for r in p.map(oe,['FBIDirectorKash', 'AAGDhillon', 'CBPCommissioner', 'DrOzCMS', 'NIHDirector_Jay', 'FDACommissioner', 'DrMakaryFDA', 'SecArmy', 'ArmySec', 'SECNAV', 'SecAF', 'SecAirForce', 'DepSecVaden', 'DepSecDabbar', 'DepSecDanly', 'DepSecBradbury', 'DepSecHughes', 'USTreasurer', 'USTreasurerBeach', 'UnderSecT', 'UnderSecArms', 'UnderSecM', 'UnderSecPolitical', 'PulteFHFA', 'Pulte', 'SteveFeinberg', 'DeputySecWar', 'USWREMichael', 'PressSec', 'KarolineLeavitt', 'SusieWiles', 'StephenM', 'howardlutnick', 'chrislandauusa', 'LandauUSA', 'DepSecDef', 'UnderSecHurley', 'USTreasury', 'IRSnews', 'FinCENnews', 'USOCC', 'usmint', 'FiscalService', 'BLMNational', 'USGS', 'OSMRE', 'forestservice', 'USDAForeignAg', 'USDA_AMS', 'usda_nass', 'USDA_ERS', 'USDA_FSA', 'USDA', 'CDCgov', 'US_FDA', 'CMSGov', 'NIH', 'HHSGov', 'fema', 'ICEgov', 'CBP', 'USCIS', 'TSA', 'CISAgov', 'DHSgov', 'NOAA', 'NIST', 'uscensusbureau', 'BISgov', 'TradeGov', 'NTIAgov', 'uspto', 'CommerceGov', 'BLS_gov', 'MSHA_DOL', 'OSHA_DOL', 'USDOL', 'EIAgov', 'NNSANews', 'ENERGY', 'FAANews', 'USDOTFHWA', 'NHTSAgov', 'USDOT', 'NatlParkService', 'USFWS', 'usbr', 'Interior', 'FBI', 'DEAHQ', 'ATFHQ', 'USMarshalsHQ', 'TheJusticeDept', 'StateDept', 'DeptofWar', 'USArmy', 'USNavy', 'HUDgov', 'usedgov', 'DeptVetAffairs', 'USTradeRep', 'WhiteHouse', 'OMBPress', 'SecretaryTurner', 'RussVought45', 'russvought', 'SecVetAffairs', 'SecMullinDHS', 'SecKennedy', 'DeputySecState', 'DepSecState', 'VADeputySec']): print('OE',*r)
