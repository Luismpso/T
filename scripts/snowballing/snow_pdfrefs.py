import os
from config import WORK, PRISMA, PICO, TXT, OCR
import re, glob, os, pandas as pd, json
ex=pd.read_excel(PICO, sheet_name='Data_Extraction')
def text_of(sid):
    f=glob.glob(f'{TXT}/{sid}_*')
    t=open(f[0],errors='ignore').read() if f else ''
    if len(t)<2000 and os.path.exists(f'{OCR}/{sid}.txt'): t=open(f'{OCR}/{sid}.txt',errors='ignore').read()
    return t
out=[]; stats=[]
for sid in ex.Study_ID:
    t=text_of(sid)
    ms=[m for m in re.finditer(r'(?im)^\s*(references|bibliography|r\s?e\s?f\s?e\s?r\s?e\s?n\s?c\s?e\s?s)\s*$',t)]
    if not ms: ms=[m for m in re.finditer(r'(?i)\br\s?e\s?f\s?e\s?r\s?e\s?n\s?c\s?e\s?s\b|\bbibliography\b',t)]
    if not ms and os.path.exists(f'{OCR}/{sid}.txt'):
        t=open(f'{OCR}/{sid}.txt',errors='ignore').read()
        ms=[m for m in re.finditer(r'(?i)\br\s?e\s?f\s?e\s?r\s?e\s?n\s?c\s?e\s?s\b',t)]
    if not ms: stats.append((sid,0,'no-ref-heading')); continue
    body=t[ms[-1].end():]
    body=re.split(r'(?im)^\s*(appendix|appendices|biograph|author biograph)',body)[0]
    entries=[]
    br=re.split(r'(?m)(?:^|\s)\[(\d{1,3})\]\s',body)
    if len(br)>11:
        for i in range(1,len(br)-1,2): entries.append(br[i+1])
        style='bracket'
    else:
        nr=re.split(r'(?m)^\s*(\d{1,3})\.\s+(?=[A-Z])',body)
        if len(nr)>11:
            for i in range(1,len(nr)-1,2): entries.append(nr[i+1]); style='numbered'
        else:
            entries=[e for e in re.split(r'\n\s*\n',body) if len(e.strip())>40]; style='blocks'
    entries=[re.sub(r'\s+',' ',e).strip() for e in entries if len(e.strip())>25]
    stats.append((sid,len(entries),style))
    for e in entries: out.append({'seed':sid,'ref':e[:600]})
pd.DataFrame(out).to_pickle(os.path.join(WORK,'pdfrefs.pkl'))
st=pd.DataFrame(stats,columns=['sid','n','kind'])
print('refs parsed:',len(out)); print(st.kind.value_counts().to_dict()); print(st.sort_values('n').head(8).to_string())
