#!/usr/bin/env python3
"""Sestaví XLSX z results.json (rekonciliace plateb RX Auto 2026)."""
import json, sys
from datetime import datetime
from collections import Counter, defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

R = json.load(open('/home/claude/recon/results.json'))

# ---- ověření „chybějících" plateb podle ústřižků z terminálů (slips/final_status.py → brokers/missing_verified.json)
import os
MV = json.load(open('/home/claude/recon/brokers/missing_verified.json')) if os.path.exists('/home/claude/recon/brokers/missing_verified.json') else []
VLAB = {'NALEZENO': 'SPÁROVÁNO – dle ústřižku / karty (chyba zápisu v Renteonu)',
        'NALEZENO – JINÁ ČÁSTKA': 'ROZDÍL ČÁSTKY – v GP/Comgate jiná částka',
        'PŘEDAUTORIZACE NEDOKONČENA': 'PŘEDAUTORIZACE NEDOKONČENA – peníze nestrženy',
        'ČEKÁ – prosincový výpis': 'ČEKÁ – platba 30.11., přijde v prosincovém výpisu GP',
        'VRATKA NEDOLOŽENA': 'DOBROPIS NA KARTU – vratka v GP nenalezena',
        'VRATKA NEPROBĚHLA': 'VRATKA NEPROBĚHLA – peníze zůstaly RX Auto',
        'BEZ DOPADU': 'Platba + vratka jen v Renteonu – bez dopadu',
        'CHYBÍ': 'CHYBÍ V GP'}
_mv = {(m['Entita'], m['Doklad']): m for m in MV}
_used_gp, _used_cg = set(), {}
for m in MV:
    for t in (m['GP/Comgate transakce'] or '').split(';'):
        p = t.split()
        if not p: continue
        if p[0] == 'GP': _used_gp.add((p[1] + ' ' + p[2], p[4].lstrip('*') if len(p) == 6 else None, round(float(p[-1]), 2)))
        else: _used_cg[(p[1] + ' ' + p[2], round(float(p[-1]), 2))] = m['Doklad']
for r in R['cc_rows']:
    m = _mv.get((r['Entita'], r['Doklad']))
    if not m: continue
    r['Stav'] = VLAB[m['Ověřený stav']]
    r['Poznámka'] = m['Zjištění'] + (f" Přijato: {m['GP/Comgate transakce']}." if m['GP/Comgate transakce'] else '')
    if m['GP/Comgate transakce']: r['GP částka'] = m['Přijato (GP/Comgate)']
TV = json.load(open('/home/claude/recon/brokers/transfers_verified.json')) if os.path.exists('/home/claude/recon/brokers/transfers_verified.json') else {}
for r in R['direct_rows']:
    r['Ověření ústřižkem'] = None
    t = TV.get(r['Doklad'])
    if not t: continue
    r['Stav'] = {'KARTA': 'SPÁROVÁNO – zaplaceno kartou (v Renteonu chybně jako převod)', 'DUPLICITA': 'Duplicitní zápis – platba už je v Renteonu jako karta (bez dopadu)', 'CHYBÍ': 'NEDOHLEDÁNO V BANCE'}[t['typ']]
    if t['gp']:
        g = t['gp']; _used_gp.add((g['dt'], g['card'], round(g['amt'], 2)))
        r['Banka datum'] = g['dt']; r['Banka účet'] = f"GP terminál {g['term']}"; r['Banka protistrana'] = f"karta *{g['card']}"
    r['Ověření ústřižkem'] = t['note']
for r in R['direct_rows']: r.setdefault('Ověření ústřižkem', None)
R['gp_unmatched'] = [g for g in R['gp_unmatched'] if (g['Datum'][:16], g['Karta'], round(g['Částka'], 2)) not in _used_gp]
TU = {}
if os.path.exists('/home/claude/recon/brokers/terminal_unmatched.json'):
    for t in json.load(open('/home/claude/recon/brokers/terminal_unmatched.json')):
        TU[(t['Datum'], t['Karta'], round(t['Částka'], 2))] = t
for g in R['gp_unmatched']:
    t = TU.get((g['Datum'][:16], g['Karta'], round(g['Částka'], 2)))
    if t: g['Pozn.'] = f"{t['Kategorie']}: {t['Zjištění']}"
for c in R['cg_rows']:
    t = TU.get((c['Datum Comgate'][:16], None, round(c['Částka'], 2)))
    if t and c['Stav'] == 'CHYBÍ V RENTEONU': c['Jak spárováno / poznámka'] = f"{t['Kategorie']}: {t['Zjištění']}"

for g in R['gp_all_rows']:
    if (g['Datum'][:16], g['Karta'], round(g['Částka'], 2)) in _used_gp: g['Spárováno s Renteonem'] = 'ano (dle ústřižku/karty)'
for c in R['cg_rows']:
    k = (c['Datum Comgate'][:16], round(c['Částka'], 2))
    if k in _used_cg and not c.get('Doklad Renteon'):
        c['Doklad Renteon'] = _used_cg[k]; c['Stav'] = 'SPÁROVÁNO – dle ústřižku (v Renteonu jiná částka/datum)'

OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/recon/Rekonciliace_plateb_2026.xlsx'

F = 'Arial'
HDR_FILL = PatternFill('solid', start_color='1F3864'); HDR_FONT = Font(name=F, bold=True, color='FFFFFF', size=10)
RED = PatternFill('solid', start_color='FFC7CE'); RED_F = Font(name=F, color='9C0006', size=10)
AMB = PatternFill('solid', start_color='FFEB9C'); AMB_F = Font(name=F, color='9C5700', size=10)
GRN = PatternFill('solid', start_color='C6EFCE'); GRN_F = Font(name=F, color='006100', size=10)
GRY = PatternFill('solid', start_color='EDEDED'); GRY_F = Font(name=F, color='595959', size=10)
BASE = Font(name=F, size=10); BOLD = Font(name=F, size=10, bold=True)
TITLE = Font(name=F, size=14, bold=True, color='1F3864')
H2 = Font(name=F, size=11, bold=True, color='1F3864')
thin = Side(style='thin', color='BFBFBF')

def iso(v):
    if isinstance(v, str) and len(v) >= 10 and v[4] == '-' and v[7] == '-':
        try: return datetime.fromisoformat(v)
        except Exception: return v
    return v

def classify(status):
    s = (status or '').upper()
    if not s: return None
    if 'NEZAPLACENO' in s or 'NEDOLOŽEN' in s or s.startswith('STRŽENO – OVĚŘIT') or 'CHYBÍ VE VYÚČTOVÁNÍ' in s: return 'R'
    if s.startswith('SPÁROVÁNO') or s.startswith('DORAZILO') or s.startswith('ZAPLACENO') or 'ZAPOČTENO' in s: return 'G'
    if s.startswith('ČEKÁ') or s.startswith('RABAT'): return 'X'
    if 'MIMO OBDOBÍ' in s or 'BEZ DOPADU' in s or 'TESTOVACÍ' in s or 'PŘED OBDOBÍM' in s or 'NEOVĚŘUJE' in s: return 'X'
    if 'NESTRŽENY' in s or 'CHYBÍ' in s or 'BEZ ZÁZNAMU' in s or 'NEDOHLEDÁNO' in s or 'BEZ REZERVACE' in s or 'PLATBA TAM CHYBÍ' in s: return 'R'
    return 'A'

STYLE = {'G': (GRN, GRN_F), 'R': (RED, RED_F), 'A': (AMB, AMB_F), 'X': (GRY, GRY_F)}
MONEY_KEYS = ('Fakturováno', 'Zaplaceno', 'Nezaplaceno', 'Částka', 'Netto', 'Brutto', 'Rozdíl', 'EUR', 'CZK', 'GP částka', 'Renteon', 'Banka', 'Refundováno', 'Kumulativně')

