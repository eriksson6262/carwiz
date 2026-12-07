"""Brokeři – položkový seznam toho, co nepřišlo (Booking SPS, CarTrawler Kefron remittance) + drobní brokeři doklad po dokladu."""
import json, re, openpyxl, warnings
from collections import defaultdict
warnings.filterwarnings('ignore')
D = '/home/claude/recon/'
pay = [dict(e, entity='CZ') for e in json.load(open(D + 'data/payments_cz_merged.json'))] + \
      [dict(e, entity='SK') for e in json.load(open(D + 'data/payments_sk_merged.json'))]
bank = json.load(open(D + 'brokers/bank_broker.json'))
items = []
def add(**k): items.append(k)

# ---------------- Booking.com (CZ) – po REZERVACI za celý rok: součet dokladů v Renteonu vs. součet zaplaceného ve všech SPS (RC 12/25 – 10/26)
bk = [e for e in pay if e['entity'] == 'CZ' and 'booking.com' in (e.get('Partner') or '').lower() and e['PaymentTypeCode'] in ('BT', 'TA')]
VOU = json.load(open(D + 'brokers/booking_vouchers.json'))
def sps_rows(tag):
    ws = openpyxl.load_workbook(D + f'brokers/booking_sps_{tag}.xlsx', read_only=True, data_only=True)['Template']
    return [r for r in ws.iter_rows(min_row=8, values_only=True) if r and r[0] not in (None, 'Reservation ID')]
for x in VOU:
    if not x['sps'] or abs(x['diff']) <= 0.05: continue
    reasons = '; '.join(sorted({(s_['reason'] or '') for s_ in x['sps'] if s_['reason'] and not s_['reason'].startswith('1 -')})) or None
    docs = ', '.join(f"{d[0]} {d[2]:.2f}" for d in x['docs'])
    billed_docs = {s_['doc'] for s_ in x['sps']}
    extra = [d for d in x['docs'] if d[0] not in billed_docs and d[1] != 'APPR']
    if x['diff'] < 0: st, todo = 'PŘEPLACENO', 'Booking zaplatil víc než je v Renteonu (opravný účet na nižší částku). Bez akce / případně vrátí.'
    elif reasons and 'Overbilling' in reasons: st, todo = 'NEZAPLACENO – reklamovat', 'Booking odmítl celou částku (nad jeho tolerancí). Doložit cenu a rozporovat v SPS.'
    elif extra and abs(sum(d[2] for d in extra) - x['diff']) < 0.05:
        st = 'NEZAPLACENO – doúčtování'
        todo = 'Doúčtovací faktura (' + ', '.join(d[0] for d in extra) + ') – Booking platí jen jednu fakturu na rezervaci; doplatek měl zaplatit klient na místě, nebo rozporovat.'
    elif x['diff'] < 1: st, todo = 'ZKRÁCENO', 'Haléřový rozdíl po opravném účtu (Booking zaplatil původní účet, opravný označil za duplicitu).'
    else: st, todo = 'ZKRÁCENO', 'Booking zaplatil podle své ceny (jiná kategorie/délka/cena). Rozporovat jen s dokladem o změně na žádost klienta.'
    add(Entita='CZ', Broker='Booking.com', Období=', '.join(sorted({s_['rc'] for s_ in x['sps']})), **{'Rezervace brokera': x['v'], 'Náš doklad': docs,
        'Rezervace': x['docs'][0][4], 'Fakturováno': x['net'], 'Zaplaceno': x['paid'], 'Nezaplaceno': x['diff'], 'Důvod (broker)': reasons, 'Stav': st, 'Co dělat': todo})
# srážky a reclaimy
add(Entita='CZ', Broker='Booking.com', Období='RC 8_26 (platba 05.10.2026)', **{'Rezervace brokera': None, 'Náš doklad': 'REB25 520260006',
    'Rezervace': None, 'Fakturováno': None, 'Zaplaceno': None, 'Nezaplaceno': 14230.81,
    'Důvod (broker)': 'Srážka „520260006 REB25 28.09.2026" z platby RC 8_26 (23 707,32 → 9 476,51 €)',
    'Stav': 'STRŽENO – ověřit', 'Co dělat': 'Booking strhl reclaim přeplatků za no-show H2 2025 (v e-mailu 28.9. píše „previously notified"). Původní oznámení se seznamem rezervací jsem ve Sparku nenašel – vyžádat seznam a ověřit, že šlo opravdu o no-show, ne o realizované pronájmy.'})
