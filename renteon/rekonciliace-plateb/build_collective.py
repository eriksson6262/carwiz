"""Hromadné faktury brokerům: součet jednotlivých faktur (BT/TA/PD) z Renteonu po měsících × platby v bance přiřazené k měsíci."""
import json, re
from collections import defaultdict
from datetime import date
D = '/home/claude/recon/'
pay = [dict(e, entity='CZ') for e in json.load(open(D + 'data/payments_cz_merged.json'))] + [dict(e, entity='SK') for e in json.load(open(D + 'data/payments_sk_merged.json'))]
bank = json.load(open(D + 'brokers/bank_broker.json'))
BROKERS = eval('[' + re.search(r"BROKERS = \[(.*?)\n\]", open(D + 'recon.py').read(), re.S).group(1) + ']')
def bp(p):
    p = (p or '').lower()
    for n, rp, _ in BROKERS:
        if re.search(rp, p): return n
due = defaultdict(lambda: defaultdict(float)); cnt = defaultdict(lambda: defaultdict(int))
for e in pay:
    if e['PaymentTypeCode'] in ('BT', 'TA', 'PD'):
        b = bp(e.get('Partner'))
        if b: due[(e['entity'], b)][e['PaymentDate'][:7]] += e['Amount']; cnt[(e['entity'], b)][e['PaymentDate'][:7]] += 1
def prev(m): y, mm = int(m[:4]), int(m[5:7]); return f'{y-1}-12' if mm == 1 else f'{y}-{mm-1:02d}'
# ruční přiřazení plateb k hromadné faktuře (z referencí, remittance a e-mailů)
OVR = {('CZ', 'CarTrawler', '2026-01-06'): '2025', ('CZ', 'CarTrawler', '2026-01-13'): '2025', ('CZ', 'CarTrawler', '2026-03-26'): '2026-01',
       ('CZ', 'CarTrawler', '2026-04-16'): '2026-02', ('CZ', 'CarTrawler', '2026-05-21'): '2026-03', ('CZ', 'CarTrawler', '2026-07-09'): '2026-04',
       ('CZ', 'CarTrawler', '2026-07-16'): '2026-05', ('CZ', 'CarTrawler', '2026-08-06'): '2026-06', ('CZ', 'CarTrawler', '2026-09-03'): '2026-07',
       ('CZ', 'CarTrawler', '2026-10-16'): '2026-08', ('CZ', 'CarTrawler', '2026-11-05'): '2026-09', ('CZ', 'CarTrawler', '2026-11-19'): '2026-09',
       ('SK', 'CarTrawler', '2026-08-06'): '2026-06', ('CZ', 'AurumCars', '2026-01-30'): '2025', ('CZ', 'Ofran', '2026-03-02'): '2026-01',
       ('CZ', 'Discover Car Hire', '2026-02-24'): '2025', ('SK', 'Discover Car Hire', '2026-02-24'): '2025',
       ('CZ', 'Discover Car Hire', '2026-03-02'): '2026-01', ('SK', 'Discover Car Hire', '2026-03-02'): '2026-01',
       ('CZ', 'Discover Car Hire', '2026-03-20'): '2026-02', ('SK', 'Discover Car Hire', '2026-03-20'): '2026-02',
       ('CZ', 'Economy Car Rentals / Zest', '2026-08-25'): '2026-06', ('CZ', 'Enjoy Travel', '2026-06-15'): '2026-04',
       ('CZ', 'Auto Europe', '2026-09-07'): '2026-07', ('CZ', 'Auto Europe', '2026-10-08'): '2026-08', ('CZ', 'Auto Europe', '2026-11-06'): '2026-09',
       ('SK', 'Auto Europe', '2026-09-07'): '2026-08', ('SK', 'Auto Europe', '2026-11-06'): '2026-09', ('SK', 'Auto Europe', '2026-11-24'): '2026-10',
       ('SK', 'BSP Auto (Voyage Reduc)', '2026-09-14'): '2026-07', ('CZ', 'BSP Auto (Voyage Reduc)', '2026-07-02'): '2026-05'}
