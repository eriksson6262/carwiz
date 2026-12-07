#!/usr/bin/env python3
"""Samostatný výpis „chybějících" karetních plateb po smlouvách – ověřeno ústřižky z terminálů.
Vstup brokers/missing_verified.json, výstup Chybejici_platby_kartou_po_smlouvach_2026.xlsx"""
import json, sys
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

MV = json.load(open('/home/claude/recon/brokers/missing_verified.json'))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/recon/Chybejici_platby_kartou_po_smlouvach_2026.xlsx'
F = 'Arial'
HF = PatternFill('solid', start_color='1F3864'); HFont = Font(name=F, bold=True, color='FFFFFF', size=10)
B = Font(name=F, size=10); BB = Font(name=F, size=10, bold=True)
FILL = {'CHYBÍ': 'FFC7CE', 'PŘEDAUTORIZACE NEDOKONČENA': 'FFC7CE', 'NALEZENO – JINÁ ČÁSTKA': 'FFEB9C', 'VRATKA NEDOLOŽENA': 'FFEB9C',
        'VRATKA NEPROBĚHLA': 'FFEB9C', 'NALEZENO': 'C6EFCE', 'ČEKÁ – prosincový výpis': 'EDEDED', 'BEZ DOPADU': 'EDEDED'}
CATS = ['CHYBÍ', 'PŘEDAUTORIZACE NEDOKONČENA', 'NALEZENO – JINÁ ČÁSTKA', 'VRATKA NEDOLOŽENA', 'VRATKA NEPROBĚHLA', 'ČEKÁ – prosincový výpis', 'NALEZENO', 'BEZ DOPADU']

wb = Workbook()
ws0 = wb.active; ws0.title = 'Souhrn po zaměstnancích'
ws = wb.create_sheet('Smlouvy')
cols = ['Zapsal (Renteon)', 'Entita', 'Datum platby', 'Smlouva / rezervace', 'Klient', 'Doklad', 'Typ dokladu', 'Měna', 'Částka', 'Karta (posl. 4)',
        'Autorizace v Renteonu', 'Ústřižků v Renteonu', 'Ověřený stav', 'GP/Comgate transakce', 'Přijato (GP/Comgate)', 'Rozdíl přijato − Renteon', 'Skutečně chybí', 'Zjištění', 'Stav']
hdr = {c: c for c in cols}; hdr['Stav'] = 'Původní stav (před ověřením)'
W = {'Zapsal (Renteon)': 20, 'Datum platby': 16, 'Smlouva / rezervace': 14, 'Klient': 24, 'Doklad': 13, 'Ověřený stav': 24, 'GP/Comgate transakce': 42, 'Zjištění': 90, 'Stav': 24}
for j, c in enumerate(cols, 1):
    x = ws.cell(row=1, column=j, value=hdr[c]); x.font = HFont; x.fill = HF; x.alignment = Alignment(wrap_text=True, vertical='center')
    ws.column_dimensions[get_column_letter(j)].width = W.get(c, 11)
rows = sorted(MV, key=lambda m: (CATS.index(m['Ověřený stav']), m['Zapsal (Renteon)'] or '', m['Datum platby']))
for i, m in enumerate(rows, 2):
    for j, c in enumerate(cols, 1):
        v = m.get(c)
        if c == 'Datum platby': v = datetime.fromisoformat(v[:19])
        x = ws.cell(row=i, column=j, value=v); x.font = B; x.alignment = Alignment(wrap_text=c in ('Zjištění', 'GP/Comgate transakce', 'Klient'), vertical='top')
        if c == 'Datum platby': x.number_format = 'dd.mm.yyyy hh:mm'
        if c in ('Částka', 'Přijato (GP/Comgate)', 'Rozdíl přijato − Renteon', 'Skutečně chybí'): x.number_format = '#,##0.00;-#,##0.00;-'
    ws.cell(row=i, column=cols.index('Ověřený stav') + 1).fill = PatternFill('solid', start_color=FILL[m['Ověřený stav']])
ws.freeze_panes = 'A2'; ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}{len(rows) + 1}'
n = len(rows) + 1
L = {c: get_column_letter(cols.index(c) + 1) for c in cols}
rng = lambda c: f"Smlouvy!${L[c]}$2:${L[c]}${n}"

ws0['A1'] = 'Chybějící platby kartou 2026 – ověřeno podle ústřižků z terminálů (přílohy rezervací v Renteonu)'; ws0['A1'].font = Font(name=F, size=13, bold=True, color='1F3864')
ws0['A2'] = ('Původně 110 plateb „chybí v GP". Každý ústřižek (číslo terminálu, karta, čas, částka, typ transakce) byl porovnán s výpisy GP a exportem Comgate. '
             '„Skutečně chybí" = částka z Renteonu, která na účet nepřišla (u rozdílu částek jen rozdíl; záporné = přišlo víc). Vratky, které neproběhly, nejsou ztráta – jsou zvlášť.')