add(Entita='CZ', Broker='Booking.com', Období='H1 2026 (oznámeno 28.09.2026)', **{'Rezervace brokera': None, 'Náš doklad': None, 'Rezervace': None,
    'Fakturováno': None, 'Zaplaceno': None, 'Nezaplaceno': 751.05, 'Důvod (broker)': 'Reclaim for overpayments for no-shows H1 2026 (seznam v příloze e-mailu 28.9.)',
    'Stav': 'BUDE STRŽENO', 'Co dělat': 'Termín pro rozporování byl 12.10., Booking 22.10. urgoval. Zatím nestrženo (RC 9_26 zaplacena celá). Projít seznam a případně rozporovat, jinak to strhnou z další platby.'})
# RC 12_24
r11 = sps_rows('rc11')
add(Entita='CZ', Broker='Booking.com', Období='RC 12_24 (SPS z 04.12.2026)', **{'Rezervace brokera': f'{len(r11)} rezervací', 'Náš doklad': f'{r11[0][1]} … {r11[-1][1]}',
    'Rezervace': None, 'Fakturováno': round(sum(r[11] for r in r11), 2), 'Zaplaceno': 0, 'Nezaplaceno': round(sum(r[12] for r in r11), 2),
    'Důvod (broker)': 'Unable to process – Unmatched', 'Stav': 'MIMO 2026 – ověřit',
    'Co dělat': 'Prosinec 2024. Booking 4.12.2026 poslal SPS, kde je všech 41 účtů nezaplacených (Unmatched). Stejný problém jsi řešil 11.11.2025. Ověřit ve výpisech 2025, jestli to přišlo; pokud ne, rozporovat v SPS.'})
# RC 10_26 platba
add(Entita='CZ', Broker='Booking.com', Období='RC 10_26 (SPS 17.11.2026)', **{'Rezervace brokera': '110 řádků', 'Náš doklad': None, 'Rezervace': None,
    'Fakturováno': None, 'Zaplaceno': None, 'Nezaplaceno': 9537.96, 'Důvod (broker)': 'Schváleno k úhradě', 'Stav': 'ČEKÁ – splatnost',
    'Co dělat': 'K 30.11. v bance není; RC 9_26 přišla 3.11. (~4 týdny po SPS), RC 10_26 čekej začátkem prosince.'})
# rezervace, které ještě v žádném SPS nejsou
for x in VOU:
    if x['sps'] or abs(x['net']) < 0.01: continue
    m = x['months'][-1]
    st, todo = (('ČEKÁ – další vyúčtování', 'Ještě nebylo v žádném SPS Bookingu (RC 11_26 zatím nepřišlo).') if m >= '2026-10'
                else ('CHYBÍ VE VYÚČTOVÁNÍ BOOKINGU', 'Rezervace z ' + m + ' není v žádném SPS – zkontrolovat, jestli byla Bookingu fakturována.'))
    add(Entita='CZ', Broker='Booking.com', Období='Renteon ' + m, **{'Rezervace brokera': x['v'], 'Náš doklad': ', '.join(d[0] for d in x['docs']),
        'Rezervace': x['docs'][0][4], 'Fakturováno': x['net'], 'Zaplaceno': None, 'Nezaplaceno': x['net'], 'Důvod (broker)': None, 'Stav': st, 'Co dělat': todo})

