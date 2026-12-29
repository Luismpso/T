import os
from config import WORK, PRISMA, PICO, TXT, OCR
import json, os, re, time, urllib.parse, requests, pandas as pd
S=requests.Session(); S.headers['User-Agent']='slr-snowballing-script/1.0'
C=os.path.join(WORK,'cache')
def get(url,key,tries=8):
    p=os.path.join(C,re.sub(r'[^\w.-]','_',key)[:180]+'.json')
    if os.path.exists(p): return json.load(open(p))
    for i in range(tries):
        time.sleep(1.2)
        try:
            r=S.get(url,timeout=40)
            if r.status_code==429 or r.status_code>=500: time.sleep(4+5*i); continue
            d=r.json() if r.status_code in (200,404) else {'_status':r.status_code}
            if r.status_code==404: d={'_status':404}
            json.dump(d,open(p,'w')); return d
        except Exception: time.sleep(3+2*i)
    return {'_status':'fail'}
sd=pd.read_pickle(os.path.join(WORK,'seeds.pkl'))
F='title,year,externalIds,abstract,venue,authors,publicationTypes'
rows=[]; found=0
for _,s in sd.iterrows():
    pid=None
    if isinstance(s.doi,str):
        d=get(f'https://api.semanticscholar.org/graph/v1/paper/DOI:{urllib.parse.quote(s.doi)}?fields=paperId,title','s2_doi_'+s.doi)
        pid=d.get('paperId')
    if not pid:
        q=urllib.parse.quote(s.title[:250])
        d=get(f'https://api.semanticscholar.org/graph/v1/paper/search/match?query={q}&fields=paperId,title','s2_match_'+s.Study_ID)
        dd=(d.get('data') or [{}])[0]
        if dd.get('paperId') and re.sub(r'\W','',dd.get('title','').lower())[:50]==re.sub(r'\W','',s.title.lower())[:50]: pid=dd['paperId']
    if not pid: continue
    found+=1
    d=get(f'https://api.semanticscholar.org/graph/v1/paper/{pid}/citations?fields={F}&limit=1000','s2_cit_'+pid)
    for c in d.get('data',[]) or []:
        p=c.get('citingPaper') or {}
        if not p.get('title'): continue
        ext=p.get('externalIds') or {}
        rows.append({'seed':s.Study_ID,'direction':'Forward','title':p['title'],'year':p.get('year'),'doi':(ext.get('DOI') or '').lower() or (('10.48550/arxiv.'+ext['ArXiv'].lower()) if ext.get('ArXiv') else None),
                     'venue':p.get('venue') or '','authors':'; '.join(a.get('name','') for a in (p.get('authors') or [])[:8]),'abstract':p.get('abstract') or '','type':','.join(p.get('publicationTypes') or []),'via':'SemanticScholar'})
pd.DataFrame(rows).to_pickle(os.path.join(WORK,'s2_forward.pkl'))
print('S2 seeds found:',found,'| citing links:',len(rows),'| unique titles:',len({re.sub(r"\W","",r["title"].lower()) for r in rows}))
