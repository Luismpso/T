import os
from config import WORK, PRISMA, PICO, TXT, OCR
import pandas as pd, re, json, os, time, urllib.parse, requests, xml.etree.ElementTree as ET
S=requests.Session(); S.headers['User-Agent']='slr-snowballing-script/1.0'
D=pd.read_pickle(os.path.join(WORK,'candidates_ta.pkl')); I=D[(D.status=='New')&(D.ta=='Included')].copy()
os.makedirs(os.path.join(WORK,'pdfs'),exist_ok=True)
nt=lambda t: re.sub(r'[^a-z0-9]','',str(t).lower())
out=[]
for i,r in I.iterrows():
    url=None; src=None
    doi=r.doi if isinstance(r.doi,str) else ''
    m=re.search(r'arxiv\.(\d{4}\.\d{4,5})',doi)
    if m: url=f'https://arxiv.org/pdf/{m.group(1)}'; src='arXiv (DOI)'
    if not url and doi:
        try:
            w=S.get('https://api.openalex.org/works/doi:'+urllib.parse.quote(doi)+'?select=best_oa_location,locations,open_access',timeout=30).json()
            for loc in [w.get('best_oa_location') or {}]+(w.get('locations') or []):
                p=(loc or {}).get('pdf_url') or ''
                if 'arxiv.org' in p: url=p.replace('/abs/','/pdf/'); src='arXiv (OpenAlex)'; break
            if not url:
                p=((w.get('best_oa_location') or {}).get('pdf_url'))
                if p: url=p; src='OA (OpenAlex)'
        except Exception: pass
    if not url:
        q='ti:"'+re.sub(r'[^\w\s-]',' ',str(r.title))[:180]+'"'
        try:
            x=S.get('https://export.arxiv.org/api/query?search_query='+urllib.parse.quote(q)+'&max_results=3',timeout=40).text
            root=ET.fromstring(x); ns={'a':'http://www.w3.org/2005/Atom'}
            for e in root.findall('a:entry',ns):
                t=e.find('a:title',ns).text
                if nt(t)[:50]==nt(r.title)[:50]:
                    aid=e.find('a:id',ns).text.split('/abs/')[-1]; url='https://arxiv.org/pdf/'+aid; src='arXiv (title)'; break
        except Exception: pass
        time.sleep(3)
    ok=False; fn=None
    if url:
        fn=os.path.join(WORK,'pdfs',f'{i}.pdf')
        if not os.path.exists(fn):
            try:
                b=S.get(url,timeout=60,headers={'User-Agent':'Mozilla/5.0'})
                if b.status_code==200 and b.content[:4]==b'%PDF': open(fn,'wb').write(b.content)
            except Exception: pass
        ok=os.path.exists(fn)
    out.append({'idx':i,'title':r.title,'year':r.year,'venue':r.venue,'doi':doi,'url':url,'src':src,'pdf':ok})
O=pd.DataFrame(out); O.to_pickle(os.path.join(WORK,'ft_sources.pkl'))
print('included:',len(O),'| with PDF:',O.pdf.sum()); print(O.src.value_counts(dropna=False).to_dict())
print(O[~O.pdf][['title','venue']].to_string()[:3500])
