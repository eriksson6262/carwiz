#!/usr/bin/env python3
"""Shrnutí ověření chybějících karetních plateb podle ústřižků – tabulka z odpovědi 7.12.2026."""
import json
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
MV = json.load(open('brokers/missing_verified.json'))
F='Arial'; HF=PatternFill('solid',start_color='1F3864'); HFo=Font(name=F,bold=True,color='FFFFFF',size=10)
B=Font(name=F,size=10); BB=Font(name=F,size=10,bold=True); T=Font(name=F,size=13,bold=True,color='1F3864')
NUM='#,##0.00;-#,##0.00;-'
wb=Workbook()

def hdr(ws,r,cols,widths):
    for j,(c,w) in enumerate(zip(cols,widths),1):
        x=ws.cell(row=r,column=j,value=c); x.font=HFo; x.fill=HF; x.alignment=Alignment(wrap_text=True,vertical='center')
        ws.column_dimensions[get_column_letter(j)].width=w

# --- data sheet
wd=wb.active; wd.title='Data'
cols=['Ověřený stav','Zapsal (Renteon)','Entita','Datum platby','Doklad','Smlouva / rezervace','Měna','Částka Renteon','Přijato (GP/Comgate)','Rozdíl přijato − Renteon','Skutečně chybí','GP/Comgate transakce','Zjištění']
hdr(wd,1,cols,[26,20,7,16,13,14,6,13,13,13,13,44,90])
order=['CHYBÍ','PŘEDAUTORIZACE NEDOKONČENA','NALEZENO – JINÁ ČÁSTKA','VRATKA NEDOLOŽENA','VRATKA NEPROBĚHLA','ČEKÁ – prosincový výpis','BEZ DOPADU','NALEZENO']
rows=sorted(MV,key=lambda m:(order.index(m['Ověřený stav']),m['Zapsal (Renteon)'] or '',m['Datum platby']))
for i,m in enumerate(rows,2):
    vals=[m['Ověřený stav'],m['Zapsal (Renteon)'],m['Entita'],datetime.fromisoformat(m['Datum platby'][:19]),m['Doklad'],m['Smlouva / rezervace'],m['Měna'],m['Částka'],m['Přijato (GP/Comgate)'],None,None,m['GP/Comgate transakce'],m['Zjištění']]
    for j,v in enumerate(vals,1):
        x=wd.cell(row=i,column=j,value=v); x.font=B; x.alignment=Alignment(vertical='top',wrap_text=j in (12,13))
    wd.cell(row=i,column=4).number_format='dd.mm.yyyy hh:mm'
    wd.cell(row=i,column=10,value=f'=IF(I{i}="","",ROUND(I{i}-H{i},2))')
    st=m['Ověřený stav']
    if st in ('CHYBÍ','PŘEDAUTORIZACE NEDOKONČENA'): f=f'=H{i}'
    elif st=='NALEZENO – JINÁ ČÁSTKA': f=f'=IF(I{i}="",0,-J{i})'
    else: f='=0'
    wd.cell(row=i,column=11,value=f)
    for j in (8,9,10,11): wd.cell(row=i,column=j).number_format=NUM
N=len(rows)+1
wd.freeze_panes='A2'; wd.auto_filter.ref=f'A1:M{N}'
R=lambda c:f"Data!${c}$2:${c}${N}"

# --- summary
ws=wb.create_sheet('Souhrn',0)
ws['A1']='Chybějící platby kartou 2026 – ověření podle ústřižků z terminálů'; ws['A1'].font=T
ws['A2']='Stav k 7. 12. 2026. Původně 110 plateb „chybí v GP“ (jejich částky z Renteonu ve sloupcích C–D). Ústřižky v přílohách rezervací má 92 ze 110. „Skutečně chybí“ = co na účet nepřišlo; u rozdílu částek jen rozdíl (záporné = přišlo víc).'
ws['A2'].font=B; ws['A2'].alignment=Alignment(wrap_text=True,vertical='top'); ws.merge_cells('A2:F2'); ws.row_dimensions[2].height=42
hdr(ws,4,['Výsledek','Počet','Částka Renteon EUR','Částka Renteon CZK','Skutečně chybí EUR','Skutečně chybí CZK','Co to znamená'],[34,9,15,15,15,15,70])
mean={'NALEZENO':'V GP/Comgate je – v Renteonu karta z předautorizace, jiné datum nebo překlep ≤ 1 €',
'NALEZENO – JINÁ ČÁSTKA':'Platba je, ale s jinou částkou (část přišla víc)',
'ČEKÁ – prosincový výpis':'Platba z 30.11. – výpis GP za listopad končí 29.11.',
'PŘEDAUTORIZACE NEDOKONČENA':'Jen předautorizace, nikdo ji nedokončil – peníze se nestrhly',
'VRATKA NEDOLOŽENA':'Dobropis v Renteonu, vratka na terminálu není – klient peníze nejspíš nedostal',
'VRATKA NEPROBĚHLA':'Místo vratky jen zrušená předautorizace',
'BEZ DOPADU':'Platba i vratka jen v Renteonu, ruší se',
'CHYBÍ':'Platba v GP ani Comgate není a ústřižek k ní neexistuje'}
cats=['NALEZENO','NALEZENO – JINÁ ČÁSTKA','ČEKÁ – prosincový výpis','PŘEDAUTORIZACE NEDOKONČENA','VRATKA NEDOLOŽENA','VRATKA NEPROBĚHLA','BEZ DOPADU','CHYBÍ']
r=5
for c in cats:
    ws.cell(row=r,column=1,value=c)
    ws.cell(row=r,column=2,value=f'=COUNTIFS({R("A")},A{r})')
    ws.cell(row=r,column=3,value=f'=SUMIFS({R("H")},{R("A")},A{r},{R("G")},"EUR")')
    ws.cell(row=r,column=4,value=f'=SUMIFS({R("H")},{R("A")},A{r},{R("G")},"CZK")')
    ws.cell(row=r,column=5,value=f'=SUMIFS({R("K")},{R("A")},A{r},{R("G")},"EUR")')
    ws.cell(row=r,column=6,value=f'=SUMIFS({R("K")},{R("A")},A{r},{R("G")},"CZK")')
    ws.cell(row=r,column=7,value=mean[c])
    for j in range(1,8):
        x=ws.cell(row=r,column=j); x.font=BB if c=='CHYBÍ' else B
        if 3<=j<=6: x.number_format=NUM
    r+=1