NOTE = {
 ('CZ', 'Booking.com (Rentalcars)', '2026-08'): 'Booking zaplatil 23 707,32 €, ale strhl 14 230,81 € (REB25 = reclaim přeplatků za no-show H2 2025) → na účet 9 476,51 €.',
 ('CZ', 'Booking.com (Rentalcars)', '2026-09'): '20 zářijových faktur (~3 380 €) Booking zařadil až do RC 10_26 (schváleno 17.11., platba v prosinci).',
 ('CZ', 'Booking.com (Rentalcars)', '2026-10'): 'RC 10_26 schváleno 9 537,96 € (část září + většina října), k 30.11. nezaplaceno – ve splatnosti.',
 ('CZ', 'Discover Car Hire', '2026-04'): 'Duben+květen zaplaceny dohromady přesně (2 633,76 + 7 486,74 = 10 120,50).',
 ('CZ', 'Discover Car Hire', '2026-09'): 'Discover zaplatil přesně částku INV 26 56 (4 870,68). Hromadná faktura tedy NEOBSAHOVALA všechny zářijové faktury z Renteonu – zkontrolovat v Renteonu, které jednotlivé faktury nejsou v žádné hromadné.',
 ('CZ', 'Discover Car Hire', '2026-10'): 'Zaplaceno přesně INV 26 66 (4 984,36) – vyšší než říjen, část září byla nejspíš v ní. Září+říjen dohromady chybí 2 356,21 €.',
 ('SK', 'Discover Car Hire', '2026-08'): 'Srpen–říjen dohromady sedí (+64,58 €) – hranice hromadných faktur ≠ kalendářní měsíc.',
 ('CZ', 'CarTrawler', '2026-04'): 'Duben a květen fakturovány v CTR 5_26 (schváleno 2 251,82 € 9.6.) – tahle platba v bance NENÍ. 9.7. přišlo 544,39 € (nepřiřazeno), 16.7. 1 117,31 € (26-PRG-1122).',
 ('CZ', 'CarTrawler', '2026-01'): 'Leden zaplacen v RFP 26.3. jen 232,92 € (26-OSR-5, 26-PRG-65); zbytek ledna (183 €) ani v remittance není.',
 ('SK', 'CarTrawler', '2026-06'): 'Květen+červen: zaplaceno 1 290,66, chybí 65,09 € = chargeback 26-001-567.',
 ('SK', 'CarTrawler', '2026-10'): 'Schváleno 1 149,09 € (5.11.), ve splatnosti.', ('SK', 'CarTrawler', '2026-11'): 'Schváleno 908,95 € (2.12.), ve splatnosti.',
 ('CZ', 'CarTrawler', '2026-10'): 'Schváleno 1 044,40 € (5.11.), ve splatnosti.',
 ('CZ', 'Auto Europe', '2026-06'): 'Auto Europe platí po „discrepancies and adjustments" (příloha jejich e-mailu) – každý měsíc o ~5 % méně.',
 ('CZ', 'Economy Car Rentals / Zest', '2026-07'): 'Červencová hromadná (268,59 €) nezaplacena – platba „July" 25.8. byla 120,90 = červen.',
 ('CZ', 'BSP Auto (Voyage Reduc)', '2026-09'): 'Září (169,10 €) nezaplaceno.',
 ('SK', 'DoYouSpain (Gesmarket)', '2026-04'): 'Duben 160 € nezaplaceno.',
 ('CZ', 'Enjoy Travel', '2026-07'): 'Červenec (210,44 €) bez platby.',
}
bmap = defaultdict(lambda: defaultdict(list))
for b in bank:
    k = (b['entity'], b['broker']); amt = b['amount'] if b['currency'] == 'EUR' else None
    if amt is None:
        m_ = re.search(r'([\d.]+) EUR', b['text']); amt = float(m_.group(1)) if m_ else b['amount'] / 24.3
    t = b['text']
    m = OVR.get((b['entity'], b['broker'], b['date']))
    if not m:
        r = re.search(r'NO\.RC (\d{1,2})/?(\d{2})', t)
        m = f"20{r.group(2)}-{int(r.group(1)):02d}" if r else prev(b['date'][:7])
    if m.startswith('2025'): m = '2025'
    bmap[k][m].append((b['date'], round(amt, 2), t[:70]))
rows = []; summ = []
for k in sorted(set(due) | set(bmap), key=lambda k: -sum(due[k].values())):
    ent, br = k; cum = 0
    months = sorted(set(due[k]) | {m for m in bmap[k] if m != '2025'})
    for m in months:
        d_ = round(due[k].get(m, 0), 2); ps = bmap[k].get(m, []); p_ = round(sum(x[1] for x in ps), 2)
        diff = round(p_ - d_, 2)
        if m <= '2026-10': cum = round(cum + diff, 2)
        st = ('ZAPLACENO' if abs(diff) < 0.05 else ('ČEKÁ – ve splatnosti' if m >= '2026-11' or (not ps and m == '2026-10') else ('ZAPLACENO VÍC' if diff > 0 else 'NEDOPLACENO')))
        rows.append({'Entita': ent, 'Broker': br, 'Hromadná za měsíc': m, 'Počet faktur': cnt[k].get(m, 0), 'Součet jednotlivých faktur (Renteon)': d_,
                     'Zaplaceno': p_, 'Rozdíl (platba − hromadná)': diff, 'Kumulativně do 10/2026': cum if m <= '2026-10' else None,
                     'Platby': '; '.join(f"{x[0]} {x[1]:.2f}" for x in ps) or None, 'Reference platby': '; '.join(x[2] for x in ps)[:160] or None,
                     'Stav': st, 'Proč / poznámka': NOTE.get((ent, br, m))})
    pre = bmap[k].get('2025', [])
    summ.append({'Entita': ent, 'Broker': br, 'Hromadné faktury 01–10/2026': round(sum(v for m, v in due[k].items() if m <= '2026-10'), 2),
                 'Zaplaceno za 01–10/2026': round(sum(x[1] for m, v in bmap[k].items() if m != '2025' and m <= '2026-10' for x in v), 2),
                 'Rozdíl': cum, 'Platby za 2025 (nezapočteno)': round(sum(x[1] for x in pre), 2) or None})
json.dump({'rows': rows, 'summary': summ}, open(D + 'brokers/collective.json', 'w'), ensure_ascii=False)
for s_ in summ: print(s_)