# ---------------- CarTrawler – Kefron remittance (od 9_26)
ct = [
    ('CZ', 'CTR 5_26 (remittance 09.06.2026)', 2251.82, 'NEZAPLACENO – urgovat', 'CarTrawler schválil 23 rezervací (duben–květen) za 2 251,82 €, platba v bance NENÍ (přišla jen dodatečná 26-PRG-1122 1 117,31 € 16.7. a neznámých 544,39 € 9.7.). Vyžádat potvrzení platby / doplatit.'),
    ('CZ', 'CTR 6_26', 1808.01, 'ZAPLACENO 06.08.', 'Celé (1 duplicitní řádek 26-PRG-448 63,59 € oprávněně nezaplacen).'),
    ('CZ', 'CTR 7_26', 6395.51, 'ZAPLACENO 03.09.', '5 rezervací „DO Date" (1 272,80 €) zaplaceno později v 8_26 a RFP 5.11.'),
    ('CZ', 'INV-26-47 (8_26)', 8770.30, 'ZAPLACENO 16.10.', '26-PRG-1888 „No Match" 51,62 € zaplaceno 5.11. v RFP nezaplacených.'),
    ('SK', 'INV-26-10 (5_26) + INV-26-12 (6_26)', 1290.66, 'ZAPLACENO 06.08.', 'Celé kromě chargebacku 26-001-567 (65,09 €).'),
    ('SK', 'CTR SK 07_26', 2612.97, 'ZAPLACENO 11.09.', 'Celé.'),
    ('SK', 'INV-26-19 (8_26)', 3052.34, 'ZAPLACENO 19.10.', 'Celé.'),
    ('CZ', 'INV-26-55-09-26', 2849.87, 'ZAPLACENO 05.11.', 'V platbě 2 899,58 € spolu s 143,39 € z RFP nezaplacených a −93,68 € chargeback.'),
    ('CZ', 'INV-26-65-10-26', 1044.40, 'ČEKÁ – splatnost', 'Schváleno 5.11. (22 rezervací), k 30.11. v bance není.'),
    ('SK', 'INV-26-23-09-26', 3526.59, 'ZAPLACENO 05.11.', 'Celé.'),
    ('SK', 'INV-26-28-10-26', 1149.09, 'ČEKÁ – splatnost', 'Schváleno 5.11. (16 rezervací), k 30.11. v bance není. Vysvětluje většinu SK salda −1 214 €.'),
    ('SK', 'INV-26-33-11-26', 908.95, 'ČEKÁ – splatnost', 'Schváleno 2.12. (16 rezervací).'),
]
for ent, inv, amt, st, note in ct:
    add(Entita=ent, Broker='CarTrawler', Období=inv, **{'Rezervace brokera': None, 'Náš doklad': None, 'Rezervace': None, 'Fakturováno': amt, 'Zaplaceno': amt if st.startswith('ZAPL') else None,
        'Nezaplaceno': 0 if st.startswith('ZAPL') else amt, 'Důvod (broker)': 'OK TO PAY', 'Stav': st, 'Co dělat': note})
for ref, bn, amt in (('CZ364667520', '25-PRG-2528', 65.34), ('CZ895011370', '25-PRG-2783', 89.98), ('CZ894268010', '25-OSR-453', 183.63),
                     ('CZ907592210', '26-OSR-5', 114.34), ('CZ900811970', '25-OSR-458', 182.95), ('CZ912427290', '26-PRG-65', 118.58)):
    add(Entita='CZ', Broker='CarTrawler', Období='RFP nezaplacené 12/25–8/26 (09.10.)', **{'Rezervace brokera': ref, 'Náš doklad': None, 'Rezervace': bn,
        'Fakturováno': amt, 'Zaplaceno': amt, 'Nezaplaceno': 0, 'Důvod (broker)': 'FULLY PAID', 'Stav': 'ZAPLACENO 26.03.2026',
        'Co dělat': 'CarTrawler má pravdu: všech 6 rezervací zaplatil 26.03.2026 jednou platbou 754,82 € (Fio CZ EUR).'})
add(Entita='SK', Broker='CarTrawler', Období='INV-26-33-11-26', **{'Rezervace brokera': 'SK865741910', 'Náš doklad': None, 'Rezervace': '26-001-511',
    'Fakturováno': 37.29, 'Zaplaceno': None, 'Nezaplaceno': 37.29, 'Důvod (broker)': 'FULLY PAID', 'Stav': 'BROKER TVRDÍ ZAPLACENO – ověřit', 'Co dělat': 'Ověřit v dřívější remittance.'})
