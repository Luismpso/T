import os
from config import WORK, PRISMA, PICO, TXT, OCR
import json, os, re, time, urllib.parse, sys
import requests, pandas as pd
S=requests.Session(); S.headers['User-Agent']='slr-snowballing-script/1.0'
C=os.path.join(WORK,'cache')
def get(url, key, tries=7, pause=0):
    p=os.path.join(C,re.sub(r'[^\w.-]','_',key)[:180]+'.json')
    if os.path.exists(p): return json.load(open(p))
    for i in range(tries):
        try:
            time.sleep(pause)
            r=S.get(url,timeout=40)
            if r.status_code==429 or r.status_code>=500: time.sleep(3+4*i); continue
            d=r.json() if r.status_code==200 else {'_status':r.status_code}
            json.dump(d,open(p,'w')); return d
        except Exception:
            time.sleep(2+2*i)
    return {'_status':'fail'}
SEL='id,doi,title,publication_year,type,primary_location,authorships,abstract_inverted_index,referenced_works'
def ab(inv):
    if not inv: return ''
    pos=[(i,w) for w,ii in inv.items() for i in ii]; return ' '.join(w for i,w in sorted(pos))
def rec(w,src):
    loc=(w.get('primary_location') or {}); s=(loc.get('source') or {})
    return {'oa_id':w['id'].split('/')[-1],'doi':(w.get('doi') or '').replace('https://doi.org/','').lower() or None,'title':w.get('title') or '',
            'year':w.get('publication_year'),'type':w.get('type'),'venue':s.get('display_name') or '',
            'authors':'; '.join(a['author']['display_name'] for a in (w.get('authorships') or [])[:8]),'abstract':ab(w.get('abstract_inverted_index')),'via':src}
sd=pd.read_pickle(os.path.join(WORK,'seeds.pkl'))
seedw={}
for _,s in sd.iterrows():
    d={}
    if isinstance(s.doi,str):
        p=os.path.join(C,'oa_doi_'+re.sub(r'\W','_',s.doi)+'.json')
        if os.path.exists(p): d=json.load(open(p))
    if not d.get('id'):
        d=json.load(open(os.path.join(C,'oa_t_'+s.Study_ID+'.json')))
        d=[w for w in d['results'] if w['id'].endswith(s.oa_id)][0]
    seedw[s.Study_ID]=d
links=[]   # (seed, direction, oa_id)
recs={}
# forward (OpenAlex)
for sid,w in seedw.items():
    wid=w['id'].split('/')[-1]; cursor='*'; n=0
    while cursor:
        d=get(f'https://api.openalex.org/works?filter=cites:{wid}&per-page=200&cursor={urllib.parse.quote(cursor)}&select={SEL}',f'oa_cites_{wid}_{n}')
        for x in d.get('results',[]): r=rec(x,'OpenAlex'); recs[r['oa_id']]=r; links.append((sid,'Forward',r['oa_id']))
        cursor=(d.get('meta') or {}).get('next_cursor') if d.get('results') else None; n+=1
        if n>20: break
# backward (OpenAlex referenced_works)
allrefs=sorted({r.split('/')[-1] for w in seedw.values() for r in w.get('referenced_works',[])})
for i in range(0,len(allrefs),50):
    chunk=allrefs[i:i+50]
    d=get(f'https://api.openalex.org/works?filter=openalex_id:{"|".join(chunk)}&per-page=50&select={SEL}',f'oa_batch_{i}')
    for x in d.get('results',[]): r=rec(x,'OpenAlex'); recs.setdefault(r['oa_id'],r)
for sid,w in seedw.items():
    for r in w.get('referenced_works',[]): links.append((sid,'Backward',r.split('/')[-1]))
pd.DataFrame(links,columns=['seed','direction','oa_id']).to_pickle(os.path.join(WORK,'links_oa.pkl'))
pd.DataFrame(recs.values()).to_pickle(os.path.join(WORK,'recs_oa.pkl'))
L=pd.DataFrame(links,columns=['seed','direction','oa_id'])
print('links:',L.groupby('direction').size().to_dict(),'| unique works:',L.groupby('direction').oa_id.nunique().to_dict(),'| records fetched:',len(recs))