wb = Workbook()
sheets = {}

def table(name, rows, cols=None, status_col='Stav', widths=None, freeze='A2', start_row=1, ws=None):
    ws = ws or wb.create_sheet(name)
    sheets[name] = ws
    cols = cols or (list(rows[0].keys()) if rows else ['(žádné záznamy)'])
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=start_row, column=j, value=c); cell.font = HDR_FONT; cell.fill = HDR_FILL
        cell.alignment = Alignment(wrap_text=True, vertical='center')
    for i, r in enumerate(rows, start_row + 1):
        cls = classify(r.get(status_col)) if status_col else None
        for j, c in enumerate(cols, 1):
            v = iso(r.get(c))
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = BASE
            if isinstance(v, datetime):
                cell.number_format = 'dd.mm.yyyy hh:mm' if (v.hour or v.minute) else 'dd.mm.yyyy'
            elif isinstance(v, (int, float)) and not isinstance(v, bool) and any(k in c for k in MONEY_KEYS):
                cell.number_format = '#,##0.00;-#,##0.00;-'
            if cls and c == status_col:
                cell.fill, cell.font = STYLE[cls]
    for j, c in enumerate(cols, 1):
        w = (widths or {}).get(c)
        if not w:
            sample = [len(str(c))] + [len(str(r.get(c) or '')) for r in rows[:300]]
            w = min(max(sample) + 2, 60)
        ws.column_dimensions[get_column_letter(j)].width = max(w, 9)
    if freeze: ws.freeze_panes = freeze
    if rows: ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(cols))}{start_row + len(rows)}"
    ws.row_dimensions[start_row].height = 30
    return ws, cols

def colL(cols, name): return get_column_letter(cols.index(name) + 1)

# ------------------------------------------------------------------ detail sheets
for r in R['cc_rows']: r['Měsíc'] = (r['Datum platby'] or '')[:7]
CC_COLS = ['Entita', 'Pobočka', 'Datum platby', 'Měsíc', 'Doklad', 'Typ dokladu', 'Rezervace', 'Partner', 'Měna', 'Částka', 'Částka CZK (Renteon)',
           'Stav', 'Poznámka', 'Karta Renteon (posl.4)', 'Autorizace', 'POS Renteon', 'Zapsal (Renteon)',
           'GP datum', 'GP částka', 'GP měna', 'GP karta', 'GP terminál/merchant', 'GP výpis']
ws_cc, cc_cols = table('Karty Renteon-GP', R['cc_rows'], CC_COLS, widths={'Poznámka': 55, 'Stav': 40})
ws_gu, gu_cols = table('GP bez Renteonu', R['gp_unmatched'], widths={'Stav': 48, 'Pozn.': 30})
ws_ga, ga_cols = table('GP vsechny transakce', R['gp_all_rows'], status_col=None)
for r in R['adm_rows']: r['Měsíc'] = (r['Datum'] or '')[:7]
ws_adm, adm_cols = table('GP poplatky a chargebacky', R['adm_rows'], ['Merchant', 'Pobočka', 'Datum', 'Měsíc', 'Kategorie', 'Popis', 'Typ', 'Měna', 'Částka', 'Výpis'], status_col=None)
ws_br, br_cols = table('Brokeri saldo', R['broker_rows'], status_col=None)
ws_bm, bm_cols = table('Brokeri po mesicich', R['broker_month'], status_col=None)
ws_dp, dp_cols = table('Prime prevody', R['direct_rows'], widths={'Stav': 50, 'Ověření ústřižkem': 80})
ws_st, st_cols = table('Stripe CZ Renteon-Stripe', R['stripe_rows'])
ws_su, su_cols = table('Stripe bez Renteonu', R['stripe_unmatched'], widths={'Stav': 50})
table('Stripe refundy', R['stripe_refunds'], status_col=None)
ws_sp, sp_cols = table('Stripe vyplaty-banka', R['stripe_payout_rows'])
# SK Stripe – ověřeno ručně z dashboardu SK Stripe účtu (acct_1SHtVcLAUnOfAXsG), 7.12.2026
SKS = json.load(open('/home/claude/recon/data/stripe_sk_2026_manual.json'))
sk_ok = 0
for r in R['st_vs_gp']:
    m = [x for x in SKS if x[3] == r['Rezervace'] and abs(x[1] - r['Částka']) < 0.02]
    r.pop('GP datum', None); r.pop('GP karta', None); r.pop('GP výpis', None)
    if m:
        sk_ok += 1
        r['Stripe datum'] = m[0][0]; r['Stripe karta'] = m[0][2]
        r['Stav'] = 'OK – platba nalezena v SK Stripe (stejná rezervace, částka i den)'
    else:
        r['Stripe datum'] = None; r['Stripe karta'] = None
        r['Stav'] = 'NENALEZENO v SK Stripe'
ws_sk, sk_cols = table('SK Stripe', R['st_vs_gp'], widths={'Stav': 55})
r0 = len(R['st_vs_gp']) + 4
ws_sk.cell(row=r0 - 1, column=1, value='Výplaty ze SK Stripe účtu na Fio SK:').font = H2
table('SK Stripe', R['stripe_sk']['bank_payouts'], status_col=None, start_row=r0, ws=ws_sk, freeze=None)
ws_cg, cg_cols = table('Comgate', R['cg_rows'], widths={'Jak spárováno / poznámka': 60, 'Stav': 34})
r0 = len(R['cg_rows']) + 4
ws_cg.cell(row=r0 - 1, column=1, value='Výplaty Comgate na Fio CZ EUR (informativně – součet transakcí mínus poplatky a vratky; poslední transakce listopadu se vyplácí v prosinci):').font = H2
table('Comgate', R['comgate'], status_col=None, start_row=r0, ws=ws_cg, freeze=None)
BI = json.load(open('/home/claude/recon/brokers/broker_items.json'))
CO = json.load(open('/home/claude/recon/brokers/collective.json'))
CWI = json.load(open('/home/claude/recon/brokers/cwi.json'))
ws_hf, hf_cols = table('Brokeri hromadne faktury', CO['summary'], status_col=None, widths={'Broker': 30})
hf_last = len(CO['summary']) + 1
for i in range(2, hf_last + 1):
    v = CO['summary'][i - 2]['Rozdíl']
    if v < -100:
        for j in range(1, len(hf_cols) + 1): ws_hf.cell(row=i, column=j).fill = RED
r0h = hf_last + 3
ws_hf.cell(row=r0h - 1, column=1, value='Po měsících: hromadná faktura = součet jednotlivých faktur (BT/TA/PD) z Renteonu za měsíc × platba brokera přiřazená k tomu měsíci (podle reference / remittance / e-mailů). Hranice hromadných faktur se u některých brokerů liší od kalendářního měsíce – rozhoduje kumulativní rozdíl.').font = H2
table('Brokeri hromadne faktury', CO['rows'], start_row=r0h, ws=ws_hf, freeze=None, widths={'Proč / poznámka': 80, 'Reference platby': 50, 'Platby': 30})
MISS_ST = ('CHYBÍ V GP', 'CHYBÍ V GP – vratka z Renteonu nenalezena na terminálu', 'DOBROPIS NA KARTU – vratka v GP nenalezena', 'COMGATE – ROZDÍL ČÁSTKY')
miss_rows = sorted([r for r in R['cc_rows'] if r['Stav'] in MISS_ST], key=lambda r: ((r['Zapsal (Renteon)'] or ''), r['Datum platby']))
MR = [{'Zapsal (Renteon)': r['Zapsal (Renteon)'], 'Entita': r['Entita'], 'Datum platby': r['Datum platby'], 'Smlouva / rezervace': r['Rezervace'], 'Klient': r.get('Klient'),
       'Doklad': r['Doklad'], 'Typ dokladu': r['Typ dokladu'], 'Měna': r['Měna'], 'Částka': r['Částka'], 'Karta (posl. 4)': r['Karta Renteon (posl.4)'], 'Autorizace v Renteonu': r['Autorizace'],
       'Stav': r['Stav'], 'Poznámka': r['Poznámka']} for r in miss_rows]
