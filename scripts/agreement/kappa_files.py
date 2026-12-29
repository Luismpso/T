import os
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.makedirs(os.path.join(ROOT,"work"),exist_ok=True)
import pandas as pd, numpy as np, openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
SEED=20261209
sc=pd.read_excel(os.path.join(ROOT,'data','PRISMA.xlsx'),sheet_name='Screening')
uni=sc[sc['Duplicate?'].astype(str).str.lower()!='yes'].copy()
assert len(uni)==1280, len(uni)
auto=set(pd.read_csv(os.path.join(ROOT,'data','auto_exclusions.csv')).Study_ID)
ta=uni['Screen: Title/Abs']
assert set(ta)=={'Included','Excluded'} and (ta=='Included').sum()==105
uni['stratum']=np.where(ta=='Included','incl',np.where(uni.Study_ID.isin(auto),'flag','rev'))
sizes={'incl':11,'rev':73,'flag':44}
rng=np.random.default_rng(SEED)
parts=[]
for s,n in sizes.items():
    pool=uni[uni.stratum==s]
    idx=rng.choice(len(pool),size=n,replace=False)
    parts.append(pool.iloc[sorted(idx)])
smp=pd.concat(parts)
smp=smp.iloc[rng.permutation(len(smp))].reset_index(drop=True)
assert len(smp)==128 and smp.Study_ID.is_unique
smp.to_csv('kappa_sample.csv',index=False)

ARIAL=lambda **k: Font(name='Arial',**k)
thin=Side(style='thin',color='BFBFBF'); box=Border(left=thin,right=thin,top=thin,bottom=thin)
YEL=PatternFill('solid',fgColor='FFFF00'); HDR=PatternFill('solid',fgColor='D9D9D9')
wrap=Alignment(wrap_text=True,vertical='top')
crit=openpyxl.load_workbook(os.path.join(ROOT,'data','PRISMA.xlsx'),read_only=True)['Criteria']
crows={r[0]:r for r in crit.iter_rows(values_only=True) if r and r[0]}

# ---------------- File 1: sample for the supervisor (no decisions of the author) ----------------
wb=openpyxl.Workbook(); ins=wb.active; ins.title='Instruções'
lines=[('Triagem independente de uma amostra — revisão sistemática da dissertação PG60390',True),
 ('',False),
 ('O objetivo é medir a concordância entre dois revisores (kappa de Cohen) na triagem por título e resumo.',False),
 ('1. Na folha «Amostra», leia o título e o resumo de cada um dos 128 registos, sem consultar as decisões do autor.',False),
 ('2. Na coluna H (Decisão), escolha Incluir ou Excluir. Inclua quando nenhum dos critérios de exclusão abaixo se aplica; incluir significa passar à leitura do texto integral.',False),
 ('3. Se excluir, escolha na coluna I o código do motivo principal. Quando se aplica mais do que um, o EXC_TYPE tem precedência; nos outros casos, o motivo mais específico.',False),
 ('4. A coluna J (Notas) é opcional. Só as colunas H, I e J, a amarelo, são para preencher.',False),
 ('',False),
 ('Critérios de exclusão aplicados nesta fase (texto do protocolo, folha Criteria do PRISMA.xlsx)',True)]
r=1
for txt,b in lines:
    ins.cell(r,1,txt).font=ARIAL(bold=b,size=12 if r==1 else 10); r+=1
ins.cell(r,1,'Código').font=ARIAL(bold=True); ins.cell(r,2,'Critério').font=ARIAL(bold=True)
for c in (1,2): ins.cell(r,c).fill=HDR; ins.cell(r,c).border=box
r+=1
for code in ['EXC_TYPE','EXC_ENV','EXC_TECH','EXC_SCOPE']:
    ins.cell(r,1,code).font=ARIAL(); ins.cell(r,2,crows[code][3]).font=ARIAL()
    for c in (1,2): ins.cell(r,c).alignment=wrap; ins.cell(r,c).border=box
    r+=1
r+=1
ins.cell(r,1,'Exemplo do formato pedido (registo fictício, não faz parte da amostra)').font=ARIAL(bold=True); r+=1
ex_h=['N.º','Título','Decisão','Código de exclusão','Notas']
ex_v=['0','Autoscaling of Kubernetes microservices with reinforcement learning','Excluir','EXC_TECH','Sem LLM na decisão']
for j,(h,v) in enumerate(zip(ex_h,ex_v)):
    c=ins.cell(r,1+j,h); c.font=ARIAL(bold=True); c.fill=HDR; c.border=box
    c=ins.cell(r+1,1+j,v); c.font=ARIAL(italic=True); c.border=box; c.alignment=wrap
