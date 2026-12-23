import json
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter as L
from datetime import datetime
D=json.load(open('/home/claude/work/out/site/data.json'))
F='Arial';wb=Workbook();hf=PatternFill('solid',fgColor='2E6F8E');th=Side(style='thin',color='C3D0D6')
VN={'N':'Neúčtovat','S':'Sporné','O':'Oprávněné','X':'Neposouzeno'};BN={'M':'měřidlo na fotce','F':'odhad z fotky','P':'pravidlo katalogu / údaj v protokolu','C':'chybí průkazná fotka'}
K='#,##0.00;-#,##0.00;-'
def head(ws,r,h,w):
    for i,(x,y) in enumerate(zip(h,w),1):
        c=ws.cell(r,i,x);c.font=Font(name=F,bold=True,color='FFFFFF',size=10);c.fill=hf;c.alignment=Alignment(wrap_text=True,vertical='center');ws.column_dimensions[L(i)].width=y
    ws.row_dimensions[r].height=32
def put(ws,r,vals,fmt={}):
    for i,x in enumerate(vals,1):
        c=ws.cell(r,i,x);c.font=Font(name=F,size=10);c.alignment=Alignment(vertical='top',wrap_text=isinstance(x,str) and len(x)>30 and not x.startswith('='));c.border=Border(bottom=th)
        if i in fmt: c.number_format=fmt[i]
s=wb.active;s.title='Přehled';v=wb.create_sheet('Vozidla');p=wb.create_sheet('Položky');n=wb.create_sheet('Nepokryto')
head(p,1,['RZ','Vozidlo','Doklad HAVEX','Položka','Typ','Částka bez DPH','Verdikt','Opora','Důvod'],[11,32,14,48,13,14,13,24,70])
r=2
for c in D:
    for x in c['it']:
        put(p,r,[c['rz'],c['vuz'],c['dok'] or 'nenalezen',x['p'],'spoluúčast' if x['pu'] else 'přímo',x['kc'],VN[x['v']],BN[x['b']],x['d']],{6:K});r+=1
pe=r-1;p.freeze_panes='E2';p.auto_filter.ref=f'A1:I{pe}'
for t,col in(('Neúčtovat','F7C9C5'),('Sporné','CFE3EC')): p.conditional_formatting.add(f'G2:G{pe}',CellIsRule(operator='equal',formula=[f'"{t}"'],fill=PatternFill('solid',bgColor=col)))
head(v,1,['RZ','Vozidlo','Protokol','Doklad HAVEX','Stav protokolu','Účtováno','Nadlimitní km','Neúčtovat','Sporné','Oprávněné','Neposouzeno','Kontrola'],[11,34,12,14,15,14,14,14,14,14,14,11])
for i,c in enumerate(D,2):
    put(v,i,[c['rz'],c['vuz'],datetime.strptime(c['prot'],'%d.%m.%Y'),c['dok'] or 'nenalezen',c['st'],c['ucet'],c['km']]+[f"=SUMIFS('Položky'!$F$2:$F${pe},'Položky'!$A$2:$A${pe},$A{i},'Položky'!$G$2:$G${pe},{k}$1)" for k in 'HIJK']+[f'=ROUND(F{i}-SUM(G{i}:K{i}),0)'],{3:'d.m.yyyy',**{k:K for k in range(6,12)},12:'0;-0;-'})