MVR = [{k: v for k, v in m.items() if k not in ('Stav', 'Poznámka')} | {'Původní stav': m['Stav']} for m in sorted(MV, key=lambda m: (m['Zapsal (Renteon)'] or '', m['Datum platby']))] if MV else MR
ws_mr, mr_cols = table('Chybejici platby smlouvy', MVR, status_col='Ověřený stav' if MV else 'Stav', widths={'Zjištění': 90, 'Ověřený stav': 26, 'Klient': 28, 'GP/Comgate transakce': 44, 'Původní stav': 24})
for i in range(2, len(MVR) + 2):
    for j in range(1, len(mr_cols) + 1): ws_mr.cell(row=i, column=j).alignment = Alignment(wrap_text=True, vertical='top')
if not MV: json.dump(MR, open('/home/claude/recon/brokers/missing_by_contract.json', 'w'), ensure_ascii=False, default=str)
ws_gr, gr_cols = table('GP vratky a zapocty', R['gp_refunds'], widths={'Zápočet': 48, 'Stav': 40})
ws_cw, cw_cols = table('Carwiz International', CWI, widths={'Doklad / text': 70, 'Stav': 60, 'Typ': 44})
ws_bn, bn_cols = table('Brokeri nezaplaceno', BI['items'], widths={'Co dělat': 80, 'Důvod (broker)': 40, 'Stav': 30, 'Období': 26, 'Náš doklad': 18})
for i in range(2, len(BI['items']) + 2):
    for j in range(1, len(bn_cols) + 1): ws_bn.cell(row=i, column=j).alignment = Alignment(wrap_text=True, vertical='top')
ws_bs, bs_cols = table('Brokeri drobni doklady', BI['small'], widths={'Doklad / text': 60, 'Stav': 32})
ws_po, po_cols = table('GP vyplaty-banka', R['payout_rows'])
ws_ub, _ = table('Banka EUR nezarazene', R['unknown_bank_eur'], status_col=None, widths={'Text': 70})

# ------------------------------------------------------------------ employees
users = defaultdict(lambda: Counter())
for r in R['cc_rows']:
    if (r['Datum platby'] or '') >= '2026-12' or r['Stav'].startswith('STORNO'): continue
    u = r['Zapsal (Renteon)'] or '(neuvedeno)'
    users[u]['total'] += 1
    if r['Stav'] == 'CHYBÍ V GP': users[u]['miss'] += 1