r+=3
ins.cell(r,1,f'Amostra aleatória estratificada de 10% dos 1280 registos triados (128 registos; semente {SEED}), com a ordem baralhada.').font=ARIAL(size=9,color='595959')
ins.column_dimensions['A'].width=16; ins.column_dimensions['B'].width=95
for col in 'CDE': ins.column_dimensions[col].width=22

am=wb.create_sheet('Amostra')
heads=['N.º','Study_ID','Título','Autores','Ano','Fonte','Resumo','Decisão','Código de exclusão','Notas']
widths=[6,11,45,28,7,28,90,12,18,30]
for j,(h,w) in enumerate(zip(heads,widths),1):
    c=am.cell(1,j,h); c.font=ARIAL(bold=True); c.fill=YEL if j>=8 else HDR; c.border=box; c.alignment=Alignment(wrap_text=True,vertical='center')
    am.column_dimensions[get_column_letter(j)].width=w
for i,row in smp.iterrows():
    vals=[i+1,row.Study_ID,row.Title,row.Authors,int(row.Year) if pd.notna(pd.to_numeric(row.Year,errors='coerce')) else row.Year,row.Venue,row.Abstract,None,None,None]
    for j,v in enumerate(vals,1):
        c=am.cell(i+2,j,None if (isinstance(v,float) and np.isnan(v)) else v); c.font=ARIAL(size=9); c.alignment=wrap; c.border=box
        if j>=8: c.fill=YEL
n=len(smp)+1
dv1=DataValidation(type='list',formula1='"Incluir,Excluir"',allow_blank=True); dv1.add(f'H2:H{n}')
dv2=DataValidation(type='list',formula1='"EXC_TYPE,EXC_ENV,EXC_TECH,EXC_SCOPE"',allow_blank=True); dv2.add(f'I2:I{n}')
am.add_data_validation(dv1); am.add_data_validation(dv2)
am.freeze_panes='C2'; am.auto_filter.ref=f'A1:J{n}'
wb.save(os.path.join(ROOT,'work','Amostra_kappa_orientador.xlsx'))

# ---------------- File 2: kappa workbook for the author ----------------
wb=openpyxl.Workbook(); rd=wb.active; rd.title='Leia-me'
txt=[('Concordância na triagem por título e resumo (kappa de Cohen)',True,12),('',False,10),
 ('1. Envia o ficheiro Amostra_kappa_orientador.xlsx ao orientador. Não tem as tuas decisões.',False,10),
 ('2. Quando voltar preenchido, copia a folha «Amostra» dele inteira (de A1 até J129) e cola-a em A1 da folha «Orientador» deste ficheiro (a amarelo).',False,10),
 ('3. A folha «Kappa» calcula a concordância observada, a esperada por acaso e o kappa. A folha «Comparação» mostra registo a registo onde houve desacordo.',False,10),
 ('4. Os desacordos discutem-se e resolvem-se; o kappa reporta-se antes dessa discussão.',False,10),
 ('',False,10),
 ('Fonte das decisões do autor: PRISMA.xlsx, folha Screening, coluna «Screen: Title/Abs», a 9 de dezembro de 2026. São valores fixos copiados desse ficheiro.',False,9),
 (f'Amostra: aleatória estratificada pelas decisões do autor, 10% dos 1280 registos triados (11 incluídos, 73 excluídos pelo revisor e 44 pré-assinalados pelas regras e confirmados), semente {SEED}.',False,9)]
for i,(t,b,s) in enumerate(txt,1):
    c=rd.cell(i,1,t); c.font=ARIAL(bold=b,size=s); c.alignment=Alignment(wrap_text=True,vertical='top')
rd.column_dimensions['A'].width=120

ori=wb.create_sheet('Orientador')
for j,(h,w) in enumerate(zip(heads,widths),1):
    c=ori.cell(1,j,h); c.font=ARIAL(bold=True); c.fill=YEL; c.border=box
    ori.column_dimensions[get_column_letter(j)].width=min(w,30)
for i in range(2,130):
    for j in range(1,11): ori.cell(i,j).fill=YEL

cmp=wb.create_sheet('Comparação')
ch=['Study_ID','Título','Decisão do autor','Decisão do orientador','Concordância (1 = sim)','Código do autor','Código do orientador']
cw=[11,60,16,20,20,16,20]
for j,(h,w) in enumerate(zip(ch,cw),1):
    c=cmp.cell(1,j,h); c.font=ARIAL(bold=True); c.fill=HDR; c.border=box; c.alignment=Alignment(wrap_text=True,vertical='center')
    cmp.column_dimensions[get_column_letter(j)].width=w
