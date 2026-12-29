import os
from config import WORK, PRISMA, PICO, TXT, OCR
import json, os, re, time, urllib.parse
import requests, pandas as pd
S=requests.Session(); S.headers['User-Agent']='slr-snowballing-script/1.0'
C=os.path.join(WORK,'cache'); os.makedirs(C,exist_ok=True)
def get(url, key, tries=6):
    p=os.path.join(C,key+'.json')
    if os.path.exists(p): return json.load(open(p))
    for i in range(tries):
        try:
            r=S.get(url,timeout=40)
            if r.status_code==429 or r.status_code>=500: time.sleep(2+3*i); continue
            d=r.json() if r.status_code==200 else {'_status':r.status_code}
            json.dump(d,open(p,'w')); return d
        except Exception:
            time.sleep(2+2*i)
    return {'_status':'fail'}
sc=pd.read_excel(PRISMA, sheet_name='Screening'); ex=pd.read_excel(PICO, sheet_name='Data_Extraction')
inc=sc.set_index('Study_ID').loc[ex.Study_ID].reset_index()
seeds=[]
for _,r in inc.iterrows():
    doi=str(r.DOI).strip().lower() if isinstance(r.DOI,str) and r.DOI.strip() else None
    oa=None
    if doi:
        d=get('https://api.openalex.org/works/doi:'+urllib.parse.quote(doi),'oa_doi_'+re.sub(r'\W','_',doi))
        if d.get('id'): oa=d
    if oa is None:
        q=urllib.parse.quote(re.sub(r'[^\w\s-]',' ',r.Title)[:200])
        d=get(f'https://api.openalex.org/works?search={q}&per-page=3','oa_t_'+r.Study_ID)
        for w in d.get('results',[]):
            t1=re.sub(r'\W','',(w.get('title') or '').lower()); t2=re.sub(r'\W','',r.Title.lower())
            if t1 and (t1==t2 or t1[:60]==t2[:60]): oa=w; break
    seeds.append({'Study_ID':r.Study_ID,'doi':doi,'title':r.Title,'oa_id':oa['id'].split('/')[-1] if oa else None,
                  'oa_refs':len(oa.get('referenced_works',[])) if oa else None,'oa_cited':oa.get('cited_by_count') if oa else None})
sd=pd.DataFrame(seeds); sd.to_pickle(os.path.join(WORK,'seeds.pkl'))
print(sd.oa_id.notna().sum(),'of',len(sd),'found in OpenAlex; with refs:',(sd.oa_refs>0).sum(),'; total cited_by:',sd.oa_cited.sum())
print(sd[sd.oa_id.isna()][['Study_ID','title']].to_string()[:1500])
