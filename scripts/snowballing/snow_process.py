import os
from config import WORK, PRISMA, PICO, TXT, OCR
import re, json, os, time, urllib.parse, requests, pandas as pd, numpy as np
S=requests.Session(); S.headers['User-Agent']='slr-snowballing-script/1.0'
C=os.path.join(WORK,'cache')
def get(url,key,tries=6):
    p=os.path.join(C,re.sub(r'[^\w.-]','_',key)[:180]+'.json')
    if os.path.exists(p): return json.load(open(p))
    for i in range(tries):
        try:
            r=S.get(url,timeout=40)
            if r.status_code==429 or r.status_code>=500: time.sleep(2+3*i); continue
            d=r.json() if r.status_code==200 else {'_status':r.status_code}
            json.dump(d,open(p,'w')); return d
        except Exception: time.sleep(2+2*i)
    return {'_status':'fail'}
LLM=re.compile(r"\b(llms?|large[- ]language[- ]models?|language[- ]models?|foundation[- ]models?|chatgpt|gpt[-\w.]*|"
    r"generative|genai|agentic|ai[- ]agents?|llm[- ]agents?|language[- ]agents?|reasoning[- ]models?|"
    r"retrieval[- ]augmented|rag|pre-?train\w*|natural[- ]language)\b", re.I)
nt=lambda t: re.sub(r'[^a-z0-9]','',(t or '').lower())
def ab(inv):
    if not inv: return ''
    pos=[(i,w) for w,ii in inv.items() for i in ii]; return ' '.join(w for i,w in sorted(pos))
sc=pd.read_excel(PRISMA, sheet_name='Screening')
db_doi={str(d).lower().strip():sid for d,sid in zip(sc.DOI,sc.Study_ID) if isinstance(d,str) and d.strip()}
db_t={nt(t):sid for t,sid in zip(sc.Title,sc.Study_ID) if len(nt(t))>=20}
seeds=set(pd.read_excel(PICO, sheet_name='Data_Extraction').Study_ID)
# ---- pools
oa=pd.read_pickle(os.path.join(WORK,'recs_oa.pkl')).set_index('oa_id')
L=pd.read_pickle(os.path.join(WORK,'links_oa.pkl'))
cand={}   # key -> record
def key_of(doi,title):
    if isinstance(doi,str) and doi: return 'doi:'+doi.lower()
    return 't:'+nt(title)[:90]
tkey={}  # normalized title -> key
def add(rec,seed,direction,via):
    k=key_of(rec.get('doi'),rec.get('title'))
    t90=nt(rec.get('title'))[:90]
    if k not in cand and t90 in tkey: k=tkey[t90]
    if k not in cand:
        cand[k]=dict(rec); cand[k]['seeds']=set(); cand[k]['dirs']=set(); cand[k]['vias']=set()
        if t90: tkey[t90]=k
    c=cand[k]
    for f in ('abstract','venue','authors','year','doi','type'):
        if not c.get(f) and rec.get(f): c[f]=rec[f]
    c['seeds'].add(seed); c['dirs'].add(direction); c['vias'].add(via)
missing_oa=0
for _,l in L.iterrows():
    if l.oa_id not in oa.index: missing_oa+=1; continue
    r=oa.loc[l.oa_id].to_dict(); r['oa_id']=l.oa_id
    add(r,l.seed,l.direction,'OpenAlex')
s2=pd.read_pickle(os.path.join(WORK,'s2_forward.pkl'))
for _,r in s2.iterrows(): add(r.to_dict(),r.seed,'Forward','Semantic Scholar')
# ---- PDF references: match to known titles or resolve
pdf=pd.read_pickle(os.path.join(WORK,'pdfrefs.pkl'))
known=[(t,k) for t,k in tkey.items() if len(t)>=25]+[(t,'DB:'+sid) for t,sid in db_t.items() if len(t)>=25]
unres=[]; matched=0
for _,r in pdf.iterrows():
    nr=nt(r.ref); hit=None
    for t,k in known:
        if t[:60] in nr: hit=k; break
    if hit:
        matched+=1
        if hit.startswith('DB:'):
            sid=hit[3:]; row=sc[sc.Study_ID==sid].iloc[0]
            add({'doi':row.DOI if isinstance(row.DOI,str) else None,'title':row.Title,'year':row.Year,'venue':row.Venue,'authors':row.Authors,'abstract':row.Abstract},r.seed,'Backward','PDF')
        else:
            cand[hit]['seeds'].add(r.seed); cand[hit]['dirs'].add('Backward'); cand[hit]['vias'].add('PDF')
        continue
    yrs=[int(y) for y in re.findall(r'\b(19[5-9]\d|20[0-2]\d)\b',r.ref)]
    yr=max(yrs) if yrs else None
    if (yr is None or yr>=2019) and LLM.search(r.ref): unres.append((r.seed,r.ref,yr))