ws.cell(row=r,column=1,value='Celkem').font=BB
for j in range(2,7):
    L=get_column_letter(j); x=ws.cell(row=r,column=j,value=f'=SUM({L}5:{L}{r-1})'); x.font=BB; x.number_format=NUM if j>2 else 'General'
r+=3
ws.cell(row=r,column=1,value='Po zaměstnancích').font=BB; r+=1
hdr(ws,r,['Zapsal (Renteon)','Plateb','Opravdu chybí (ks)','Předaut. nedokončena (ks)','Skutečně chybí EUR','Skutečně chybí CZK'],[34,9,15,15,15,15]); r+=1; r0=r
users=sorted({m['Zapsal (Renteon)'] for m in MV},key=lambda u:-sum(m['Skutečně chybí'] or 0 for m in MV if m['Zapsal (Renteon)']==u and m['Měna']=='EUR'))
for u in users:
    ws.cell(row=r,column=1,value=u)
    ws.cell(row=r,column=2,value=f'=COUNTIFS({R("B")},A{r})')
    ws.cell(row=r,column=3,value=f'=COUNTIFS({R("B")},A{r},{R("A")},"CHYBÍ")')
    ws.cell(row=r,column=4,value=f'=COUNTIFS({R("B")},A{r},{R("A")},"PŘEDAUTORIZACE NEDOKONČENA")')
    ws.cell(row=r,column=5,value=f'=SUMIFS({R("K")},{R("B")},A{r},{R("G")},"EUR")')
    ws.cell(row=r,column=6,value=f'=SUMIFS({R("K")},{R("B")},A{r},{R("G")},"CZK")')
    for j in range(1,7):
        x=ws.cell(row=r,column=j); x.font=B
        if j>=5: x.number_format=NUM
    r+=1
ws.cell(row=r,column=1,value='Celkem').font=BB
for j in range(2,7):
    L=get_column_letter(j); x=ws.cell(row=r,column=j,value=f'=SUM({L}{r0}:{L}{r-1})'); x.font=BB
    if j>=5: x.number_format=NUM
r+=3
ws.cell(row=r,column=1,value='Proč to předtím vypadalo hůř').font=BB; r+=1
for t in ['Jiná karta: v Renteonu je karta z předautorizace, zaplaceno bylo jinou kartou.',
          'Jiné datum: platba se do Renteonu zapisuje dny až měsíce později (SK Peter Remeš: platby z července a srpna zapsané v říjnu).',
          'Překlepy v částce: 190,70 místo 190,07; 1 162,50 místo 1 162,05; 334,17 místo 344,17 apod.',
          'Výpis GP za listopad končí 29.11. – platby z 30.11. přijdou v prosincovém výpisu.']:
    ws.cell(row=r,column=1,value='• '+t).font=B; ws.merge_cells(start_row=r,start_column=1,end_row=r,end_column=7); r+=1