ws_u = wb.create_sheet('Zamestnanci'); sheets['Zamestnanci'] = ws_u
hdr = ['Zapsal (Renteon)', 'Karetních plateb led–lis (bez storen)', 'Z toho CHYBÍ V GP', 'Podíl chybějících']
for j, h in enumerate(hdr, 1):
    c = ws_u.cell(row=1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL; c.alignment = Alignment(wrap_text=True)
CCQ = "'Karty Renteon-GP'"
uL, mL, sL = colL(cc_cols, 'Zapsal (Renteon)'), colL(cc_cols, 'Měsíc'), colL(cc_cols, 'Stav')
for i, (u, c) in enumerate(sorted(users.items(), key=lambda x: -x[1]['miss']), 2):
    ws_u.cell(row=i, column=1, value=u).font = BASE
    ws_u.cell(row=i, column=2, value=f'=COUNTIFS({CCQ}!${uL}:${uL},A{i},{CCQ}!${mL}:${mL},"<2026-12",{CCQ}!${sL}:${sL},"<>STORNOVÁNO DOBROPISEM – bez dopadu")').font = BASE
    ws_u.cell(row=i, column=3, value=f'=COUNTIFS({CCQ}!${uL}:${uL},A{i},{CCQ}!${sL}:${sL},"CHYBÍ V GP")').font = BASE
    cc_ = ws_u.cell(row=i, column=4, value=f'=IF(B{i}=0,0,C{i}/B{i})'); cc_.number_format = '0.0%'; cc_.font = BASE
    if c['total'] and c['miss'] / c['total'] > 0.3:
        for j in range(1, 5): ws_u.cell(row=i, column=j).fill = RED
for j, w in enumerate([28, 18, 18, 16], 1): ws_u.column_dimensions[get_column_letter(j)].width = w
n_u = len(users) + 3
ws_u.cell(row=n_u, column=1, value='Pozn.: platby zapsané jako „chybí v GP" nemusí znamenat pochybení konkrétního člověka – může jít o jiný kanál (Comgate), chybný typ platby nebo terminál mimo dodané výpisy. Vysoký podíl u jednoho uživatele je ale důvod to prověřit.').font = Font(name=F, size=9, italic=True)
ws_u.freeze_panes = 'A2'

# ------------------------------------------------------------------ monthly overview (formulas)
ws_m = wb.create_sheet('Obraty po mesicich', 1); sheets['Obraty po mesicich'] = ws_m
ws_m['A1'] = 'Karetní obraty po měsících: Renteon (typ CC) vs. Global Payments – za entitu (CZ = všechny CZ terminály dohromady, SK)'; ws_m['A1'].font = H2
ws_m['A2'] = 'Terminály se nerozlišují podle pobočky (popis terminálu neodpovídá pobočce). Renteon CC u CZ zahrnuje i platby přes Comgate (od 08/2026, ~16 tis. €), GP ne. Částky v měně transakce. GP výpisy do 30.11.2026.'
ws_m['A2'].font = Font(name=F, size=9, italic=True)
hdr = ['Entita', 'Měna', 'Měsíc', 'Renteon CC', 'GP karty', 'GP − Renteon', 'Rozdíl %', 'Renteon: CHYBÍ V GP', 'GP: bez záznamu v Renteonu']
for j, h in enumerate(hdr, 1):
    c = ws_m.cell(row=4, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL; c.alignment = Alignment(wrap_text=True)
GAQ = "'GP vsechny transakce'"; GUQ = "'GP bez Renteonu'"
cP, cM, cMo, cA, cS = colL(cc_cols, 'Entita'), colL(cc_cols, 'Měna'), colL(cc_cols, 'Měsíc'), colL(cc_cols, 'Částka'), colL(cc_cols, 'Stav')
gP, gM, gMo, gA, gSp = colL(ga_cols, 'Entita'), colL(ga_cols, 'Měna'), colL(ga_cols, 'Měsíc'), colL(ga_cols, 'Částka'), colL(ga_cols, 'Spárováno s Renteonem')
row = 5
combos = [('CZ', 'EUR'), ('CZ', 'CZK'), ('SK', 'EUR')]
for off, cur in combos:
    first = row
    for m in range(1, 12):
        mo = f'2026-{m:02d}'
        vals = [off, cur, mo,
                f'=SUMIFS({CCQ}!${cA}:${cA},{CCQ}!${cP}:${cP},$A{row},{CCQ}!${cM}:${cM},$B{row},{CCQ}!${cMo}:${cMo},$C{row})',
                f'=SUMIFS({GAQ}!${gA}:${gA},{GAQ}!${gP}:${gP},$A{row},{GAQ}!${gM}:${gM},$B{row},{GAQ}!${gMo}:${gMo},$C{row})',
                f'=E{row}-D{row}', f'=IF(D{row}=0,0,F{row}/D{row})',
                f'=SUMIFS({CCQ}!${cA}:${cA},{CCQ}!${cP}:${cP},$A{row},{CCQ}!${cM}:${cM},$B{row},{CCQ}!${cMo}:${cMo},$C{row},{CCQ}!${cS}:${cS},"CHYBÍ V GP")',
                f'=SUMIFS({GAQ}!${gA}:${gA},{GAQ}!${gP}:${gP},$A{row},{GAQ}!${gM}:${gM},$B{row},{GAQ}!${gMo}:${gMo},$C{row},{GAQ}!${gSp}:${gSp},"ne")']
        for j, v in enumerate(vals, 1):
            c = ws_m.cell(row=row, column=j, value=v); c.font = BASE
            if j in (4, 5, 6, 8, 9): c.number_format = '#,##0.00;-#,##0.00;-'
            if j == 7: c.number_format = '0.0%;-0.0%;-'
        row += 1
    ws_m.cell(row=row, column=1, value=f'{off} {cur} celkem').font = BOLD
    for j, L in ((4, 'D'), (5, 'E'), (6, 'F'), (8, 'H'), (9, 'I')):
        c = ws_m.cell(row=row, column=j, value=f'=SUM({L}{first}:{L}{row-1})'); c.font = BOLD; c.number_format = '#,##0.00;-#,##0.00;-'
    c = ws_m.cell(row=row, column=7, value=f'=IF(D{row}=0,0,F{row}/D{row})'); c.font = BOLD; c.number_format = '0.0%;-0.0%;-'
    for j in range(1, 10): ws_m.cell(row=row, column=j).fill = PatternFill('solid', start_color='D9E1F2')
    row += 2
for j, w in enumerate([14, 8, 10, 16, 16, 16, 10, 20, 22], 1): ws_m.column_dimensions[get_column_letter(j)].width = w
ws_m.freeze_panes = 'A5'

# ------------------------------------------------------------------ GP fees summary by merchant/category (formulas)

r0 = len(R['adm_rows']) + 4
ws_adm.cell(row=r0, column=1, value='Souhrn 2026 (led–lis) podle kategorie a měny').font = H2
for j, h in enumerate(['Kategorie', 'Měna', 'Počet', 'Částka'], 1):
    c = ws_adm.cell(row=r0 + 1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
AQ = "'GP poplatky a chargebacky'"; aK, aM, aA = colL(adm_cols, 'Kategorie'), colL(adm_cols, 'Měna'), colL(adm_cols, 'Částka')
last = len(R['adm_rows']) + 1
rr = r0 + 2
for cat in ('CHARGEBACK', 'FEE_SERVICE', 'FEE_SETTLEMENT', 'ADM_OTHER'):
    for cur in ('CZK', 'EUR'):
        ws_adm.cell(row=rr, column=1, value=cat).font = BASE; ws_adm.cell(row=rr, column=2, value=cur).font = BASE
        ws_adm.cell(row=rr, column=3, value=f'=COUNTIFS(${aK}$2:${aK}${last},A{rr},${aM}$2:${aM}${last},B{rr})').font = BASE
        c = ws_adm.cell(row=rr, column=4, value=f'=SUMIFS(${aA}$2:${aA}${last},${aK}$2:${aK}${last},A{rr},${aM}$2:${aM}${last},B{rr})'); c.font = BASE; c.number_format = '#,##0.00;-#,##0.00;-'
        rr += 1
ws_adm.cell(row=rr + 1, column=1, value='CHARGEBACK = sporné platby stržené GP (CHB in Enh. Mode / Chargeback Final). FEE_SERVICE = POS servis, GP Care, GP analytics, SIM, předautorizace. FEE_SETTLEMENT = poplatek za vypořádání (0,12 €). ADM_OTHER = Auto asistencia, Manual Adjustment, GPA Standard, Oprava transakcie.').font = Font(name=F, size=9, italic=True)

# ------------------------------------------------------------------ brokers: formulas for difference
bL = {c: colL(br_cols, c) for c in br_cols}
for i in range(2, len(R['broker_rows']) + 2):
    ws_br[f"{bL['Banka − Renteon (led–říj)']}{i}"] = f"={bL['Banka leden–listopad (EUR)']}{i}-{bL['z toho leden–říjen']}{i}"
    ws_br[f"{bL['Banka − Renteon (led–říj)']}{i}"].number_format = '#,##0.00;-#,##0.00;-'
    v = R['broker_rows'][i - 2]['Banka − Renteon (led–říj)']
    fill = RED if v < -100 else (AMB if v < -1 else None)
    if fill:
        for j in range(1, len(br_cols) + 1): ws_br.cell(row=i, column=j).fill = fill
nb = len(R['broker_rows']) + 3
for k, txt in enumerate([
    'Jak číst: brokeři platí hromadně (měsíčně/týdně), proto nejde párovat jednotlivé rezervace – srovnávám součty. Renteon = platby typu BT/TA/PD s daným partnerem (datum platby v Renteonu).',
    'Banka = příchozí platby od brokera na Fio CZ (CZK, EUR), ČS a Fio SK. Rozdíl počítám proti Renteonu leden–říjen, protože listopad broker typicky platí až v prosinci (výpis prosince zatím není).',
    'Leden v bance může obsahovat úhrady za prosinec 2025 (ty v reportu Renteonu 2026 nejsou) – skutečný dluh brokera může být proto o tuto částku vyšší.',
    'Červeně: banka zaostává o víc než 100 €. Žlutě: drobný rozdíl. Párování názvů: eTrawler = CarTrawler, Voyage Reduc = BSP Auto (předpoklad podle remittance), Economy Car Hire = Zest/Economy Car Rentals.',
    'Kurz pro platby brokerů v CZK: orientačně 24,30 CZK/EUR.']):
    ws_br.cell(row=nb + k, column=1, value=txt).font = Font(name=F, size=9, italic=True)

# ------------------------------------------------------------------ SOUHRN
ws = wb['Sheet']; ws.title = 'Souhrn'; sheets['Souhrn'] = ws
ws['A1'] = 'Rekonciliace plateb RX Auto 2026 – Renteon × Global Payments × banka × Stripe'; ws['A1'].font = TITLE
ws['A2'] = f'Období: 01.01.–30.11.2026 (Renteon do 07.12.2026). Entity: RX Auto, s.r.o. (PRG, OSR) a RX Auto SK s. r. o. (BTS). Sestaveno {datetime.now().strftime("%d.%m.%Y %H:%M")}.'
ws['A2'].font = Font(name=F, size=9, italic=True)
ws['A4'] = 'Přehled (vzorce počítají z detailních listů)'; ws['A4'].font = H2
hdr = ['Oblast', 'Stav', 'Počet', 'EUR', 'CZK', 'Hodnocení']
for j, h in enumerate(hdr, 1):
    c = ws.cell(row=5, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL

def q(name): return f"'{name}'"
def cnt_sum(sheet, cols, status, cur_col='Měna', amt_col='Částka', status_col='Stav', prefix=False):
    S = q(sheet); sL = colL(cols, status_col); mL = colL(cols, cur_col); aL = colL(cols, amt_col)
    crit = f'"{status}*"' if prefix else f'"{status}"'
    return (f'=COUNTIFS({S}!${sL}:${sL},{crit})',
            f'=SUMIFS({S}!${aL}:${aL},{S}!${sL}:${sL},{crit},{S}!${mL}:${mL},"EUR")',
            f'=SUMIFS({S}!${aL}:${aL},{S}!${sL}:${sL},{crit},{S}!${mL}:${mL},"CZK")')

lines = [
    ('KARTY – Renteon (CC) vs. GP', None),
    ('Karty Renteon-GP', 'SPÁROVÁNO', True, 'G', 'Platba v Renteonu má protějšek v GP nebo Comgate (Comgate zvlášť na dalším řádku)'),
    ('Karty Renteon-GP', 'CHYBÍ V GP', False, 'R', 'Zapsáno v Renteonu jako karta, v GP výpisech nenalezeno'),
    ('Karty Renteon-GP', 'COMGATE – ROZDÍL ČÁSTKY', False, 'A', 'Platba prošla Comgate ve stejné minutě, ale s jinou částkou než v Renteonu'),
    ('Karty Renteon-GP', 'SPÁROVÁNO – Comgate', False, 'G', 'Platba prošla terminálem Comgate (PRG NEXG0433 / OSR NEXG0434), nalezena v exportu Comgate'),
    ('Karty Renteon-GP', 'STORNOVÁNO DOBROPISEM – bez dopadu', False, 'X', 'Účet zrušený dobropisem (APPR) na stejnou částku – peníze se nečekaly'),
    ('Karty Renteon-GP', 'DOBROPIS NA KARTU – vratka v GP nenalezena', False, 'A', 'Dobropis s vratkou na kartu, na terminálu vratka není (vráceno jinak?)'),
    ('Karty Renteon-GP', 'CHYBÍ V GP – vratka z Renteonu nenalezena na terminálu', False, 'R', 'Vratka v Renteonu, na terminálu není'),
    ('Karty Renteon-GP', 'SPÁROVÁNO – dle ústřižku', True, 'G', 'Původně „chybí v GP" – podle ústřižku z terminálu / karty nalezeno (v Renteonu jiná karta, datum nebo překlep v částce)'),
    ('Karty Renteon-GP', 'ROZDÍL ČÁSTKY – v GP/Comgate jiná částka', False, 'A', 'Platba v GP/Comgate je, ale s jinou částkou (rozdíl ve sloupci Poznámka a na listu Chybejici platby smlouvy)'),
    ('Karty Renteon-GP', 'PŘEDAUTORIZACE NEDOKONČENA – peníze nestrženy', False, 'R', 'Na ústřižku jen předautorizace, dokončení chybí – zákazníkovi nic nestrženo'),
    ('Karty Renteon-GP', 'ČEKÁ – platba 30.11.', True, 'X', 'Listopadový výpis GP končí 29.11. – ověřit v prosincovém výpisu'),
    ('Karty Renteon-GP', 'VRATKA NEPROBĚHLA – peníze zůstaly RX Auto', False, 'A', 'Dobropis v Renteonu, ale na terminálu jen zrušená předautorizace'),
    ('Karty Renteon-GP', 'Platba + vratka jen v Renteonu – bez dopadu', False, 'X', 'Platba i vratka jen v Renteonu, vzájemně se ruší'),
    ('Karty Renteon-GP', 'MIMO OBDOBÍ (prosinec – výpis GP ještě není)', False, 'X', 'Prosinec – nelze ověřit'),
    ('KARTY – GP transakce bez Renteonu', None),
    ('GP bez Renteonu', 'PLATBA KARTOU BEZ ZÁZNAMU V RENTEONU', False, 'R', 'Peníze přišly kartou, v Renteonu jako CC nejsou (jiný typ/kauce/chyba)'),
    ('GP bez Renteonu', 'VRATKA NA KARTU BEZ ZÁZNAMU V RENTEONU', False, 'R', 'Vratka na kartu bez dokladu v Renteonu – prověřit!'),
    ('GP bez Renteonu', 'Stržení a vrácení na stejnou kartu (kauce/storno) – bez dopadu', False, 'X', 'Kauce/storno – vynuluje se'),
    ('GP bez Renteonu', 'Zápočet vratky/chargebacku proti dalším příjmům (D) – bez dopadu', False, 'X', 'GP odečetl vratku z dalších příjmů – část původní vratky R/C, ne nový pohyb'),
    ('GP bez Renteonu', 'CHARGEBACK NA KARTU BEZ ZÁZNAMU V RENTEONU', False, 'R', 'Chargeback stržený GP, v Renteonu bez dobropisu'),
    ('BANKA – brokeři a převody', None),
    ('Prime prevody', 'SPÁROVÁNO', False, 'G', 'Přímý převod klienta nalezen v bance'),
    ('Prime prevody', 'NEDOHLEDÁNO V BANCE', False, 'R', 'Převod podle Renteonu, v bance nenalezen'),
    ('Prime prevody', 'SPÁROVÁNO – zaplaceno kartou', True, 'G', 'Podle ústřižku zaplaceno kartou (v GP), v Renteonu chybně jako převod'),
    ('Prime prevody', 'Duplicitní zápis', True, 'X', 'Stejná platba zapsána 2× (převod i karta) – bez dopadu'),
    ('Prime prevody', 'Carwiz International – započteno', True, 'G', 'Doloženo kompenzací s Carwiz International (e-maily 08–09/2026)'),
    ('Prime prevody', 'Carwiz International – NEZAPOČTENO', True, 'R', 'PRG/26/296 – Carwiz fakturu nemá'),
    ('Prime prevody', 'Carwiz International – ČÁSTEČNĚ', True, 'R', 'PRG/26/2801 – započteno jen 2 654,02 z 4 013,24'),
    ('Prime prevody', 'Carwiz International – OTEVŘENO', True, 'A', 'Zatím v žádné kompenzaci (08–11/2026) – započíst proti otevřeným fakturám Carwiz'),
    ('COMGATE', None),
    ('Comgate', 'SPÁROVÁNO', False, 'G', 'Transakce Comgate nalezena v Renteonu'),
    ('Comgate', 'CHYBÍ V RENTEONU', False, 'R', 'Platba přes Comgate bez záznamu v Renteonu'),
    ('BROKEŘI – co nepřišlo (položkově)', None),
    ('Brokeri nezaplaceno', 'NEZAPLACENO', True, 'R', 'Broker nezaplatil (Booking nad tolerancí / doúčtování, CarTrawler CTR 5_26)'),
    ('Brokeri nezaplaceno', 'ZKRÁCENO', False, 'A', 'Broker zaplatil méně podle své ceny'),
    ('Brokeri nezaplaceno', 'PŘEPLACENO', False, 'X', 'Booking zaplatil víc (opravný účet na nižší částku)'),
    ('Brokeri nezaplaceno', 'RABAT 2025 – smluvní srážka', False, 'X', 'Booking REB25 – rabat za 2025 stržený z platby 5.10. (náklad, ne dluh)'),
    ('Brokeri nezaplaceno', 'BUDE STRŽENO', False, 'A', 'Oznámený reclaim, zatím nestržen'),
    ('Brokeri nezaplaceno', 'STRŽENO', False, 'A', 'Chargebacky CarTrawler'),
    ('Brokeri nezaplaceno', 'ČEKÁ', True, 'X', 'Schváleno / ještě nevyúčtováno – zatím ve splatnosti'),
    ('GP vyplaty-banka', 'DORAZILO', True, 'G', 'Výplata GP připsána na účet'),
    ('GP vyplaty-banka', 'NEDOHLEDÁNO V BANCE', False, 'R', 'Výplata GP nepřišla'),
    ('STRIPE (CZ)', None),
    ('Stripe CZ Renteon-Stripe', 'SPÁROVÁNO', True, 'G', 'Stripe platba v Renteonu nalezena ve Stripe'),
    ('Stripe CZ Renteon-Stripe', 'CHYBÍ VE STRIPE', False, 'R', 'V Renteonu Stripe, ve Stripe není'),
    ('Stripe vyplaty-banka', 'DORAZILO', False, 'G', 'Výplata Stripe připsána'),
]
r = 6
for ln in lines:
    if ln[1] is None:
        c = ws.cell(row=r, column=1, value=ln[0]); c.font = BOLD
        for j in range(1, 7): ws.cell(row=r, column=j).fill = PatternFill('solid', start_color='D9E1F2')
        r += 1; continue
    sheet, status, prefix, cls, desc = ln
    cols = {'Karty Renteon-GP': cc_cols, 'GP bez Renteonu': gu_cols, 'Prime prevody': dp_cols, 'GP vyplaty-banka': po_cols,
            'Stripe CZ Renteon-Stripe': st_cols, 'Stripe vyplaty-banka': sp_cols, 'Comgate': cg_cols, 'Brokeri nezaplaceno': bn_cols}[sheet]
    amt = {'GP vyplaty-banka': 'Netto (má přijít)', 'Stripe CZ Renteon-Stripe': 'Částka Renteon', 'Stripe vyplaty-banka': 'Částka CZK'}.get(sheet, 'Částka')
    curc = 'Měna'
    if sheet == 'Brokeri nezaplaceno':
        S = q(sheet); sL = colL(cols, 'Stav'); aL = colL(cols, 'Nezaplaceno'); crit = f'"{status}*"' if prefix else f'"{status}"'
        f = (f'=COUNTIFS({S}!${sL}:${sL},{crit})', f'=SUMIFS({S}!${aL}:${aL},{S}!${sL}:${sL},{crit})', None)
    elif sheet == 'Stripe vyplaty-banka':
        S = q(sheet); sL = colL(cols, 'Stav'); aL = colL(cols, amt)
        f = (f'=COUNTIFS({S}!${sL}:${sL},"{status}")', None, f'=SUMIFS({S}!${aL}:${aL},{S}!${sL}:${sL},"{status}")')
    else:
        f = cnt_sum(sheet, cols, status, curc, amt, prefix=prefix)
    vals = [f'{sheet}', status + (' (vč. variant)' if prefix else ''), f[0], f[1], f[2], desc]
    for j, v in enumerate(vals, 1):
        c = ws.cell(row=r, column=j, value=v); c.font = BASE
        if j in (4, 5): c.number_format = '#,##0.00;-#,##0.00;-'
    ws.cell(row=r, column=2).fill, ws.cell(row=r, column=2).font = STYLE[cls]
    r += 1

# GP fees summary line
r += 1
ws.cell(row=r, column=1, value='GP poplatky a chargebacky 2026 (strženo z výplat)').font = BOLD
for j in range(1, 7): ws.cell(row=r, column=j).fill = PatternFill('solid', start_color='D9E1F2')
r += 1
for cat, desc in (('CHARGEBACK', 'Chargebacky (sporné platby stržené zpět)'), ('FEE_SERVICE', 'Servisní poplatky GP (POS, GP Care, SIM…)'), ('FEE_SETTLEMENT', 'Poplatky za vypořádání')):
    ws.cell(row=r, column=1, value='GP poplatky a chargebacky').font = BASE
    ws.cell(row=r, column=2, value=cat).font = BASE
    ws.cell(row=r, column=3, value=f'=COUNTIFS({AQ}!${aK}$2:${aK}${last},B{r})').font = BASE
    for j, cur in ((4, 'EUR'), (5, 'CZK')):
        c = ws.cell(row=r, column=j, value=f'=SUMIFS({AQ}!${aA}$2:${aA}${last},{AQ}!${aK}$2:${aK}${last},B{r},{AQ}!${aM}$2:${aM}${last},"{cur}")'); c.font = BASE; c.number_format = '#,##0.00;-#,##0.00;-'
    ws.cell(row=r, column=6, value=desc).font = BASE
    if cat == 'CHARGEBACK': ws.cell(row=r, column=2).fill, ws.cell(row=r, column=2).font = RED, RED_F
    r += 1

# ---- key findings (narrative)
cc = R['cc_rows']
def ssum(rows, cur, pred): return sum(x['Částka'] for x in rows if x['Měna'] == cur and pred(x))
miss = [x for x in cc if x['Stav'] == 'CHYBÍ V GP']
miss_eur, miss_czk = ssum(miss, 'EUR', lambda x: True), ssum(miss, 'CZK', lambda x: True)
gu = R['gp_unmatched']
gp_noren = [x for x in gu if x['Stav'] == 'PLATBA KARTOU BEZ ZÁZNAMU V RENTEONU']
gp_ref = [x for x in gu if x['Stav'] == 'VRATKA NA KARTU BEZ ZÁZNAMU V RENTEONU']
adm = R['adm_rows']
chb = {cur: -sum(x['Částka'] for x in adm if x['Kategorie'] == 'CHARGEBACK' and x['Měna'] == cur) for cur in ('CZK', 'EUR')}
fees = {cur: -sum(x['Částka'] for x in adm if x['Kategorie'] in ('FEE_SERVICE', 'ADM_OTHER') and x['Měna'] == cur) for cur in ('CZK', 'EUR')}
cwi = [x for x in R['direct_rows'] if x['Stav'].startswith('Carwiz International')]
cg_miss = [x for x in R['cg_rows'] if x['Stav'] == 'CHYBÍ V RENTEONU']
sk_st = R['stripe_sk']
br_neg = [b for b in R['broker_rows'] if b['Banka − Renteon (led–říj)'] < -100]
_ur = sorted(((u, c['miss'], c['total']) for u, c in users.items() if c['total'] >= 30), key=lambda x: -x[1] / x[2])
u_top = _ur[:1]; _oth = [x[1] / x[2] * 100 for x in _ur[1:]]
oth_rng = f'{min(_oth):.0f}–{max(_oth):.0f} %' if _oth else ''
miss_pre = [x for x in miss if x['Měsíc'] < '2026-08']
miss_bts = [x for x in miss if x['Pobočka'] == 'BTS']
findings = [
    ('R', (lambda C: f'Karetní platby „chybí v GP" ověřené podle ústřižků z terminálu v přílohách rezervací ({sum(1 for m in MV if m["Ústřižků v Renteonu"])} ze {len(MV)} rezervací má ústřižky): '
          f'{C["NALEZENO"]} plateb v GP/Comgate JE (v Renteonu karta z předautorizace, jiné datum nebo překlep v částce), {C["NALEZENO – JINÁ ČÁSTKA"]} je s jinou částkou, {C["ČEKÁ – prosincový výpis"]} z 30.11. čeká na prosincový výpis, '
          f'{C["PŘEDAUTORIZACE NEDOKONČENA"]} jsou jen nedokončené předautorizace (peníze nestrženy), {C["VRATKA NEDOLOŽENA"] + C["VRATKA NEPROBĚHLA"]} vratky neproběhly, {C["CHYBÍ"]} plateb opravdu chybí. '
          f'Skutečně chybí {sum(m["Skutečně chybí"] or 0 for m in MV if m["Měna"]=="EUR"):,.2f} € + {sum(m["Skutečně chybí"] or 0 for m in MV if m["Měna"]=="CZK"):,.0f} Kč (vč. rozdílů částek). List „Chybejici platby smlouvy".')(Counter(m['Ověřený stav'] for m in MV)) if MV else ''),
    ('R', (f'Uživatel {u_top[0][0]}: {u_top[0][1]} z {u_top[0][2]} jeho karetních plateb ({100*u_top[0][1]/u_top[0][2]:.0f} %) v GP není, u ostatních (s ≥ 30 platbami) je podíl {oth_rng}. Do pole autorizace vyplňuje „1", „0", „!". List „Zamestnanci".' if u_top else '')),
    ('R', f'Vratky na kartu bez dokladu v Renteonu: {len(gp_ref)} vratek, {-sum(x["Částka"] for x in gp_ref if x["Měna"]=="EUR"):,.0f} € + {-sum(x["Částka"] for x in gp_ref if x["Měna"]=="CZK"):,.0f} Kč. '
          'Mezi nimi SK terminál 22.07.2026 15:45–15:58 – série vratek po 800 €. Část jsou kauce vrácené později (protipoložka mimo 45 dní), ale každou je potřeba dohledat.'),
    ('A', f'Platby kartou v GP bez záznamu CC v Renteonu: {len(gp_noren)} transakcí, {sum(x["Částka"] for x in gp_noren if x["Měna"]=="EUR"):,.0f} € + {sum(x["Částka"] for x in gp_noren if x["Měna"]=="CZK"):,.0f} Kč (typicky kauce 800/1 100/1 500 nebo platba zapsaná jiným typem).'),
    ('R', f'Chargebacky stržené GP z výplat 2026: {chb["CZK"]:,.0f} Kč + {chb["EUR"]:,.0f} €. Servisní a ostatní poplatky GP: {fees["CZK"]:,.0f} Kč + {fees["EUR"]:,.0f} €.'),
    ('A', 'Terminály (GP i Comgate) se při párování nerozlišují podle pobočky – popis terminálu v Renteonu ani merchant u GP neodpovídá skutečné pobočce. Páruje se v rámci entity (CZ / SK).'),
    ('R' if cg_miss else 'G', f'Comgate (21.08.–27.11.): {len(R["cg_rows"])} transakcí, {sum(1 for x in R["cg_rows"] if x["Stav"]=="SPÁROVÁNO")} nalezeno v Renteonu (vedené jako CC), {len(cg_miss)} bez záznamu v Renteonu za {sum(x["Částka"] for x in cg_miss):,.2f} € – list „Comgate". 2 páry stržení + vratka (3 000 € a 182,95 €) se vyruší.'),
    ('R', f'Brokeři – hromadné faktury 01–10/2026 vs. platby (list „Brokeri hromadne faktury"): ' + '; '.join(f'{x["Entita"]} {x["Broker"]} {x["Rozdíl"]:+,.2f} €' for x in CO['summary'] if abs(x['Rozdíl']) >= 100) + '. Ostatní sedí do 35 €.'),
    ('R', 'Booking CZ (−26 152 €) = rabat za rok 2025 REB25 14 230,81 € (smluvní srážka z platby 5.10. – náklad, ne dluh; ověřit jen výpočet) + RC 10_26 9 537,96 € ve splatnosti + říjnové rezervace ještě nevyúčtované. Po rezervacích za celý rok nezaplaceno jen '
          f'{sum(i["Nezaplaceno"] for i in BI["items"] if i["Broker"]=="Booking.com" and i["Stav"].startswith("NEZAPL")):,.2f} € (3× nad tolerancí, 3× doúčtovací faktura) + zkráceno {sum(i["Nezaplaceno"] for i in BI["items"] if i["Broker"]=="Booking.com" and i["Stav"]=="ZKRÁCENO"):,.2f} €. Dřívější „6× duplicita 1 258 €" byla chyba – zaplaceny jsou. Čeká reclaim H1 2026 751,05 €.'),
    ('R', 'Discover CZ (−2 356,21 €): Discover zaplatil přesně částky hromadných faktur INV 26 56 (4 870,68) a INV 26 66 (4 984,36), ale jednotlivých faktur za září+říjen je 12 211,25 € → hromadné faktury neobsahovaly všechny jednotlivé faktury. Dohledat v Renteonu, které nejsou v žádné hromadné, a dofakturovat.'),
    ('R', 'CarTrawler CZ (−2 620 €): remittance CTR 5_26 (9.6.) schválena na 2 251,82 €, platba v bance není (9.7. přišlo neidentifikovaných 544,39 €) → chybí 1 707–2 252 €; zbytek je CZ 10/26 1 044,40 € ve splatnosti. CarTrawler SK (−1 214 €) = 10/26 1 149,09 € ve splatnosti + chargeback 65,09 €. „Fully paid" 754,82 € je pravda – zaplaceno 26.3.'),
    ('A', 'Drobní brokeři: Zest červenec 268,59 € nezaplaceno; Enjoy −298,21 € (červenec 210,44 bez platby); BSP CZ září 169,10 €; DoYouSpain SK duben 160 €; Auto Europe krátí o ~5 % podle svých „discrepancies" (CZ −188,88, SK −32,50). AurumCars, BSP SK, Ofran sedí.'),
    ('R', 'Carwiz International (list „Carwiz International"): prošel jsem všech 24 jejich faktur 12/2025–11/2026 a 4 kompenzace (duben, květen, srpen, říjen). Všechny platby RX → Carwiz sedí na faktury minus kompenzace. '
          'CHYBÍ ZÁPOČET: PRG/26/296 2 282,48 € (Carwiz 20.4. psal, že fakturu nemá) a u PRG/26/2801 započetli za Expedii červenec jen 2 654,02 z 4 013,24 (rozdíl 1 359,22 €). '
          'Otevřené zůstává: jejich faktury CZ 998 + 1036 + 1142 = 8 135,67 €, SK 999 + 1053 + 1143 = 2 925,60 €; naše pohledávky CZ 13 510,95 € (vč. 296 a rozdílu 2801), SK 531,96 €. '
          'Saldo: CZ Carwiz dluží nám ~5 375 €, SK dlužíme my 2 394 €. IOS z 24.11. naše pohledávky neobsahuje – neodsouhlasovat. '
          'Doplatek dubnové kompenzace odešel 21.4. z ČS EUR (7 656,19 €, zbytek 657,22 € v květnové kompenzaci).'),
    ('G', f'GP vratky: GP vratku/chargeback odečítá z dalších příjmů (řádky D). U {sum(1 for x in R["gp_refunds"] if "částech" in x["Zápočet"])} vratek je zápočet rozpadlý na části, součet D sedí přesně na vratku u všech; zbytek odečten v téže dávce. Výplaty proto sedí (1 062/1 062). Bez dokladu v Renteonu je {sum(1 for x in R["gp_refunds"] if x["Stav"].startswith("BEZ"))} z {len(R["gp_refunds"])} vratek/chargebacků (z toho chargebacky C bez dobropisu {-sum(x["Částka"] for x in R["gp_refunds"] if x["Typ"]=="chargeback" and x["Stav"].startswith("BEZ") and x["Měna"]=="CZK"):,.0f} Kč + {-sum(x["Částka"] for x in R["gp_refunds"] if x["Typ"]=="chargeback" and x["Stav"].startswith("BEZ") and x["Měna"]=="EUR"):,.0f} € – peníze ztracené, v Renteonu vedené jako zaplacené). List „GP vratky a zapocty".'),
    ('G' if sk_ok == len(R['st_vs_gp']) else 'A', f'SK Stripe: {sk_ok} z {len(R["st_vs_gp"])} plateb STRIPE v Renteonu SK nalezeno v SK Stripe účtu (ověřeno z dashboardu 7.12.); na Fio SK přišly 4 výplaty ({sum(x["Částka"] for x in sk_st["bank_payouts"]):,.2f} €). Žádná chybějící platba kartou (CZ ani SK) se ve Stripe nenašla – ani podle rezervace, ani podle částky ±1 a data ±45 dní, ani podle jména klienta.'),
    ('G', 'Výplaty GP → banka: všech 1 062 výplat v období dorazilo na správný účet (SK přichází ve 2 převodech). Výplaty Stripe → banka: 12/12 dorazilo. Stripe CZ: 354 z 354 kladných plateb v Renteonu nalezeno ve Stripe.'),
]
r += 2
ws.cell(row=r, column=1, value='Hlavní zjištění').font = H2; r += 1
for cls, txt in findings:
    if not txt: continue
    c0 = ws.cell(row=r, column=1, value={'R': 'PROBLÉM', 'A': 'PROVĚŘIT', 'G': 'OK'}[cls]); c0.fill, c0.font = STYLE[cls]
    c = ws.cell(row=r, column=2, value=txt); c.font = BASE; c.alignment = Alignment(wrap_text=True, vertical='top')
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
    ws.row_dimensions[r].height = 15 * max(2, len(txt) // 120 + 1)
    r += 1
r += 1
ws.cell(row=r, column=1, value='Co tato rekonciliace NEpokrývá').font = H2; r += 1
for txt in ['Hotovostní platby (Renteon je v reportu Finance documents nemá – vedou se v pokladně).',
            'Kauce evidované jen u rezervace (ne jako platba ve finančním dokladu) – proto se kauce v GP objevují jako „bez záznamu v Renteonu".',
            'Fakturace z Vyfakturuj (dle zadání vynecháno). Prosinec 2026 (bankovní a GP výpisy zatím nejsou).',
            'Brokeři po rezervacích: Booking jen RC 8–10_26 (SPS ze Sparku), CarTrawler jen od 9_26 (Kefron). Leden–červenec a ostatní brokeři jen součty po měsících.',
            'Comgate: transakce 21.08.–27.11. z exportů ve Sparku.']:
    ws.cell(row=r, column=1, value='•').font = BASE
    c = ws.cell(row=r, column=2, value=txt); c.font = BASE; ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6); r += 1
for j, w in enumerate([30, 52, 10, 16, 16, 62], 1): ws.column_dimensions[get_column_letter(j)].width = w

# ------------------------------------------------------------------ methodology / data checks
ws_k = wb.create_sheet('Kontrola dat a metodika'); sheets['Kontrola dat a metodika'] = ws_k
ws_k['A1'] = 'Zdroje dat a jejich kontrola'; ws_k['A1'].font = H2
src = [
    ('Renteon CZ – Finance documents (Payments)', f'{R["counts"]["renteon_cz"]} plateb, datum vytvoření 01.01.–07.12.2026', 'export od Erika 07.12.2026'),
    ('Renteon SK – Finance documents (Payments)', f'{R["counts"]["renteon_sk"]} plateb', 'export od Erika 07.12.2026 (druhá verze; první obsahovala CZ data)'),
    ('Global Payments – PDF výpisy', f'82 PDF, 5 merchantů, {R["counts"]["gp_card_in"]} karetních transakcí v období', 'kontrola: součet karetních transakcí vs. souhrn v každém PDF (tabulka níže)'),
    ('Fio CZ CZK 2501438835, Fio CZ EUR 2801438837, Fio SK 2702688339', 'CSV výpisy 01–11/2026', 'všechny příjmy načteny'),
    ('Česká spořitelna EUR 2211702263', 'PDF výpisy 01–10/2026 (listopad chybí)', 'kontrola: Celkem přišlo sedí ve všech 9 výpisech; u odchozích chybí v parsování jen drobné bankovní poplatky (do 1,50 €/měsíc)'),
    ('Česká spořitelna 6534456309 (výplaty GP v CZK)', '11 PDF výpisů 01–11/2026', 'kontrola: součet příjmů = „Celkem přišlo" ve všech 11 výpisech'),
    ('Stripe CZ (acct …O9PO)', f'{R["counts"]["stripe_succeeded_2026"]} úspěšných plateb 2026 + výplaty', 'Stripe API'),
]
for j, h in enumerate(['Zdroj', 'Rozsah', 'Kontrola / pozn.'], 1):
    c = ws_k.cell(row=3, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
for i, s_ in enumerate(src, 4):
    for j, v in enumerate(s_, 1): ws_k.cell(row=i, column=j, value=v).font = BASE
rr = 4 + len(src) + 1
ws_k.cell(row=rr, column=1, value='Postup párování karet (v tomto pořadí, každá transakce GP se použije jen jednou)').font = H2; rr += 1
for t in ['P0: posl. 4 číslice karty + částka na cent + měna, ±3 dny (libovolný terminál) – ' + str(R['stats_cc'].get('P0_karta_castka')),
          'P1: částka na cent + měna + terminál pobočky, rozdíl času ≤ 30 min – ' + str(R['stats_cc'].get('P1_presne')) + ' (posl. 4 číslice se liší typicky u Apple/Google Pay)',
          'P2/P3: částka + pobočka, ±1 den / ±5 dní – ' + f"{R['stats_cc'].get('P2_den')} / {R['stats_cc'].get('P3_posun5d')}",
          'P5/P6: součet plateb rezervace = 1 transakce / 1 platba = 2 transakce – ' + f"{R['stats_cc'].get('P5_soucet_rezervace')} / {R['stats_cc'].get('P6_rozdeleno')}",
          'P7: jiná měna (Renteon EUR, terminál CZK), odchylka ≤ 3 % – ' + str(R['stats_cc'].get('P7_jina_mena')),
          'Comgate (až po GP): 1) „ID od klienta" = číslo dokladu (NEXG0434 → OSR/26/n, NEXG0433 → PRG/26/n bez „26") nebo rezervace + shodná částka; 2) částka na cent + pobočka terminálu ±2 dny – ' + str(R['stats_cc'].get('comgate')) + ' plateb.',
          'Kurz EUR/CZK pro orientační přepočty: 24,30 (předpoklad, ne kurz ČNB).']:
    ws_k.cell(row=rr, column=1, value=t).font = BASE; rr += 1
rr += 1
ws_k.cell(row=rr, column=1, value='Kontrola úplnosti GP PDF: součet a počet karetních transakcí vs. souhrnná tabulka po typech karet').font = H2; rr += 1
chk_cols = ['file', 'merchant_id', 'currency', 'period_from', 'period_to', 'brand_cnt', 'card_cnt', 'brand_sum', 'card_sum', 'card_diff']
for j, h in enumerate(['Soubor', 'Merchant', 'Měna', 'Od', 'Do', 'Souhrn: počet', 'Načteno: počet', 'Souhrn: brutto', 'Načteno: brutto', 'Rozdíl'], 1):
    c = ws_k.cell(row=rr, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
rr += 1
for ch in R['gp_checks']:
    for j, k in enumerate(chk_cols, 1):
        c = ws_k.cell(row=rr, column=j, value=ch.get(k)); c.font = BASE
        if k in ('brand_sum', 'card_sum', 'card_diff'): c.number_format = '#,##0.00;-#,##0.00;-'
    if abs(ch.get('card_diff') or 0) > 0.05:
        ws_k.cell(row=rr, column=10).fill = AMB
    rr += 1
ws_k.cell(row=rr + 1, column=1, value='Rozdíly v tabulce = vratky (R) a úhrady dlužné částky (D), které GP v souhrnu prodejů započítává jen částečně. Kladné prodejní transakce sedí u 78 z 82 výpisů přesně; zbývající 3 SK výpisy (08–10/2026) obsahují vratky z dřívějších měsíců a 1 výpis testovací transakci 1 Kč.').font = Font(name=F, size=9, italic=True)
for j, w in enumerate([46, 42, 70, 12, 12, 13, 13, 15, 15, 12], 1): ws_k.column_dimensions[get_column_letter(j)].width = w

# order
order = ['Souhrn', 'Obraty po mesicich', 'Chybejici platby smlouvy', 'Karty Renteon-GP', 'GP bez Renteonu', 'GP vratky a zapocty', 'GP poplatky a chargebacky', 'Zamestnanci', 'Brokeri hromadne faktury', 'Brokeri nezaplaceno', 'Carwiz International', 'Brokeri saldo',
         'Brokeri po mesicich', 'Brokeri drobni doklady', 'Prime prevody', 'Stripe CZ Renteon-Stripe', 'Stripe bez Renteonu', 'Stripe refundy', 'Stripe vyplaty-banka',
         'SK Stripe', 'Comgate', 'GP vyplaty-banka', 'Banka EUR nezarazene', 'GP vsechny transakce', 'Kontrola dat a metodika']
wb._sheets = [wb[n] for n in order]
wb.save(OUT)
print('saved', OUT)
