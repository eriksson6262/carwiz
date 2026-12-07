"""Transakce z terminálu (GP + Comgate) bez dokladu v Renteonu – dohledání proti všem dokladům Renteonu (všechny typy plateb,
i stornované), párování chargeback ↔ nové stržení. Výstup brokers/terminal_unmatched.json"""
import json, datetime as dt
from openpyxl import load_workbook
R = json.load(open('results.json'))
wb = load_workbook('Rekonciliace_plateb_2026_CZ_SK.xlsx', data_only=True)
ws = wb['GP bez Renteonu']; h = [c.value for c in ws[1]]
G = [dict(zip(h, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[0] and r[11] and 'BEZ ZÁZNAMU' in r[11]]
ws = wb['Comgate']; h = [c.value for c in ws[1]]
C = [dict(zip(h, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[0] and r[12] == 'CHYBÍ V RENTEONU']
D = lambda s: s if isinstance(s, dt.datetime) else dt.datetime.fromisoformat(str(s)[:19])
P = []
for ent, f in (('CZ', 'data/payments_cz_merged.json'), ('SK', 'data/payments_sk_merged.json')):
    for e in json.load(open(f)): e['ent'] = ent; P.append(e)
st = {r['Doklad']: r['Stav'] for r in R['cc_rows']}
st.update({r['Doklad']: r['Stav'] for r in R['direct_rows']})
st.update({r['Doklad']: r['Stav'] for r in R['stripe_rows'] if r['Stav'].startswith('SPÁROVÁNO')})
MV = {m['Doklad']: m for m in json.load(open('brokers/missing_verified.json'))}
T = []
for g in G:
    T.append({'Zdroj': 'GP', 'Entita': 'SK' if g['Merchant'] == '7311240834' else 'CZ', 'Datum': D(g['Datum']), 'Terminál': g['Terminál'] or g['Merchant'],
              'Karta': g['Karta'], 'Měna': g['Měna'], 'Částka': g['Částka'], 'Typ': {'P': 'platba', 'V': 'vratka', 'C': 'chargeback'}[g['Stav'][0]]})
for c in C:
    T.append({'Zdroj': 'Comgate', 'Entita': 'CZ', 'Datum': D(c['Datum Comgate']), 'Terminál': c['Terminál'], 'Karta': None, 'Měna': c['Měna'], 'Částka': c['Částka'], 'Typ': 'platba'})
# chargeback ↔ stržení téže částky stejnou kartou (do 45 dní)
for a in T:
    if a['Typ'] != 'chargeback' or a.get('pair'): continue
    for b in T:
        if b is not a and b['Typ'] == 'platba' and not b.get('pair') and b['Karta'] == a['Karta'] and b['Měna'] == a['Měna'] and abs(b['Částka'] + a['Částka']) < 0.01 and abs((b['Datum'] - a['Datum']).days) <= 45:
            a['pair'] = b['pair'] = True
            note = 'Chargeback a stržení téže částky stejnou kartou – v součtu nula.'
            a['Kategorie'] = b['Kategorie'] = 'BEZ DOPADU – chargeback ↔ stržení'; a['Zjištění'] = b['Zjištění'] = note
            break
# vratka ↔ stržení téže částky stejnou kartou bez dokladu (v libovolném pořadí)
for a in T:
    if a['Typ'] != 'vratka' or a.get('pair'): continue
    for b in T:
        if b is not a and b['Typ'] == 'platba' and not b.get('pair') and b['Karta'] and b['Karta'] == a['Karta'] and abs(b['Částka'] + a['Částka']) < 0.01 and abs((b['Datum'] - a['Datum']).days) <= 45:
            a['pair'] = b['pair'] = True
            a['Kategorie'] = b['Kategorie'] = 'BEZ DOPADU – vratka ↔ stržení'
            a['Zjištění'] = b['Zjištění'] = 'Vratka a stržení téže částky stejnou kartou, ani jedno v Renteonu – v součtu nula (kauce / oprava platby).'
            break
for t in T:
    if t.get('Kategorie'): continue
    best = []
    for e in P:
        if e['ent'] != t['Entita']: continue
        dd = (D(e['PaymentDate']) - t['Datum']).days
        if abs(dd) > 45: continue
        ok = (e['CurrencyCode'] == t['Měna'] and abs(abs(e['Amount']) - abs(t['Částka'])) < 0.02) or (t['Měna'] == 'CZK' and abs(abs(e['AmountDomestic'] or 0) - abs(t['Částka'])) < 1.0)
        if not ok or (e['Amount'] < 0) != (t['Částka'] < 0): continue
        s = st.get(e['FinanceDocumentNumber'], '')
        if s.startswith('SPÁROVÁNO'): continue
        if e['FinanceDocumentNumber'] in MV and MV[e['FinanceDocumentNumber']]['Ověřený stav'] not in ('CHYBÍ', 'PŘEDAUTORIZACE NEDOKONČENA'): continue
        same_card = t['Karta'] and e.get('CardLast4') == t['Karta']
        best.append((0 if same_card else 1, abs(dd), e, s))
    best.sort(key=lambda x: (x[0], x[1]))
    if best:
        _, dd, e, s = best[0]
        doc = f"{e['FinanceDocumentNumber']} ({e['PaymentTypeCode']}, {e['PaymentDate'][:10]}, rez. {e['BookingNumber']}, zapsal {e.get('User')})"
        t['Doklad Renteon'] = e['FinanceDocumentNumber']; t['Rezervace'] = e['BookingNumber']; t['Zapsal'] = e.get('User')
        if s.startswith('STORNO') or s.startswith('Zrušeno'):
            t['Kategorie'] = 'DOKLAD STORNOVÁN'; t['Zjištění'] = f'Doklad {doc} je v Renteonu stornovaný dobropisem, ale peníze se na terminálu pohnuly – {"chybí platný doklad k přijaté platbě" if t["Částka"] > 0 else "vratka proběhla, v Renteonu zrušena"}.'
        elif e['PaymentTypeCode'] != 'CC':
            t['Kategorie'] = 'JINÝ TYP PLATBY'; t['Zjištění'] = f'V Renteonu jako {e["PaymentTypeCode"]} místo karty: {doc}.'
        elif e['FinanceDocumentNumber'] in MV:
            t['Kategorie'] = 'PATŘÍ K „CHYBĚJÍCÍ" PLATBĚ'; t['Zjištění'] = f'Pravděpodobně platba k dokladu {doc} (stejná částka, {"stejná" if best[0][0] == 0 else "jiná"} karta, {dd} dní).'
        else:
            t['Kategorie'] = 'MOŽNÝ DOKLAD'; t['Zjištění'] = f'Možný doklad: {doc}.'
    else:
        t['Kategorie'] = 'BEZ DOKLADU V RENTEONU'; t['Zjištění'] = 'V Renteonu žádný doklad se stejnou částkou (±45 dní, všechny typy plateb).'
# platby ověřené ve Vyfakturuj (RX Auto s.r.o.; RX Auto SK a Carnetto RX bez shody) – dlouhodobé pronájmy placené kartou na terminálu
VF = {('2026-01-02', 3025.0): 'FA 2026164 (2.1.2026, pronájem Ford Transit 8H19582, úhrada kartou)',
      ('2026-01-13', 26500.0): 'FA 2026165 (13.1.2026, poškození Ford Transit 8H19582, úhrada kartou)',
      ('2026-05-04', 5445.0): 'FA 2026813 (4.5.2026, pronájem Škoda Kodiaq 8H85913, úhrada kartou)',
      ('2026-07-16', 29027.9): 'FA 20261262 (16.7.2026, pronájem Škoda Kodiaq RS 8H85974 16.7.–15.8., úhrada kartou)'}
for t in T:
    k = (t['Datum'].strftime('%Y-%m-%d'), round(t['Částka'], 2))
    if k in VF:
        t['Kategorie'] = 'FAKTURA VE VYFAKTURUJ'; t['Doklad Renteon'] = None
        t['Zjištění'] = f'Není v Renteonu, ale je to faktura ve Vyfakturuj {VF[k]} – v pořádku.'
for t in T:
    t['Datum'] = t['Datum'].strftime('%Y-%m-%d %H:%M'); t.pop('pair', None)
json.dump(T, open('brokers/terminal_unmatched.json', 'w'), ensure_ascii=False, indent=1)
from collections import defaultdict
s = defaultdict(lambda: [0, 0.0, 0.0])
for t in T:
    k = (t['Kategorie'], t['Typ']); s[k][0] += 1; s[k][1 if t['Měna'] == 'EUR' else 2] += t['Částka']
for k, v in sorted(s.items()): print(f'{k[0]:32s} {k[1]:10s} {v[0]:3d} EUR {v[1]:10.2f} CZK {v[2]:10.2f}')
for t in sorted(T, key=lambda t: (t['Kategorie'], t['Datum'])):
    print(t['Kategorie'][:14], t['Entita'], t['Datum'], t['Terminál'], t['Karta'], t['Částka'], t['Měna'], '|', t['Zjištění'][:140])