for i,row in smp.iterrows():
    k=i+2
    dec='Incluir' if row['Screen: Title/Abs']=='Included' else 'Excluir'
    code=row.Exclusion_Reason if dec=='Excluir' else ''
    cmp.cell(k,1,row.Study_ID); cmp.cell(k,2,row.Title)
    cmp.cell(k,3,dec).font=ARIAL(size=9,color='0000FF')
    cmp.cell(k,4,f'=IFERROR(IF(INDEX(Orientador!$H$2:$H$200,MATCH(A{k},Orientador!$B$2:$B$200,0))="","",INDEX(Orientador!$H$2:$H$200,MATCH(A{k},Orientador!$B$2:$B$200,0))),"")')
    cmp.cell(k,5,f'=IF(OR(C{k}="",D{k}=""),"",IF(C{k}=D{k},1,0))')
    cmp.cell(k,6,code if isinstance(code,str) else '').font=ARIAL(size=9,color='0000FF')
    cmp.cell(k,7,f'=IFERROR(IF(INDEX(Orientador!$I$2:$I$200,MATCH(A{k},Orientador!$B$2:$B$200,0))="","",INDEX(Orientador!$I$2:$I$200,MATCH(A{k},Orientador!$B$2:$B$200,0))),"")')
    for j in range(1,8):
        c=cmp.cell(k,j); c.border=box
        if j not in (3,6): c.font=ARIAL(size=9)
        c.alignment=Alignment(wrap_text=(j==2),vertical='top')
cmp.freeze_panes='C2'; cmp.auto_filter.ref='A1:G129'

kp=wb.create_sheet('Kappa')
kp.column_dimensions['A'].width=44; kp.column_dimensions['B'].width=16; kp.column_dimensions['C'].width=16; kp.column_dimensions['D'].width=12
R='Comparação!$C$2:$C$129'; S='Comparação!$D$2:$D$129'
kp['A1']='Kappa de Cohen — triagem por título e resumo'; kp['A1'].font=ARIAL(bold=True,size=12)
kp['A3']='Tabela de contingência'; kp['A3'].font=ARIAL(bold=True)
kp['B4']='Orientador: Incluir'; kp['C4']='Orientador: Excluir'; kp['D4']='Total'
kp['A5']='Autor: Incluir'; kp['A6']='Autor: Excluir'; kp['A7']='Total'
kp['B5']=f'=COUNTIFS({R},"Incluir",{S},"Incluir")'; kp['C5']=f'=COUNTIFS({R},"Incluir",{S},"Excluir")'
kp['B6']=f'=COUNTIFS({R},"Excluir",{S},"Incluir")'; kp['C6']=f'=COUNTIFS({R},"Excluir",{S},"Excluir")'
kp['D5']='=B5+C5'; kp['D6']='=B6+C6'; kp['B7']='=B5+B6'; kp['C7']='=C5+C6'; kp['D7']='=D5+D6'
kp['A9']='Registos com as duas decisões (n)'; kp['B9']='=D7'
kp['A10']='Registos ainda sem decisão do orientador'; kp['B10']='=128-D7'
kp['A11']='Concordância observada (po)'; kp['B11']='=IF(D7=0,"",(B5+C6)/D7)'
kp['A12']='Concordância esperada por acaso (pe)'; kp['B12']='=IF(D7=0,"",(D5*B7+D6*C7)/D7^2)'
kp['A13']='Kappa de Cohen'; kp['B13']='=IF(D7=0,"",IF(B12=1,"",(B11-B12)/(1-B12)))'
kp['A15']='Concordância nos códigos de exclusão (quando ambos excluem)'; kp['B15']='=IFERROR(SUMPRODUCT((Comparação!$C$2:$C$129="Excluir")*(Comparação!$D$2:$D$129="Excluir")*(Comparação!$F$2:$F$129=Comparação!$G$2:$G$129))/C6,"")'
kp['A17']='Escala de Landis e Koch (1977): 0,41–0,60 moderada; 0,61–0,80 substancial; 0,81–1,00 quase perfeita.'
kp['A18']='Fonte: Landis, J. R. e Koch, G. G. (1977). The measurement of observer agreement for categorical data. Biometrics, 33(1), 159–174.'
for row in kp.iter_rows(min_row=1,max_row=18):
    for c in row:
        if c.font is None or not c.font.bold: c.font=ARIAL(size=10) if c.coordinate not in ('A1',) else c.font
kp['A1'].font=ARIAL(bold=True,size=12); kp['A3'].font=ARIAL(bold=True); kp['A13'].font=ARIAL(bold=True); kp['B13'].font=ARIAL(bold=True)
for c in ('B4','C4','D4'): kp[c].font=ARIAL(bold=True); kp[c].fill=HDR
for c in ('B11','B12','B13','B15'): kp[c].number_format='0.00'
kp['A17'].font=ARIAL(size=9,color='595959'); kp['A18'].font=ARIAL(size=9,color='595959')
wb.move_sheet('Kappa',offset=-2)
wb.save(os.path.join(ROOT,'work','Kappa_triagem.xlsx'))
print(smp.stratum.value_counts().to_dict())
