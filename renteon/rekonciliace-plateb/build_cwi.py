"""Carwiz International: jejich faktury (VVP1) × naše pohledávky (BT doklady na Carwiz) × platby RX → Carwiz × kompenzace z e-mailů."""
import json
D = '/home/claude/recon/'
inv = json.load(open(D + 'brokers/cwi_invoices.json')); R = json.load(open(D + 'results.json'))
fio = json.load(open(D + 'data/fio_all_2026.json'))
SETTLE = {  # jejich faktura -> čím uhrazena (z plateb a kompenzačních e-mailů)
 ('CZ', '7/VVP1/10001'): 'platba 5.2. 2 316,80 + zbytek 2 213,92 kompenzace 04/2026 (PRG/26/153 2 202,76 + dobropis 11,16)',
 ('CZ', '1020/VVP1'): 'platba 5.2. (265,96)',
 ('CZ', '103/VVP1/10001'): 'kompenzace 04/2026 (3 391,66) + platba 21.4. z ČS EUR 7 656,19 (zbytek 657,22 v kompenzaci 05/2026)',
 ('CZ', '236/VVP1/10001'): 'kompenzace 04/2026 + platba 21.4. z ČS EUR', ('CZ', '327/VVP1/10001'): 'kompenzace 04/2026 + platba 21.4. z ČS EUR',
 ('CZ', '416/VVP1/10001'): 'kompenzace 05/2026 (1 326,62) + platba 25.5. 2 414,53',
 ('CZ', '502/VVP1/10001'): 'platba 23.6. 3 206,38 + zbytek 1 727,59 v kompenzaci 08/2026',
 ('CZ', '600/VVP1/10001'): 'kompenzace 08/2026 (4 380,83) + platba 19.8. 12 995,67', ('CZ', '693/VVP1/10001'): 'kompenzace 08/2026 + platba 19.8.',
 ('CZ', '806/VVP1/10001'): 'kompenzace 10/2026 (5 957,53) + platba 29.10. 10 408,74', ('CZ', '882/VVP1/10001'): 'kompenzace 10/2026 + platba 29.10.',
 ('CZ', '998/VVP1/10001'): 'OTEVŘENO (IOS 24.11.)', ('CZ', '1036/VVP1'): 'OTEVŘENO (IOS 24.11.)', ('CZ', '1142/VVP1/10001'): 'OTEVŘENO (vystavena 7.12.)',
 ('SK', '8/VVP1/10001'): 'platba 5.2. 877,98 (− 001/25/759 127,44)',
 ('SK', '104/VVP1/10001'): 'kompenzace 04/2026 SK (218,86) + platba 19.5. 3 743,95', ('SK', '237/VVP1/10001'): 'kompenzace 04/2026 SK + platba 19.5.',
 ('SK', '328/VVP1/10001'): 'kompenzace 04/2026 SK + platba 19.5.', ('SK', '417/VVP1/10001'): 'platba 19.5. (v 3 743,95)',
 ('SK', '503/VVP1/10001'): 'platba 23.6. 1 446,14', ('SK', '601/VVP1/10001'): 'platba 3.8. 1 847,29',
 ('SK', '694/VVP1/10001'): 'kompenzace 10/2026 SK (2 036,24) + platba 29.10. 4 476,08', ('SK', '807/VVP1/10001'): 'kompenzace 10/2026 SK + platba 29.10.',
 ('SK', '883/VVP1/10001'): 'kompenzace 10/2026 SK + platba 29.10.',
 ('SK', '999/VVP1/10001'): 'OTEVŘENO (IOS 24.11.)', ('SK', '1053/VVP1'): 'OTEVŘENO (IOS 24.11.)', ('SK', '1143/VVP1/10001'): 'OTEVŘENO (vystavena 7.12.)'}
rows = []
extra = [{'inv': '1020/VVP1', 'ent': 'CZ', 'delivery': '?', 'total': 265.96, 'items': []}, {'inv': '1036/VVP1', 'ent': 'CZ', 'delivery': '?', 'total': 531.50, 'items': []},
         {'inv': '1053/VVP1', 'ent': 'SK', 'delivery': '?', 'total': 122.20, 'items': []}]