ws0['A2'].font = B; ws0['A2'].alignment = Alignment(wrap_text=True, vertical='top'); ws0.merge_cells('A2:L2'); ws0.row_dimensions[2].height = 45
r = 4
ws0.cell(row=r, column=1, value='Podle ověřeného stavu').font = BB; r += 1
h = ['Ověřený stav', 'Počet', 'Skutečně chybí EUR', 'Skutečně chybí CZK', 'Co to znamená']
MEAN = {'CHYBÍ': 'Platba v GP ani Comgate není a ústřižek k ní neexistuje',
        'PŘEDAUTORIZACE NEDOKONČENA': 'Na ústřižku jen předautorizace – nikdo ji nedokončil, peníze se nestrhly',
        'NALEZENO – JINÁ ČÁSTKA': 'Platba je, ale s jinou částkou než v Renteonu (překlep / jiná položka)',
        'VRATKA NEDOLOŽENA': 'Dobropis v Renteonu, vratka na kartu na terminálu není – klient peníze zřejmě nedostal',
        'VRATKA NEPROBĚHLA': 'Místo vratky jen zrušená předautorizace',
        'ČEKÁ – prosincový výpis': 'Platba z 30.11. – listopadový výpis GP končí 29.11.',
        'NALEZENO': 'V GP/Comgate je – v Renteonu karta z předautorizace, jiné datum nebo překlep ≤ 1 €',
        'BEZ DOPADU': 'Platba i vratka jen v Renteonu, ruší se'}
for j, x in enumerate(h, 1):
    c = ws0.cell(row=r, column=j, value=x); c.font = HFont; c.fill = HF
r += 1; r1 = r
for cat in CATS:
    ws0.cell(row=r, column=1, value=cat).fill = PatternFill('solid', start_color=FILL[cat])
    ws0.cell(row=r, column=2, value=f'=COUNTIFS({rng("Ověřený stav")},A{r})')
    ws0.cell(row=r, column=3, value=f'=SUMIFS({rng("Skutečně chybí")},{rng("Ověřený stav")},A{r},{rng("Měna")},"EUR")')
    ws0.cell(row=r, column=4, value=f'=SUMIFS({rng("Skutečně chybí")},{rng("Ověřený stav")},A{r},{rng("Měna")},"CZK")')
    ws0.cell(row=r, column=5, value=MEAN[cat])
    for j in range(1, 6): ws0.cell(row=r, column=j).font = B
    r += 1
ws0.cell(row=r, column=1, value='Celkem').font = BB
for j, L_ in ((2, 'B'), (3, 'C'), (4, 'D')):
    ws0.cell(row=r, column=j, value=f'=SUM({L_}{r1}:{L_}{r - 1})').font = BB
r += 3
ws0.cell(row=r, column=1, value='Po zaměstnancích (kdo platbu zapsal do Renteonu)').font = BB; r += 1
h = ['Zapsal (Renteon)', 'Plateb celkem', 'Chybí', 'Předaut. nedokončena', 'Jiná částka', 'Nalezeno', 'Čeká 30.11.', 'Skutečně chybí EUR', 'Skutečně chybí CZK']
for j, x in enumerate(h, 1):
    c = ws0.cell(row=r, column=j, value=x); c.font = HFont; c.fill = HF; c.alignment = Alignment(wrap_text=True)
r += 1; r2 = r
users = sorted({m['Zapsal (Renteon)'] or '' for m in MV}, key=lambda u: -sum(m['Skutečně chybí'] or 0 for m in MV if (m['Zapsal (Renteon)'] or '') == u and m['Měna'] == 'EUR'))
for u in users:
    ws0.cell(row=r, column=1, value=u)
    ws0.cell(row=r, column=2, value=f'=COUNTIFS({rng("Zapsal (Renteon)")},A{r})')
    for j, cat in ((3, 'CHYBÍ'), (4, 'PŘEDAUTORIZACE NEDOKONČENA'), (5, 'NALEZENO – JINÁ ČÁSTKA'), (6, 'NALEZENO'), (7, 'ČEKÁ – prosincový výpis')):
        ws0.cell(row=r, column=j, value=f'=COUNTIFS({rng("Zapsal (Renteon)")},A{r},{rng("Ověřený stav")},"{cat}")')
    ws0.cell(row=r, column=8, value=f'=SUMIFS({rng("Skutečně chybí")},{rng("Zapsal (Renteon)")},A{r},{rng("Měna")},"EUR")')
    ws0.cell(row=r, column=9, value=f'=SUMIFS({rng("Skutečně chybí")},{rng("Zapsal (Renteon)")},A{r},{rng("Měna")},"CZK")')
    for j in range(1, 10): ws0.cell(row=r, column=j).font = B
    r += 1
ws0.cell(row=r, column=1, value='Celkem').font = BB
for j in range(2, 10):
    L_ = get_column_letter(j); ws0.cell(row=r, column=j, value=f'=SUM({L_}{r2}:{L_}{r - 1})').font = BB
for rr in ws0.iter_rows(min_row=5, max_row=r):
    for c in rr:
        if c.column in (3, 4, 8, 9) and c.row >= r1: c.number_format = '#,##0.00;-#,##0.00;-'
ws0.column_dimensions['A'].width = 30; ws0.column_dimensions['E'].width = 14
for L_ in 'BCDFGHI': ws0.column_dimensions[L_].width = 14
ws0.column_dimensions['E'].width = 70 if False else 16
# delší popis ve sloupci E jen u první tabulky – zalomit
for rr in range(r1, r1 + len(CATS)): ws0.cell(row=rr, column=5).alignment = Alignment(wrap_text=True, vertical='top')
ws0.column_dimensions['E'].width = 60
wb.save(OUT); print('saved', OUT)