ve=len(D)+1;v.freeze_panes='B2';v.auto_filter.ref=f'A1:L{ve}'
put(v,ve+1,['Celkem','','','','']+[f'=SUM({L(k)}2:{L(k)}{ve})' for k in range(6,13)],{**{k:K for k in range(6,12)},12:'0;-0;-'})
for c in v[ve+1]: c.font=Font(name=F,size=10,bold=True)
s.column_dimensions['A'].width=44;s.column_dimensions['B'].width=18;s.column_dimensions['C'].width=12;s.column_dimensions['D'].width=70
s['A1']='Kontrola vratek HAVEX proti katalogu DEKRA';s['A1'].font=Font(name=F,size=15,bold=True)
s['A2']='Protokoly 24. 9. až 22. 12. 2026, částky v Kč bez DPH. Stav k 23. 12. 2026.';s['A2'].font=Font(name=F,size=10,italic=True)
head(s,4,['Verdikt','Částka','Položek','Význam'],[44,18,12,70])
T=[('Neúčtovat','podle katalogu běžné opotřebení, nebo chyba v účtu'),('Sporné','z fotky nejde potvrdit, že je limit překročený'),('Oprávněné','škoda je vidět a limit překračuje'),('Neposouzeno','protokol s fotkami nešel stáhnout (8H85236)')]
for i,(a,b) in enumerate(T,5): put(s,i,[a,f"=SUMIFS('Položky'!$F$2:$F${pe},'Položky'!$G$2:$G${pe},A{i})",f"=COUNTIF('Položky'!$G$2:$G${pe},A{i})",b],{2:K})
put(s,9,['Nadlimitní km',f"=Vozidla!G{ve+1}",'','není předmětem posouzení'],{2:K});put(s,10,['Účtováno celkem',f'=Vozidla!F{ve+1}',f'=COUNTA(Vozidla!A2:A{ve})','počet = vozidla; drobný rozdíl je zaokrouhlení v dokladech'],{2:K})
for c in s[10]: c.font=Font(name=F,size=10,bold=True)
head(s,12,['Opora verdiktu „Neúčtovat“','Částka','Položek','Poznámka'],[44,18,12,70])
for i,(k,b) in enumerate([('M','hodnota v limitu je na fotce změřená'),('P','plyne z textu katalogu nebo z protokolu'),('F','velikost odhadnutá podle znaku, kliky nebo štítku; přeměření ji může vyvrátit')],13): put(s,i,[BN[k],f"=SUMIFS('Položky'!$F$2:$F${pe},'Položky'!$G$2:$G${pe},\"Neúčtovat\",'Položky'!$H$2:$H${pe},A{i})",f"=COUNTIFS('Položky'!$G$2:$G${pe},\"Neúčtovat\",'Položky'!$H$2:$H${pe},A{i})",b],{2:K})
head(s,17,['Nepodepsané protokoly','Námitky do','','Co namítat'],[44,18,12,70])
for i,(a,d,b) in enumerate([('9H06693',datetime(2026,12,28),'LP dveře, deformace 5 000 Kč: na fotkách není vidět'),('9H01179',datetime(2026,12,31),'Čelní sklo 5 000 Kč: protokol kontroly uvádí opravu, nacenili výměnu. V protokolu Karoq, na fotkách Octavia.'),('9H06712',datetime(2026,12,31),'LP disk 3 500, interiér 1 240, PP dveře 790, zadní nárazník 790: chybí změření nebo průkazná fotka')],18): put(s,i,[a,d,'',b],{2:'d.m.yyyy'})
put(s,21,['Termín = 5 pracovních dnů od zaslání protokolu (17. 12. a 22. 12.), bez svátků a víkendů.'])
head(n,1,['RZ','Doklad bez DPH','Proč není posouzeno'],[14,16,80])
U=[('8H85236',2993,'Protokol s fotkami je příliš velký ke stažení (v Položkách jako Neposouzeno)'),('9H05926',9991,'E-mail s fotkami nejde otevřít; víko kufru navíc zamítla pojišťovna, řeší se zvlášť'),('8H84696',1240,'Drobný doklad, fotky neprošly kontrolou'),('8H84666',970,'Drobný doklad, fotky neprošly kontrolou'),('8H84613',890,'Drobný doklad, fotky neprošly kontrolou'),('9H00924',316,'Drobný doklad, fotky neprošly kontrolou')]+[(x,None,'Neprošlo kontrolou') for x in('8H84623','8H84621','8H84719')]+[(x,None,'Vráceno v srpnu až polovině září, mimo období') for x in '8H85117 8H85103 8H85002 8H02973 8H85062 8H85060 8H85091 8H85045 8H85008 9AF6992 8H85011'.split()]
for i,u in enumerate(U,2): put(n,i,u,{2:K})
for w in wb: w.sheet_view.showGridLines=False;w.page_setup.orientation='landscape';w.page_setup.fitToWidth=1;w.page_setup.fitToHeight=0;w.sheet_properties.pageSetUpPr.fitToPage=True
wb.save('/home/claude/work/out/Kontrola vratek HAVEX 2026-12-23.xlsx')