add(Entita='SK', Broker='CarTrawler', Období='INV-26-12-06-26', **{'Rezervace brokera': 'SK871921830', 'Náš doklad': None, 'Rezervace': '26-001-567',
    'Fakturováno': 65.09, 'Zaplaceno': 0, 'Nezaplaceno': 65.09, 'Důvod (broker)': 'ChargeBack', 'Stav': 'STRŽENO', 'Co dělat': 'Klient si u banky vzal peníze zpět; CarTrawler nezaplatí. Případně doložit smlouvu a rozporovat.'})
add(Entita='CZ', Broker='CarTrawler', Období='Chargeback Oct-26', **{'Rezervace brokera': 'CZ905910670', 'Náš doklad': None, 'Rezervace': '26-PRG-1800',
    'Fakturováno': None, 'Zaplaceno': None, 'Nezaplaceno': 7.66, 'Důvod (broker)': 'Chargeback', 'Stav': 'STRŽENO',
    'Co dělat': 'Chargeback −93,68 € (ES947623110, cizí rezervace) strhli 5.11., 19.11. vrátili 86,02 € a ponechali −7,66 € za 26-PRG-1800. Drobnost.'})

# ---------------- drobní brokeři – doklad po dokladu vs. platby v bance (párování částkou)
SMALL = {'Auto Europe': r'auto europe', 'Enjoy Travel': r'enjoy', 'Economy Car Rentals / Zest': r'zest|economy car', 'BSP Auto (Voyage Reduc)': r'bsp|voyage',
         'DoYouSpain (Gesmarket)': r'doyouspain|gesmarket', 'AurumCars': r'aurum', 'Travel Drive': r'travel ?drive', 'Ofran': r'ofran'}
small = []
for name, rx in SMALL.items():
    for ent in ('CZ', 'SK'):
        ren = sorted([e for e in pay if e['entity'] == ent and e['PaymentTypeCode'] in ('BT', 'TA', 'PD') and re.search(rx, (e.get('Partner') or '').lower())], key=lambda e: e['PaymentDate'])
        bk_ = sorted([b for b in bank if b['entity'] == ent and b['broker'] == name], key=lambda b: b['date'])
        if not ren and not bk_: continue
        used = set()
        for e in ren:
            hit = next((i for i, b in enumerate(bk_) if i not in used and abs(b['amount'] - e['Amount']) < 0.02 and b['date'] >= e['PaymentDate'][:10]), None)
            if hit is not None: used.add(hit)
            small.append({'Entita': ent, 'Broker': name, 'Typ': 'Renteon', 'Datum': e['PaymentDate'][:10], 'Doklad / text': e['FinanceDocumentNumber'],
                          'Rezervace': e['BookingNumber'], 'Částka': e['Amount'], 'Měna': e['CurrencyCode'],
                          'Stav': ('SPÁROVÁNO částkou (' + bk_[hit]['date'] + ')') if hit is not None else ('Dobropis' if e['Amount'] < 0 else 'BEZ PLATBY STEJNÉ ČÁSTKY')})
        for i, b in enumerate(bk_):
            small.append({'Entita': ent, 'Broker': name, 'Typ': 'Banka', 'Datum': b['date'], 'Doklad / text': b['text'][:90], 'Rezervace': None,
                          'Částka': b['amount'], 'Měna': b['currency'], 'Stav': 'spárováno' if i in used else 'hromadná / jiná částka'})
json.dump({'items': items, 'small': small}, open(D + 'brokers/broker_items.json', 'w'), ensure_ascii=False, default=str)
from collections import Counter
print(Counter((i['Broker'], i['Stav']) for i in items))
print('Booking nezaplaceno reklamovat:', round(sum(i['Nezaplaceno'] for i in items if i['Broker']=='Booking.com' and i['Stav'].startswith('NEZAPL')),2),
      'zkráceno', round(sum(i['Nezaplaceno'] for i in items if i['Stav']=='ZKRÁCENO'),2),
      'chybí ve vyúčt.', round(sum(i['Nezaplaceno'] for i in items if i['Stav']=='CHYBÍ VE VYÚČTOVÁNÍ BOOKINGU'),2),
      'čeká', round(sum(i['Nezaplaceno'] for i in items if i['Stav']=='ČEKÁ – další vyúčtování'),2))
print(Counter((s['Broker'], s['Entita'], s['Stav'][:12]) for s in small if s['Typ']=='Renteon'))