# --- filtered views (formula-free copies by category, sorted)
def view(name,cats_,extra_cols=None):
    v=wb.create_sheet(name)
    c=['Zapsal (Renteon)','Doklad','Smlouva / rezervace','Datum platby','Měna','Částka Renteon','Přijato (GP/Comgate)','Skutečně chybí','Zjištění']
    hdr(v,1,c,[20,13,14,16,6,13,13,13,100])
    rr=2
    for i,m in enumerate(rows,2):
        if m['Ověřený stav'] not in cats_: continue
        vals=[m['Zapsal (Renteon)'],m['Doklad'],m['Smlouva / rezervace'],datetime.fromisoformat(m['Datum platby'][:19]),m['Měna'],m['Částka'],m['Přijato (GP/Comgate)']]
        for j,x in enumerate(vals,1):
            cc=v.cell(row=rr,column=j,value=x); cc.font=B; cc.alignment=Alignment(vertical='top')
        v.cell(row=rr,column=4).number_format='dd.mm.yyyy hh:mm'
        v.cell(row=rr,column=8,value=f'=Data!K{i}').font=B
        z=v.cell(row=rr,column=9,value=m['Zjištění']); z.font=B; z.alignment=Alignment(wrap_text=True,vertical='top')
        for j in (6,7,8): v.cell(row=rr,column=j).number_format=NUM
        rr+=1
    v.cell(row=rr,column=1,value='Celkem EUR').font=BB
    x=v.cell(row=rr,column=8,value=f'=SUMIFS(H2:H{rr-1},E2:E{rr-1},"EUR")'); x.font=BB; x.number_format=NUM
    v.cell(row=rr+1,column=1,value='Celkem CZK').font=BB
    x=v.cell(row=rr+1,column=8,value=f'=SUMIFS(H2:H{rr-1},E2:E{rr-1},"CZK")'); x.font=BB; x.number_format=NUM
    v.freeze_panes='A2'
view('Opravdu chybí',['CHYBÍ'])
view('Předautorizace',['PŘEDAUTORIZACE NEDOKONČENA'])
view('Rozdíly částek',['NALEZENO – JINÁ ČÁSTKA'])
view('Vratky',['VRATKA NEDOLOŽENA','VRATKA NEPROBĚHLA'])
view('Čeká 30.11.',['ČEKÁ – prosincový výpis'])
# --- transakce z terminálu bez dokladu v Renteonu
TU = json.load(open('brokers/terminal_unmatched.json'))
tw = wb.create_sheet('Terminál bez dokladu')
tw['A1'] = 'Transakce z terminálů GP a Comgate bez dokladu v Renteonu – dohledáno proti všem dokladům Renteonu (i jiný typ platby a stornované) a Vyfakturuj'; tw['A1'].font = T
cats = ['BEZ DOKLADU V RENTEONU', 'CHARGEBACK – DOBROPIS VYSTAVEN', 'DOKLAD STORNOVÁN', 'JINÝ TYP PLATBY', 'PATŘÍ K „CHYBĚJÍCÍ" PLATBĚ', 'FAKTURA VE VYFAKTURUJ', 'BEZ DOPADU – chargeback ↔ stržení', 'BEZ DOPADU – vratka ↔ stržení']
hdr(tw, 3, ['Kategorie', 'Typ', 'Počet', 'EUR', 'CZK'], [34, 12, 8, 14, 14])
rows_t = sorted(TU, key=lambda t: (cats.index(t['Kategorie']), t['Typ'], t['Datum']))
r0 = 4; first = 4 + len({(t['Kategorie'], t['Typ']) for t in TU}) + 3
rr = r0
for k in sorted({(t['Kategorie'], t['Typ']) for t in TU}, key=lambda k: (cats.index(k[0]), k[1])):
    tw.cell(row=rr, column=1, value=k[0]).font = B; tw.cell(row=rr, column=2, value=k[1]).font = B
    L = first + 1; E = first + len(rows_t)
    tw.cell(row=rr, column=3, value=f'=COUNTIFS($A${L}:$A${E},A{rr},$B${L}:$B${E},B{rr})').font = B
    for j, cur in ((4, 'EUR'), (5, 'CZK')):
        x = tw.cell(row=rr, column=j, value=f'=SUMIFS($H${L}:$H${E},$A${L}:$A${E},A{rr},$B${L}:$B${E},B{rr},$G${L}:$G${E},"{cur}")'); x.font = B; x.number_format = NUM
    rr += 1
cols_t = ['Kategorie', 'Typ', 'Zdroj', 'Entita', 'Datum', 'Terminál', 'Měna', 'Částka', 'Karta', 'Doklad Renteon', 'Zapsal', 'Zjištění']
hdr(tw, first, cols_t, [34, 12, 9, 7, 16, 12, 6, 13, 8, 14, 18, 100])
for i, t in enumerate(rows_t, first + 1):
    for j, c in enumerate(cols_t, 1):
        v = t.get(c)
        if c == 'Datum': v = datetime.fromisoformat(v)
        x = tw.cell(row=i, column=j, value=v); x.font = B; x.alignment = Alignment(vertical='top', wrap_text=c == 'Zjištění')
        if c == 'Datum': x.number_format = 'dd.mm.yyyy hh:mm'
        if c == 'Částka': x.number_format = NUM
tw.freeze_panes = f'A{first + 1}'
wb.save('out/Overeni_chybejicich_plateb_ustrizky_2026.xlsx'); print('ok')