for r in inv + extra:
    st = SETTLE.get((r['ent'], r['inv']), '?')
    rows.append({'Entita': r['ent'], 'Typ': 'Faktura Carwiz → RX (VVP1)', 'Datum': r['delivery'], 'Doklad / text': r['inv'] + ('  ' + ', '.join(f"{a} {b:.2f}" for a, b in r['items']) if r['items'] else '  (jen z výpisu IOS / platby, PDF nemám)'),
                 'Částka': -r['total'], 'Měna': 'EUR', 'Stav': ('Carwiz International – ' + st) if not st.startswith('OTEV') else 'Carwiz International – OTEVŘENO: ' + st})
for d in R['direct_rows']:
    if 'Carwiz' in d['Stav']:
        rows.append({'Entita': d['Entita'], 'Typ': 'Naše pohledávka (BT doklad na Carwiz International)', 'Datum': d['Datum platby'][:10], 'Doklad / text': d['Doklad'], 'Částka': d['Částka'], 'Měna': d['Měna'], 'Stav': d['Stav']})
PAY = {'2026-02-05': 'faktury 7 + 1020 − PRG/26/153 (Carwiz srážku neuznal, 153 pak v kompenzaci 04)', '2026-05-25': 'doplatek kompenzace 05/2026', '2026-06-23': 'CZ: část 502/VVP1; SK: 503/VVP1',
       '2026-08-19': 'doplatek kompenzace 08/2026', '2026-10-29': 'doplatek kompenzace 10/2026', '2026-05-19': 'doplatek kompenzace 04/2026 SK + 417/VVP1', '2026-08-03': '601/VVP1'}
for x in fio:
    if (x.get('amount') or 0) < 0 and (x.get('counter_account') or '').startswith('HR7923600001102655469'):
        dt = '-'.join(reversed(x['date'].split('.')))
        rows.append({'Entita': 'SK' if x['account_label'].startswith('SK') else 'CZ', 'Typ': 'Platba RX → Carwiz International', 'Datum': dt,
                     'Doklad / text': ((x.get('message') or '') + ' ' + (x.get('note') or '')).strip()[:100] or 'CARWIZ', 'Částka': x['amount'], 'Měna': 'EUR', 'Stav': 'SPÁROVÁNO – ' + PAY.get(dt, '?')})
for x in json.load(open(D + 'data/cs_eur_2026.json')):
    if x['amount'] < 0 and 'Carwiz' in (x['name'] + x['detail']):
        rows.append({'Entita': 'CZ', 'Typ': 'Platba RX → Carwiz International', 'Datum': '-'.join(reversed(x['date'].split('.'))), 'Doklad / text': 'ČS EUR 2211702263 → OTP HR96 2407 0001 1006 8885 0',
                     'Částka': x['amount'], 'Měna': 'EUR', 'Stav': 'SPÁROVÁNO – doplatek kompenzace 04/2026 (11 705,07 − 3 391,66 = 8 313,41; zaplaceno 7 656,19, zbytek 657,22 v kompenzaci 05/2026)'})
rows.sort(key=lambda r: (r['Entita'], r['Typ'], r['Datum']))
json.dump(rows, open(D + 'brokers/cwi.json', 'w'), ensure_ascii=False)
for ent in ('CZ', 'SK'):
    oi = -sum(r['Částka'] for r in rows if r['Entita'] == ent and r['Stav'].startswith('Carwiz International – OTEVŘENO') and r['Typ'].startswith('Faktura'))
    orc = sum(r['Částka'] for r in rows if r['Entita'] == ent and r['Typ'].startswith('Naše') and ('OTEVŘENO' in r['Stav'] or 'NEZAPOČTENO' in r['Stav']))
    part = 1359.22 if ent == 'CZ' else 0
    print(ent, 'jejich otevřené', round(oi, 2), '| naše otevřené', round(orc + part, 2), '| saldo (+ = Carwiz dluží nám)', round(orc + part - oi, 2))