# resolve unmatched LLM-related refs via OpenAlex search
resolved=0; unresolved=[]
for seed,ref,yr in unres:
    m=re.search(r'[“"](.{15,220}?)[,.]?[”"]',ref)
    q=m.group(1) if m else re.sub(r'^.*?\((?:19|20)\d\d[a-z]?\)\.?\s*','',ref)[:200]
    if not m and q==ref[:200]:
        m2=re.search(r'\b(?:19|20)\d\d\.\s+(.{15,200}?)\.\s',ref); q=m2.group(1) if m2 else ref[:200]
    d=get('https://api.openalex.org/works?search='+urllib.parse.quote(re.sub(r'[^\w\s-]',' ',q))+'&per-page=3&select=id,doi,title,publication_year,type,primary_location,authorships,abstract_inverted_index','oa_res_'+nt(q)[:80])
    hit=None
    for w in d.get('results',[]) or []:
        tw=nt(w.get('title'))
        if len(tw)>=20 and (tw[:50] in nt(ref) or nt(q)[:50] in tw): hit=w; break
    if hit:
        loc=(hit.get('primary_location') or {}); s=(loc.get('source') or {})
        rec={'oa_id':hit['id'].split('/')[-1],'doi':(hit.get('doi') or '').replace('https://doi.org/','').lower() or None,'title':hit.get('title'),'year':hit.get('publication_year'),
             'type':hit.get('type'),'venue':s.get('display_name') or '','authors':'; '.join(a['author']['display_name'] for a in (hit.get('authorships') or [])[:8]),'abstract':ab(hit.get('abstract_inverted_index'))}
        add(rec,seed,'Backward','PDF'); resolved+=1
    else:
        unresolved.append((seed,ref,yr))
        add({'doi':None,'title':q[:250],'year':yr,'venue':'','authors':'','abstract':'','ref_string':ref},seed,'Backward','PDF (not resolved)')
# ---- classify
rows=[]
for k,c in cand.items():
    doi=(c.get('doi') or '').lower() if isinstance(c.get('doi'),str) else ''
    dup=db_doi.get(doi) or db_t.get(nt(c.get('title')))
    if not dup:
        for t,sid in db_t.items():
            if len(t)>=40 and t[:60]==nt(c.get('title'))[:60]: dup=sid; break
    y=c.get('year'); y=int(y) if isinstance(y,(int,float,np.integer)) and not pd.isna(y) else None
    text=f"{c.get('title','')} {c.get('abstract','')} {c.get('ref_string','')}"
    rule=''; dec=''; code=''
    if dup in seeds: status='Included study (seed)'
    elif dup: status='Duplicate of database record'
    else:
        status='New'
        tl=(c.get('title') or '')
        if y is not None and y<2019: rule='year<2019'; dec='Excluded'; code='EXC_TECH'
        elif re.match(r'^(preface|foreword|introduction to the|proceedings of|front matter|editorial)',tl,re.I) or (c.get('type') in ('paratext','editorial','erratum')): rule='front matter'; dec='Excluded'; code='EXC_TYPE'
        elif not LLM.search(text): rule='no LLM term'; dec='Excluded'; code='EXC_TECH'
    rows.append({'key':k,'title':c.get('title'),'year':y,'authors':c.get('authors',''),'venue':c.get('venue',''),'doi':doi or None,'type':c.get('type',''),
                 'abstract':c.get('abstract',''),'ref_string':c.get('ref_string',''),'direction':' + '.join(sorted(c['dirs'])),'seeds':', '.join(sorted(c['seeds'])),
                 'via':', '.join(sorted(c['vias'])),'status':status,'dup_of':dup or '','rule':rule,'ta':dec,'code':code})
D=pd.DataFrame(rows); D.to_pickle(os.path.join(WORK,'candidates.pkl'))
print('OA links missing records:',missing_oa,'| PDF refs matched:',matched,'| LLM refs unmatched:',len(unres),'resolved:',resolved,'unresolved:',len(unresolved))
print('candidates:',len(D)); print(D.status.value_counts().to_dict()); print(D[D.status=='New'].rule.replace('', 'TO SCREEN').value_counts().to_dict())
print(D[D.status=='New'].direction.value_counts().to_dict())
