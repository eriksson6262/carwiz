#!/usr/bin/env python3
"""Rekonciliace plateb RX Auto 2026 (CZ + SK).

Zdroje:
  Renteon Finance documents (Payments + Finance documents) CZ/SK
  Global Payments PDF výpisy (karetní transakce, ADM řádky, výplaty)
  Fio CSV (CZ CZK, CZ EUR, SK EUR), ČS PDF (CZ CZK - účet výplat GP CZK)
  Stripe CZ (charges + payouts přes API)

Výstup: results.json pro build_xlsx.py
"""
import json, re
from collections import defaultdict, Counter
from datetime import datetime, timedelta

D = '/home/claude/recon/data/'
load = lambda f: json.load(open(D + f))

PERIOD_START = datetime(2026, 1, 1)
GP_END = datetime(2026, 11, 30, 23, 59)     # poslední GP výpis pokrývá listopad
BANK_END = datetime(2026, 11, 30, 23, 59)   # poslední bankovní výpis = listopad
STRIPE_END = datetime(2026, 12, 7, 23, 59)

def pdt(s):
    return datetime.fromisoformat(s) if s else None

def ddt(date, time=None):
    d = datetime.strptime(date, '%d.%m.%Y')
    if time:
        h, m = map(int, time.split(':')); d = d.replace(hour=h, minute=m)
    return d

cents = lambda x: int(round((x or 0) * 100))

# ----------------------------------------------------------------- RENTEON
pay = []
for ent, f in (('CZ', 'payments_cz_merged.json'), ('SK', 'payments_sk_merged.json')):
    for r in load(f):
        r = dict(r); r['entity'] = ent; r['dt'] = pdt(r['PaymentDate']); pay.append(r)
for i, r in enumerate(pay): r['rid'] = i

# ----------------------------------------------------------------- GP
gp = load('gp_all_2026.json')
MERCHANT_OFFICE = {'412230002': 'PRG', '7700552605': 'PRG', '7700486129': 'PRG', '412230001': 'OSR', '7311240834': 'BTS'}
# fyzické umístění terminálu (zjištěno z párování): 617587 je u GP pod merchantem Ostrava, ale stojí v Praze; 570590 opačně
TERMINAL_OFFICE = {'476426': 'PRG', '619996': 'PRG', '617587': 'PRG', '428239': 'OSR', '570590': 'OSR', '11292316': 'BTS'}
for i, g in enumerate(gp):
    g['gid'] = i
    g['merchant_office'] = MERCHANT_OFFICE.get(g['merchant_id'])
    g['office'] = TERMINAL_OFFICE.get(str(g.get('terminal_id')), g['merchant_office'])
    g['dt'] = ddt(g['date'], g.get('time'))
    g['has_time'] = bool(g.get('time'))
gp_card_all = [g for g in gp if g['kind'] == 'CARD']
# deduplikace: stejná transakce se může objevit ve dvou výpisech (vratky v Pohľadávky / opakovaně)
seen = {}; gp_card = []; gp_dups = []
for g in gp_card_all:
    k = (g['merchant_id'], g['currency'], g['date'], g.get('time'), g['card_last4'], cents(g['amount_gross']), g.get('tx_type'))
    if k in seen and seen[k]['source_file'] != g['source_file']:
        gp_dups.append(g); continue
    seen[k] = g; gp_card.append(g)
# Vratky (R), chargebacky (C) a jejich zápočty (D): GP u nich často uvádí datum PŮVODNÍ platby, ale patří do období výpisu,
# ve kterém jsou. D = část vratky/chargebacku, kterou GP započetl proti dalším příjmům (snížil výplatu) – není to další pohyb peněz.
def _pd(s_): return datetime.strptime(s_, '%d.%m.%Y') if s_ else None
for g in gp_card:
    g['p_from'], g['p_to'] = _pd(g.get('period_from')), _pd(g.get('period_to'))
    g['eff'] = g['dt']
    if g.get('tx_type') in ('R', 'C', 'D') and g['p_from'] and not (g['p_from'] <= g['dt'] <= g['p_to'] + timedelta(days=1)):
        g['eff'] = g['p_from']; g['orig_date'] = True
_par = {}
for g in gp_card:
    if g.get('tx_type') in ('R', 'C'): _par.setdefault((g['merchant_id'], g['currency'], g['card_last4'], g['date'], g.get('time')), g)
for g in gp_card:
    if g.get('tx_type') == 'D':
        p_ = _par.get((g['merchant_id'], g['currency'], g['card_last4'], g['date'], g.get('time')))
        g['parent'] = p_['gid'] if p_ else None
        if p_: p_.setdefault('d_rows', []).append(g['gid'])
gp_card_in = [g for g in gp_card if PERIOD_START <= g['eff'] <= GP_END]
gp_card_before = [g for g in gp_card if g['dt'] < PERIOD_START]

# ================================================================= 1) KARTY: Renteon CC <-> GP
cc_all = [r for r in pay if r['PaymentTypeCode'] == 'CC']
# Krok 0: dobropis (APPR, záporný) ruší účet se stejnou částkou v téže rezervaci -> obě položky bez dopadu
storno_cc = {}
_byb = defaultdict(list)
for r in cc_all: _byb[(r['entity'], r['BookingNumber'], r['CurrencyCode'])].append(r)
for r in sorted(cc_all, key=lambda x: x['dt']):
    if r['FinanceDocumentSubTypeCode'] != 'APPR' or r['Amount'] >= 0 or r['rid'] in storno_cc: continue
    opp = [x for x in _byb[(r['entity'], r['BookingNumber'], r['CurrencyCode'])]
           if x['rid'] not in storno_cc and x['FinanceDocumentSubTypeCode'] != 'APPR' and cents(x['Amount']) == -cents(r['Amount']) and x['dt'] <= r['dt'] + timedelta(days=1)]
    if opp:
        o = sorted(opp, key=lambda x: x['dt'])[0]   # nejstarší = původní stornovaný doklad
        storno_cc[r['rid']] = o['FinanceDocumentNumber']; storno_cc[o['rid']] = r['FinanceDocumentNumber']
cc = [r for r in cc_all if r['rid'] not in storno_cc]
match_cc = {}      # rid -> (status, [gid...], note)
used_g = set()

def assign(pairs, status):
    pairs.sort(key=lambda x: x[0])
    n = 0
    for score, rid, gids, note in pairs:
        if rid in match_cc or any(g in used_g for g in gids): continue
        match_cc[rid] = (status, gids, note); used_g.update(gids); n += 1
    return n

# Terminály NEROZLIŠUJEME podle pobočky (popis terminálu neodpovídá pobočce) – párujeme v rámci entity: CZ (všechny CZ terminály) / SK
def ent_g(g): return 'SK' if g['merchant_id'] == '7311240834' else 'CZ'
idx = defaultdict(list)  # (entita, currency, cents) -> gp rows  (bez D – to jsou jen zápočty vratek)
for g in gp_card_in:
    if g.get('tx_type') != 'D': idx[(ent_g(g), g['currency'], cents(g['amount_gross']))].append(g)
idx_any = defaultdict(list)
for g in gp_card_in:
    if g.get('tx_type') != 'D': idx_any[(g['currency'], cents(g['amount_gross']))].append(g)

def passes_exact(max_minutes=None, max_days=None, any_office=False):
    pairs = []
    for r in cc:
        if r['rid'] in match_cc: continue
        key_c = cents(r['Amount'])
        cands = idx_any[(r['CurrencyCode'], key_c)] if any_office else idx[(r['entity'], r['CurrencyCode'], key_c)]
        for g in cands:
            if g['gid'] in used_g: continue
            if any_office and ent_g(g) == r['entity']: continue
            delta = abs((g['dt'] - r['dt']).total_seconds())
            if max_minutes is not None:
                if not g['has_time'] or delta > max_minutes * 60: continue
            else:
                if abs((g['dt'].date() - r['dt'].date()).days) > max_days: continue
            pairs.append((delta, r['rid'], [g['gid']], None))
    return pairs

stats_cc = Counter()
# P0: posl. 4 číslice karty + částka + měna, ±3 dny (libovolný terminál)
pairs = []
for r in cc:
    l4 = r.get('CardLast4')
    if not l4: continue
    for g in idx_any[(r['CurrencyCode'], cents(r['Amount']))]:
        if g['gid'] in used_g or g['card_last4'] != l4: continue
        dd = abs((g['dt'].date() - r['dt'].date()).days)
        if dd <= 3: pairs.append((dd * 86400 + abs((g['dt'] - r['dt']).total_seconds()) / 1000, r['rid'], [g['gid']], None))
stats_cc['P0_karta_castka'] = assign(pairs, 'SPÁROVÁNO')
stats_cc['P1_presne'] = assign(passes_exact(max_minutes=30), 'SPÁROVÁNO')
stats_cc['P2_den'] = assign(passes_exact(max_days=1), 'SPÁROVÁNO')
stats_cc['P3_posun5d'] = assign(passes_exact(max_days=5), 'SPÁROVÁNO – posun data')
stats_cc['P4_jina_pobocka'] = assign(passes_exact(max_days=1, any_office=True), 'SPÁROVÁNO – jiná pobočka/terminál')
# PR: vratky/dobropisy na kartu vs. GP R/C – datum Renteonu v období výpisu GP (GP uvádí datum původní platby)
pairs = []
for r in cc:
    if r['rid'] in match_cc or r['Amount'] >= 0: continue
    for g in idx_any[(r['CurrencyCode'], cents(r['Amount']))]:
        if g['gid'] in used_g or g.get('tx_type') not in ('R', 'C'): continue
        in_per = g['p_from'] and g['p_from'] - timedelta(days=5) <= r['dt'] <= g['p_to'] + timedelta(days=6)
        if not (in_per or abs((g['dt'] - r['dt']).days) <= 5): continue
        card_ok = r.get('CardLast4') and r.get('CardLast4') == g['card_last4']
        pairs.append(((0 if card_ok else 1) * 1e9 + abs((g['eff'] - r['dt']).total_seconds()), r['rid'], [g['gid']],
                      (f"GP {'chargeback' if g.get('tx_type') == 'C' else 'vratka'} ve výpisu {g['source_file']} s datem původní platby {g['date']}" if g.get('orig_date') else None)))
stats_cc['PR_vratky'] = assign(pairs, 'SPÁROVÁNO – vratka/chargeback')

# P5: součet více Renteon plateb téže rezervace v jeden den = 1 GP transakce
pairs = []
grp = defaultdict(list)
for r in cc:
    if r['rid'] in match_cc: continue
    grp[(r['entity'], r['BookingNumber'], r['dt'].date(), r['CurrencyCode'], r['entity'], r['Amount'] > 0)].append(r)
for k, rs in grp.items():
    if len(rs) < 2: continue
    tot = cents(sum(x['Amount'] for x in rs))
    for g in idx[(k[4], k[3], tot)]:
        if g['gid'] in used_g: continue
        if abs((g['dt'].date() - k[2]).days) > 1: continue
        pairs.append((abs((g['dt'] - rs[0]['dt']).total_seconds()), tuple(x['rid'] for x in rs), g['gid']))
pairs.sort(key=lambda x: x[0]); n5 = 0
for _, rids, gid in pairs:
    if gid in used_g or any(x in match_cc for x in rids): continue
    for x in rids: match_cc[x] = ('SPÁROVÁNO – součet plateb rezervace', [gid], f'{len(rids)} plateb v Renteonu = 1 transakce GP')
    used_g.add(gid); n5 += 1
stats_cc['P5_soucet_rezervace'] = n5

# P6: jedna Renteon platba = 2 GP transakce (zaplaceno dvěma kartami / ve dvou krocích) téhož dne
gp_by_day = defaultdict(list)
for g in gp_card_in:
    if g['gid'] not in used_g: gp_by_day[(ent_g(g), g['currency'], g['dt'].date())].append(g)
n6 = 0
for r in cc:
    if r['rid'] in match_cc: continue
    target = cents(r['Amount']); day = r['dt'].date()
    cand = [g for d in (day, day + timedelta(days=1)) for g in gp_by_day[(r['entity'], r['CurrencyCode'], d)] if g['gid'] not in used_g]
    found = None
    for a in range(len(cand)):
        for b in range(a + 1, len(cand)):
            if cents(cand[a]['amount_gross']) + cents(cand[b]['amount_gross']) == target and (cand[a]['amount_gross'] > 0) == (r['Amount'] > 0):
                found = (cand[a], cand[b]); break
        if found: break
    if found:
        match_cc[r['rid']] = ('SPÁROVÁNO – rozděleno na 2 transakce', [found[0]['gid'], found[1]['gid']], 'Renteon 1 platba = 2 transakce GP')
        used_g.update([found[0]['gid'], found[1]['gid']]); n6 += 1
stats_cc['P6_rozdeleno'] = n6

# P7: měnový rozdíl – v Renteonu EUR, na terminálu CZK (nebo naopak), stejný den, odchylka ≤ 3 %
pairs = []
for r in cc:
    if r['rid'] in match_cc: continue
    other = 'CZK' if r['CurrencyCode'] == 'EUR' else 'EUR'
    for d in (r['dt'].date() + timedelta(days=x) for x in (-1, 0, 1)):
        for g in gp_by_day.get((r['entity'], other, d), []):
            if g['gid'] in used_g or (g['amount_gross'] > 0) != (r['Amount'] > 0): continue
            if other == 'CZK':
                ref = abs(r['AmountDomestic'] or 0); val = abs(g['amount_gross'])
            else:
                ref = abs(r['Amount'] or 0); val = abs(g['amount_gross']) * 24.3   # orientační kurz EUR/CZK
            if ref == 0: continue
            dev = abs(val - ref) / ref
            if dev <= 0.03:
                pairs.append((dev, r['rid'], [g['gid']], f'v Renteonu {r["CurrencyCode"]}, terminál účtoval {other} (odchylka {dev*100:.1f} %)'))
stats_cc['P7_jina_mena'] = assign(pairs, 'SPÁROVÁNO – jiná měna')

# Comgate: terminály NEXG0434 (OSR) a NEXG0433 (PRG) – transakce z exportů Comgate (Spark), v Renteonu vedené jako CC
CG_OFFICE = {'NEXG0434': 'OSR', 'NEXG0433': 'PRG'}
cg_tx = load('comgate_tx.json')
for i, t in enumerate(cg_tx):
    t['cid'] = i; t['dt'] = datetime.strptime(t['paid'], '%Y-%m-%d %H:%M:%S'); t['office'] = CG_OFFICE[t['term']]
    t['signed'] = t['amt']  # vratky jsou v exportu už záporné
match_cg = {}   # rid -> cid
cg_used = {}    # cid -> (rid, how)
_cg_pool = [r for r in cc if r['rid'] not in match_cc and r['entity'] == 'CZ']
def _cg_doc_cands(t):
    k = (t['idk'] or '').strip()
    if not k: return []
    names = set()
    if k.upper().startswith('26-'): names.add(('B', k.upper()))
    elif k.isdigit():
        for off in ('PRG', 'OSR'):
            if len(k) >= 5 and k.startswith('26'): names.add(('D', f'{off}/26/{int(k[2:])}'))
            names.add(('D', f"{off}/26/{int(k)}")); names.add(('B', f"26-{off}-{int(k)}"))
    out = []
    for r in _cg_pool:
        if r['rid'] in match_cg: continue
        for typ, nm in names:
            if (typ == 'D' and r['FinanceDocumentNumber'] == nm) or (typ == 'B' and (r['BookingNumber'] or '').upper() == nm):
                out.append((typ, r))
    return out
# A) podle "ID od klienta" (číslo dokladu / rezervace) + shodná částka
for t in sorted(cg_tx, key=lambda t: t['dt']):
    cands = [(typ, r) for typ, r in _cg_doc_cands(t) if r['CurrencyCode'] == t['cur'] and cents(r['Amount']) == cents(t['signed'])]
    cands.sort(key=lambda x: (x[0] != 'D', abs((x[1]['dt'] - t['dt']).total_seconds())))
    if cands:
        typ, r = cands[0]; match_cg[r['rid']] = t['cid']; cg_used[t['cid']] = (r['rid'], 'ID od klienta = ' + ('doklad' if typ == 'D' else 'rezervace'))
# B) částka + pobočka + datum ±2 dny
for t in sorted(cg_tx, key=lambda t: t['dt']):
    if t['cid'] in cg_used: continue
    cands = [r for r in _cg_pool if r['rid'] not in match_cg and r['CurrencyCode'] == t['cur']
             and cents(r['Amount']) == cents(t['signed']) and abs((r['dt'] - t['dt']).total_seconds()) <= 2 * 86400]
    if cands:
        r = min(cands, key=lambda r: abs((r['dt'] - t['dt']).total_seconds()))
        match_cg[r['rid']] = t['cid']; cg_used[t['cid']] = (r['rid'], 'částka + pobočka + datum ±2 dny')
# C) ID od klienta sedí, ale částka ne
for t in sorted(cg_tx, key=lambda t: t['dt']):
    if t['cid'] in cg_used: continue
    cands = [(typ, r) for typ, r in _cg_doc_cands(t) if r['CurrencyCode'] == t['cur']]
    if cands:
        typ, r = cands[0]; match_cg[r['rid']] = t['cid']
        cg_used[t['cid']] = (r['rid'], f"ID od klienta sedí, ROZDÍL ČÁSTKY: Renteon {r['Amount']:.2f} vs Comgate {t['signed']:.2f}")

# D) stejná pobočka, čas ±20 min, ale jiná částka (překlep v Renteonu / jiná částka na terminálu)
for t in sorted(cg_tx, key=lambda t: t['dt']):
    if t['cid'] in cg_used or t['refund']: continue
    cands = [r for r in _cg_pool if r['rid'] not in match_cg and r['CurrencyCode'] == t['cur'] and r['Amount'] > 0
             and abs((r['dt'] - t['dt']).total_seconds()) <= 1200]
    if cands:
        r = min(cands, key=lambda r: abs((r['dt'] - t['dt']).total_seconds()))
        match_cg[r['rid']] = t['cid']
        cg_used[t['cid']] = (r['rid'], f"stejný čas, ROZDÍL ČÁSTKY: Renteon {r['Amount']:.2f} vs Comgate {t['signed']:.2f} (rozdíl {t['signed']-r['Amount']:+.2f})")
stats_cc['comgate'] = len(match_cg)
# platba + vratka stejné částky na Comgate bez záznamu v Renteonu (kauce / storno) – bez dopadu
_cg_pair = {}
for t in sorted(cg_tx, key=lambda t: t['dt']):
    if t['cid'] in cg_used or not t['refund']: continue
    o = [x for x in cg_tx if x['cid'] not in cg_used and x['cid'] not in _cg_pair and not x['refund'] and x['term'] == t['term']
         and cents(x['amt']) == -cents(t['amt']) and timedelta(0) <= t['dt'] - x['dt'] <= timedelta(days=14)]
    if o:
        x = max(o, key=lambda x: x['dt']); _cg_pair[x['cid']] = t['cid']; _cg_pair[t['cid']] = x['cid']
_rid_rows = {r['rid']: r for r in cc_all}
_gp_matched_by_amount = {}
cg_rows = []
for t in sorted(cg_tx, key=lambda t: t['dt']):
    u = cg_used.get(t['cid']); r = _rid_rows[u[0]] if u else None
    alt = None
    if not r:
        # informativně: není ta platba v Renteonu už spárovaná s GP? (dvojí zápis / jiná karta)
        al = [x for x in cc if x['rid'] in match_cc and x['entity'] == 'CZ' and x['CurrencyCode'] == t['cur']
              and cents(x['Amount']) == cents(t['signed']) and abs((x['dt'] - t['dt']).total_seconds()) <= 3 * 86400]
        if al: alt = 'stejná částka v Renteonu ' + ', '.join(x['FinanceDocumentNumber'] for x in al) + ' – ta je ale spárovaná s GP'
    cg_rows.append({'Terminál': t['term'], 'Pobočka': t['office'], 'Datum Comgate': t['dt'], 'ID od klienta': t['idk'] or None,
                    'Měna': t['cur'], 'Částka': t['signed'], 'Vratka': 'ano' if t['refund'] else None, 'Export': t['src'],
                    'Doklad Renteon': r['FinanceDocumentNumber'] if r else None, 'Rezervace': r['BookingNumber'] if r else None,
                    'Částka Renteon': r['Amount'] if r else None, 'Datum Renteon': r['dt'] if r else None,
                    'Stav': ('SPÁROVÁNO' if 'ROZDÍL' not in u[1] else 'ROZDÍL ČÁSTKY') if u else ('Stržení a vrácení stejné částky – bez dopadu' if t['cid'] in _cg_pair else 'CHYBÍ V RENTEONU'),
                    'Jak spárováno / poznámka': (u[1] if u else (f"protipoložka {cg_tx[_cg_pair[t['cid']]]['dt']:%d.%m.%Y}" if t['cid'] in _cg_pair else alt))})

cc_rows = []
for r in cc_all:
    st = match_cc.get(r['rid'])
    if r['rid'] in storno_cc:
        st = ('STORNOVÁNO DOBROPISEM – bez dopadu', [], f"protidoklad {storno_cc[r['rid']]}")
    if not st and r['rid'] in match_cg:
        t = cg_tx[match_cg[r['rid']]]; how = cg_used[t['cid']][1]
        st = ('SPÁROVÁNO – Comgate' if 'ROZDÍL' not in how else 'COMGATE – ROZDÍL ČÁSTKY', [], f"Comgate {t['term']} {t['dt']:%d.%m.%Y %H:%M} {t['signed']:.2f} {t['cur']} ({how})")
    if st:
        status, gids, note = st; gl = [gp[g] for g in gids]
    else:
        gl = []; note = None
        if abs(r['Amount'] or 0) < 1:
            status = 'Zanedbatelná částka (< 1) – bez dopadu'
        elif r['dt'] > GP_END:
            status = 'MIMO OBDOBÍ (prosinec – výpis GP ještě není)'
        elif r['FinanceDocumentSubTypeCode'] == 'APPR':
            status = 'DOBROPIS NA KARTU – vratka v GP nenalezena'
        elif r['Amount'] < 0:
            status = 'CHYBÍ V GP – vratka z Renteonu nenalezena na terminálu'
        else:
            status = 'CHYBÍ V GP'
    cc_rows.append({
        'Entita': r['entity'], 'Pobočka': r['OfficeCode'], 'Datum platby': r['dt'], 'Doklad': r['FinanceDocumentNumber'],
        'Typ dokladu': r['FinanceDocumentSubTypeCode'], 'Rezervace': r['BookingNumber'], 'Klient': r.get('Client'), 'Partner': r['Partner'],
        'Měna': r['CurrencyCode'], 'Částka': r['Amount'], 'Částka CZK (Renteon)': r['AmountDomestic'],
        'Stav': status, 'GP datum': ', '.join(f"{g['date']} {g.get('time') or ''}".strip() for g in gl) or None,
        'GP částka': (sum(g['amount_gross'] for g in gl) if gl else None), 'GP měna': (gl[0]['currency'] if gl else None),
        'GP karta': ', '.join(g['card_last4'] for g in gl) or None, 'GP terminál/merchant': ', '.join(f"{g['merchant_id']}" for g in gl) or None,
        'GP výpis': ', '.join(sorted({g['source_file'] for g in gl})) or None,
        'Karta Renteon (posl.4)': r.get('CardLast4'), 'Autorizace': r.get('CreditCardAutorizationNumber'), 'POS Renteon': r.get('Pos'),
        'Zapsal (Renteon)': r.get('UserCharged'),
        'Poznámka': '; '.join(x for x in [note,
            ('jiné posl. 4 číslice v GP (' + ', '.join(g['card_last4'] for g in gl) + ') – nejspíš Apple/Google Pay') if gl and r.get('CardLast4') and all(g['card_last4'] != r.get('CardLast4') for g in gl) else None,
            ('terminál ' + str(gl[0].get('terminal_id')) + ' je u GP pod merchantem ' + str(gl[0]['merchant_office'])) if gl and gl[0]['merchant_office'] != gl[0]['office'] else None] if x) or None})

# platba + vratka stejné částky v téže rezervaci (do 1 dne), obě bez GP → zrušeno v Renteonu, bez dopadu
_mr = [x for x in cc_rows if x['Stav'] in ('CHYBÍ V GP', 'CHYBÍ V GP – vratka z Renteonu nenalezena na terminálu')]
for n in [x for x in _mr if x['Částka'] < 0]:
    p = [x for x in _mr if x['Částka'] > 0 and x['Rezervace'] == n['Rezervace'] and x['Měna'] == n['Měna'] and cents(x['Částka']) == -cents(n['Částka'])
         and abs((x['Datum platby'] - n['Datum platby']).total_seconds()) <= 86400 and x['Stav'] == 'CHYBÍ V GP']
    if p:
        for x in (p[0], n):
            x['Stav'] = 'Zrušeno v Renteonu (platba + vratka) – bez dopadu'
            x['Poznámka'] = '; '.join(y for y in [x['Poznámka'], f"protipoložka {(n if x is p[0] else p[0])['Doklad']}"] if y)

# ADM (poplatky, chargebacky) – období 2026
adm_rows = []
for g in gp:
    if g['kind'] != 'ADM' or not (PERIOD_START <= g['dt'] <= GP_END): continue
    adm_rows.append({'Merchant': g['merchant_id'], 'Pobočka': g['office'], 'Datum': g['dt'], 'Kategorie': g.get('category'),
                     'Popis': g.get('description'), 'Typ': g.get('tx_type'), 'Měna': g['currency'], 'Částka': g['amount_gross'], 'Výpis': g['source_file']})

# ================================================================= 2) BANKA
fio = load('fio_all_2026.json'); cs = load('cs_all_2026.json')
bank = []
for r in fio:
    if not r['amount'] or r['amount'] <= 0: continue
    ent = 'SK' if r['account_label'].startswith('SK') else 'CZ'
    bank.append({'acct': r['account_label'], 'entity': ent, 'dt': datetime.strptime(r['date'], '%d.%m.%Y'), 'amount': r['amount'],
                 'currency': r['currency'], 'name': (r['counter_name'] or '').strip(), 'vs': r['vs'],
                 'text': ' '.join(x for x in (r['counter_name'], r['message'], r['note'], r['specification']) if x),
                 'ref': r['op_id']})
for r in cs:
    if r['amount'] <= 0: continue
    bank.append({'acct': 'CZ_CS_CZK', 'entity': 'CZ', 'dt': datetime.strptime(r['date'], '%d.%m.%Y'), 'amount': r['amount'],
                 'currency': 'CZK', 'name': r['text'][:60].strip(' |'), 'vs': r['vs'], 'text': r['text'], 'ref': r['source_file']})
for r in load('cs_eur_2026.json'):   # ČS EUR 2211702263 (výpisy 01–10/2026, listopad chybí)
    if r['amount'] <= 0 or r['type'].startswith('Vratka platby kartou'): continue
    bank.append({'acct': 'CZ_CS_EUR', 'entity': 'CZ', 'dt': datetime.strptime(r['date'], '%d.%m.%Y'), 'amount': r['amount'],
                 'currency': 'EUR', 'name': r['name'], 'vs': None, 'text': (r['name'] + ' ' + r['detail'])[:200], 'ref': r['source_file']})
for i, b in enumerate(bank): b['bid'] = i

def bank_source(b):
    t = b['text'].lower()
    if 'global payments' in t or 'akceptace platebnich karet' in t or 'akceptacia platob' in t: return 'GP'
    if 'stripe' in t: return 'STRIPE'
    if 'comgate' in t: return 'COMGATE'
    if 'akcenta' in t: return 'SMĚNA (AKCENTA)'
    if re.search(r'rx auto,? s\.?\s?r\.?\s?o|rx auto sk', t): return 'VLASTNÍ ÚČET / INTERCOMPANY'
    return None
for b in bank: b['source'] = bank_source(b)

BROKERS = [  # (kanonické jméno, regex pro Renteon partner, regex pro text banky)
    ('Booking.com (Rentalcars)', r'booking\.com transport', r'booking\.com'),
    ('Discover Car Hire', r'discover car', r'discover car'),
    ('CarTrawler', r'cartrawler', r'etrawler|cartrawler'),
    ('Ofran', r'ofran', r'ofran'),
    ('AurumCars', r'aurumcars', r'aurumcars'),
    ('Auto Europe', r'auto europe', r'ae europe|auto europe'),
    ('Enjoy Travel', r'enjoy travel', r'enjoy travel'),
    ('Economy Car Rentals / Zest', r'economy car|zest', r'economy car|zest'),
    ('BSP Auto (Voyage Reduc)', r'bsp auto', r'voyage reduc|bsp auto'),
    ('Travel Drive', r'travel drive', r'travel drive'),
    ('DoYouSpain (Gesmarket)', r'gesmarket|doyouspain', r'gesmarket|doyouspain'),
    ('Expedia', r'expedia', r'expedia'),
    ('CarJet', r'carjet', r'carjet'),
    ('VIP Cars', r'vip cars', r'vip cars'),
    ('Booking Group', r'^booking group', r'booking group'),
    ('Rentcars', r'rentcars', r'rentcars'),
    ('MicronNexus', r'micronnexus', r'micronnexus'),
    ('Orbit Car Hire', r'orbit car', r'orbit car'),
    ('Wisecars', r'wisecars', r'wisecars'),
]
def broker_of_partner(p):
    p = (p or '').lower()
    for name, rp, _ in BROKERS:
        if re.search(rp, p): return name
    return None
def broker_of_bank(b):
    t = b['text'].lower()
    for name, _, rb in BROKERS:
        if re.search(rb, t): return name
    return None
for b in bank:
    if not b['source']:
        br = broker_of_bank(b)
        if br: b['source'] = 'BROKER'; b['broker'] = br

# ---------------- 2a) Brokeři – měsíční saldo
CWI_ZAPOCET = {}
_K = {'K04': 'kompenzace 04/2026 (e-mail Carwiz 17.–20.4.)', 'K05': 'kompenzace 05/2026 (e-mail 20.5., doplatek 25.5. 2 414,53)',
      'K08': 'kompenzace 08/2026 (e-mail 11.8., doplatek 19.8. 12 995,67)', 'K10': 'kompenzace 10/2026 (e-mail 9.10., doplatek 29.10. 10 408,74)',
      'K10S': 'kompenzace 10/2026 SK (e-mail 9.10., doplatek 29.10. 4 476,08)', 'K04S': 'kompenzace 04/2026 SK (doplatek 19.5. 3 743,95)'}
for _d, _k in {'PRG/26/153': 'K04', 'PRG/26/292': 'K04', 'PRG/26/293': 'K04', 'PRG/26/430': 'K05', 'PRG/26/431': 'K05', 'PRG/26/627': 'K05', 'PRG/26/628': 'K05',
               'PRG/26/885': 'K08', 'PRG/26/886': 'K08', 'PRG/26/887': 'K08', 'PRG/26/1446': 'K08', 'PRG/26/1447': 'K08', 'PRG/26/1448': 'K08', 'PRG/26/1919': 'K08',
               'PRG/26/1917': 'K10', 'PRG/26/1918': 'K10', 'PRG/26/2800': 'K10', 'PRG/26/295': 'K10',
               '001/26/29': 'K04S', '001/26/95': 'K04S', '001/26/170': 'K10S', '001/26/230': 'K10S', '001/26/502': 'K10S', '001/26/609': 'K10S', '001/26/961': 'K10S'}.items():
    CWI_ZAPOCET[_d] = 'Carwiz International – započteno: ' + _K[_k]
CWI_ZAPOCET['PRG/26/153'] += ' jako 2 202,76 (+ dobropis 11,16); srážku z platby 5.2. Carwiz neuznal'
CWI_ZAPOCET['PRG/26/2801'] = 'Carwiz International – ČÁSTEČNĚ: v kompenzaci 10/2026 jen Expedia červenec 2 654,02 z 4 013,24 → rozdíl 1 359,22 nezapočten'
CWI_ZAPOCET['PRG/26/296'] = 'Carwiz International – NEZAPOČTENO: Carwiz 20.4. psal, že fakturu PRG/26/296 nemá – poslat a započíst'
for _d in ('PRG/26/3465', 'PRG/26/3883', 'PRG/26/4353', '001/26/1077', '001/26/1243'):
    CWI_ZAPOCET[_d] = 'Carwiz International – OTEVŘENO: zatím v žádné kompenzaci (příští zápočet proti fakturám 998/1036/1142, SK 999/1053/1143)'
bt_like = [r for r in pay if r['PaymentTypeCode'] in ('BT', 'TA', 'PD')]
broker_pay = [r for r in bt_like if broker_of_partner(r['Partner'])]
direct_pay = [r for r in bt_like if not broker_of_partner(r['Partner'])]
months = [f'2026-{m:02d}' for m in range(1, 13)]
bk = defaultdict(lambda: {'ren': defaultdict(float), 'ren_n': defaultdict(int), 'bank': defaultdict(float), 'bank_n': defaultdict(int), 'cur': set()})
for r in broker_pay:
    k = (r['entity'], broker_of_partner(r['Partner']))
    m = r['dt'].strftime('%Y-%m'); bk[k]['ren'][m] += r['Amount']; bk[k]['ren_n'][m] += 1; bk[k]['cur'].add(r['CurrencyCode'])
for b in bank:
    if b['source'] == 'BROKER':
        k = (b['entity'], b['broker']); m = b['dt'].strftime('%Y-%m')
        amt = b['amount'] if b['currency'] == 'EUR' else b['amount'] / 24.3
        bk[k]['bank'][m] += amt; bk[k]['bank_n'][m] += 1; bk[k]['cur'].add(b['currency'])
broker_rows = []; broker_month = []
for (ent, name), v in sorted(bk.items(), key=lambda x: -sum(x[1]['ren'].values())):
    ren_tot = sum(v['ren'].values()); ren_to_nov = sum(a for m, a in v['ren'].items() if m <= '2026-11'); ren_dec = v['ren'].get('2026-12', 0)
    ren_to_oct = sum(a for m, a in v['ren'].items() if m <= '2026-10')
    bank_tot = sum(v['bank'].values()); bank_jan = v['bank'].get('2026-01', 0)
    diff = bank_tot - ren_to_oct
    broker_rows.append({'Entita': ent, 'Broker': name, 'Renteon plateb (ks)': sum(v['ren_n'].values()),
                        'Renteon 2026 celkem (EUR)': round(ren_tot, 2), 'z toho leden–říjen': round(ren_to_oct, 2),
                        'z toho listopad': round(v['ren'].get('2026-11', 0), 2), 'z toho prosinec': round(ren_dec, 2),
                        'Banka leden–listopad (EUR)': round(bank_tot, 2), 'z toho leden (může krýt 2025)': round(bank_jan, 2),
                        'Plateb v bance (ks)': sum(v['bank_n'].values()),
                        'Banka − Renteon (led–říj)': round(diff, 2), 'Pozn. měny': '/'.join(sorted(v['cur']))})
    cum = 0.0
    for m in months[:11] + ['2026-12']:
        r_ = v['ren'].get(m, 0); b_ = v['bank'].get(m, 0); cum += b_ - r_
        broker_month.append({'Entita': ent, 'Broker': name, 'Měsíc': m, 'Renteon (EUR)': round(r_, 2), 'Renteon ks': v['ren_n'].get(m, 0),
                             'Banka (EUR)': round(b_, 2), 'Banka ks': v['bank_n'].get(m, 0), 'Kumulativně banka − Renteon': round(cum, 2)})

# ---------------- 2b) Přímé převody (BT bez brokera) – párování 1:1
used_b = set(); direct_rows = []
free_bank = [b for b in bank if b['source'] is None]
bidx = defaultdict(list)
for b in free_bank: bidx[(b['entity'], b['currency'], cents(b['amount']))].append(b)
pairs = []
for r in direct_pay:
    if r['Amount'] <= 0: continue
    for b in bidx[(r['entity'], r['CurrencyCode'], cents(r['Amount']))]:
        dd = (b['dt'].date() - r['dt'].date()).days
        if -20 <= dd <= 60: pairs.append((abs(dd), r['rid'], b['bid']))
pairs.sort(); dmatch = {}
for _, rid, bid in pairs:
    if rid in dmatch or bid in used_b: continue
    dmatch[rid] = bid; used_b.add(bid)
for r in direct_pay:
    bid = dmatch.get(r['rid']); b = bank[bid] if bid is not None else None
    if b: status = 'SPÁROVÁNO'
    elif r['Amount'] < 0: status = 'Vratka/dobropis (neověřuje se proti příjmům)'
    elif r['dt'] > BANK_END: status = 'MIMO OBDOBÍ (prosinec – výpis banky ještě není)'
    elif (r.get('Client') or '').lower().startswith('carwiz international'):
        status = CWI_ZAPOCET.get(r['FinanceDocumentNumber'], 'Carwiz International – NEDOLOŽENO')
    else: status = 'NEDOHLEDÁNO V BANCE'
    direct_rows.append({'Entita': r['entity'], 'Pobočka': r['OfficeCode'], 'Datum platby': r['dt'], 'Typ platby': r['PaymentTypeCode'],
                        'Doklad': r['FinanceDocumentNumber'], 'Rezervace': r['BookingNumber'], 'Partner': r['Partner'], 'Klient': r.get('Client'), 'Zapsal': r.get('UserCharged'),
                        'Měna': r['CurrencyCode'], 'Částka': r['Amount'], 'Stav': status,
                        'Banka datum': b['dt'] if b else None, 'Banka účet': b['acct'] if b else None, 'Banka protistrana': b['name'] if b else None,
                        'Banka VS': b['vs'] if b else None})

# ---------------- 2c) GP výplaty -> banka
PAYOUT_ACCT = {('412230001', 'EUR'): 'CZ_RX_EUR', ('412230002', 'EUR'): 'CZ_RX_EUR', ('7311240834', 'EUR'): 'SK_RX_EUR',
               ('412230001', 'CZK'): 'CZ_CS_CZK', ('412230002', 'CZK'): 'CZ_CS_CZK',
               ('7700552605', 'CZK'): 'CZ_RX_CZK', ('7700486129', 'CZK'): 'CZ_RX_CZK'}
gp_pay = [g for g in gp if g['kind'] == 'PAYOUT' and cents(g['amount_net']) != 0 and PERIOD_START <= g['dt'] <= GP_END]
# deduplikace výplat (stejná výplata ve dvou výpisech)
sp = {}; gp_pay_u = []
for g in gp_pay:
    k = (g['merchant_id'], g['currency'], g['date'], cents(g['amount_net']))
    if k in sp: continue
    sp[k] = 1; gp_pay_u.append(g)
gp_bank = [b for b in bank if b['source'] == 'GP']
gbidx = defaultdict(list)
for b in gp_bank: gbidx[(b['acct'], cents(b['amount']))].append(b)
pairs = []
for g in gp_pay_u:
    acct = PAYOUT_ACCT.get((g['merchant_id'], g['currency']))
    for b in gbidx[(acct, cents(g['amount_net']))]:
        dd = (b['dt'].date() - g['dt'].date()).days
        if -1 <= dd <= 7: pairs.append((abs(dd), g['gid'], b['bid']))
pairs.sort(); pmatch = {}; used_gb = set()
for _, gid, bid in pairs:
    if gid in pmatch or bid in used_gb: continue
    pmatch[gid] = bid; used_gb.add(bid)
# výplata GP může přijít rozdělená na 2 převody (např. 'Global Payments s.r.' + 'Global Payments Euro')
gb_free = [b for b in gp_bank if b['bid'] not in used_gb]
split_payout = {}
for g in gp_pay_u:
    if g['gid'] in pmatch or g['amount_net'] <= 0: continue
    acct = PAYOUT_ACCT.get((g['merchant_id'], g['currency']))
    pool = [b for b in gb_free if b['acct'] == acct and b['bid'] not in used_gb and -1 <= (b['dt'].date() - g['dt'].date()).days <= 4]
    done = False
    for a in range(len(pool)):
        for c in range(a + 1, len(pool)):
            if cents(pool[a]['amount']) + cents(pool[c]['amount']) == cents(g['amount_net']):
                split_payout[g['gid']] = (pool[a], pool[c]); used_gb.update([pool[a]['bid'], pool[c]['bid']]); done = True; break
        if done: break
payout_rows = []
for g in gp_pay_u:
    bid = pmatch.get(g['gid']); b = bank[bid] if bid is not None else None
    sp2 = split_payout.get(g['gid'])
    if b: status = 'DORAZILO'
    elif sp2: status = 'DORAZILO (ve 2 převodech)'; b = {'dt': sp2[0]['dt'], 'amount': round(sp2[0]['amount'] + sp2[1]['amount'], 2)}
    elif g['amount_net'] < 0: status = 'Záporná výplata (GP strhává – dluh/poplatky)'
    elif g['dt'] >= datetime(2026, 11, 25): status = 'MIMO OBDOBÍ (výplata na konci listopadu, banka do 30.11.)'
    else: status = 'NEDOHLEDÁNO V BANCE'
    payout_rows.append({'Merchant': g['merchant_id'], 'Pobočka': g['office'], 'Měna': g['currency'], 'Datum výplaty GP': g['dt'],
                        'Popis': g.get('description'), 'Brutto': g['amount_gross'], 'Netto (má přijít)': g['amount_net'], 'Stav': status,
                        'Účet': PAYOUT_ACCT.get((g['merchant_id'], g['currency'])), 'Banka datum': b['dt'] if b else None,
                        'Banka částka': b['amount'] if b else None, 'Výpis GP': g['source_file']})
gp_bank_unmatched = [b for b in gp_bank if b['bid'] not in used_gb]

# ================================================================= 3) STRIPE
st = [s for s in load('stripe_cz_2026.json') if s.get('status') == 'succeeded']
for s in st: s['dt'] = datetime.utcfromtimestamp(s['created'])
st = [s for s in st if s['dt'] >= PERIOD_START]
ren_st = [r for r in pay if r['PaymentTypeCode'] == 'STRIPE']
ren_st_cz = [r for r in ren_st if r['entity'] == 'CZ']; ren_st_sk = [r for r in ren_st if r['entity'] == 'SK']
used_s = set(); smatch = {}
def s_amt(s): return s['amount'] / 100.0
pairs = []
for r in ren_st_cz:
    if r['Amount'] <= 0: continue
    for s in st:
        if s['currency'].upper() != r['CurrencyCode']: continue
        same_bk = (s.get('bookingNumber') == r['BookingNumber'])
        same_amt = cents(r['Amount']) == s['amount']
        dd = abs((s['dt'].date() - r['dt'].date()).days)
        if same_bk and same_amt: pairs.append((0, dd, r['rid'], s['id'], 'SPÁROVÁNO'))
        elif same_amt and dd <= 3: pairs.append((1, dd, r['rid'], s['id'], 'SPÁROVÁNO – podle částky a data'))
        elif same_bk and dd <= 30: pairs.append((2, dd, r['rid'], s['id'], 'SPÁROVÁNO – rezervace sedí, částka se liší'))
pairs.sort()
for pr, dd, rid, sid, status in pairs:
    if rid in smatch or sid in used_s: continue
    smatch[rid] = (sid, status); used_s.add(sid)
sbyid = {s['id']: s for s in st}
ren_bookings = defaultdict(list)
for r in pay: ren_bookings[r['BookingNumber']].append(r)
stripe_rows = []
for r in ren_st_cz:
    m = smatch.get(r['rid']); s = sbyid[m[0]] if m else None
    if m: status = m[1]
    elif r['Amount'] < 0: status = 'Vratka v Renteonu (kontrola vůči refundům níže)'
    else: status = 'CHYBÍ VE STRIPE'
    stripe_rows.append({'Datum platby': r['dt'], 'Doklad': r['FinanceDocumentNumber'], 'Rezervace': r['BookingNumber'], 'Partner': r['Partner'],
                        'Měna': r['CurrencyCode'], 'Částka Renteon': r['Amount'], 'Stav': status,
                        'Stripe ID': s['id'] if s else None, 'Stripe datum': s['dt'] if s else None, 'Stripe částka': s_amt(s) if s else None,
                        'Stripe rezervace': s.get('bookingNumber') if s else None, 'Rozdíl': round(s_amt(s) - r['Amount'], 2) if s else None})
# Renteon STRIPE bez páru ve Stripe (CZ) a všechny SK -> zkus GP terminál (špatně zvolený typ platby)
gp_free = [g for g in gp_card_in if g['gid'] not in used_g]
st_vs_gp = []
for r in ren_st_cz + ren_st_sk:
    if r['entity'] == 'CZ' and r['rid'] in smatch: continue
    if r['Amount'] <= 0: continue
    hit = None
    for g in gp_free:
        if g['currency'] == r['CurrencyCode'] and cents(g['amount_gross']) == cents(r['Amount']) and abs((g['dt'].date() - r['dt'].date()).days) <= 3 \
           and (not r.get('CardLast4') or g['card_last4'] == r.get('CardLast4')):
            hit = g; break
    if hit: used_g.add(hit['gid']); gp_free.remove(hit)
    st_vs_gp.append({'Entita': r['entity'], 'Datum platby': r['dt'], 'Doklad': r['FinanceDocumentNumber'], 'Rezervace': r['BookingNumber'],
                     'Měna': r['CurrencyCode'], 'Částka': r['Amount'], 'POS Renteon': r.get('Pos'), 'Zapsal': r.get('UserCharged'),
                     'Stav': 'Nalezeno na terminálu GP – v Renteonu špatně zvolen typ STRIPE' if hit else ('SK Stripe – nelze ověřit (chybí přístup k SK Stripe účtu)' if r['entity'] == 'SK' else 'CHYBÍ VE STRIPE i v GP'),
                     'GP datum': hit['date'] if hit else None, 'GP karta': hit['card_last4'] if hit else None, 'GP výpis': hit['source_file'] if hit else None})
stripe_unmatched = []
for s in st:
    if s['id'] in used_s: continue
    bn = s.get('bookingNumber')
    other = [x for x in ren_bookings.get(bn, []) if x['PaymentTypeCode'] != 'STRIPE'] if bn else []
    same_amt_other = [x for x in other if cents(x['Amount']) == s['amount']]
    if not bn: status = 'STRIPE PLATBA BEZ REZERVACE (ručně vytvořená)'
    elif same_amt_other: status = f'V Renteonu evidováno jako {same_amt_other[0]["PaymentTypeCode"]} (špatný typ platby)'
    elif bn in ren_bookings: status = 'Rezervace v Renteonu je, ale tato platba tam chybí'
    elif bn[:2] in ('24', '25'): status = 'Starší rezervace (24/25) – doklad mimo report 2026'
    else: status = 'STRIPE PLATBA BEZ ZÁZNAMU V RENTEONU'
    stripe_unmatched.append({'Stripe ID': s['id'], 'Datum': s['dt'], 'Rezervace (metadata)': bn, 'Měna': s['currency'].upper(),
                             'Částka': s_amt(s), 'Refundováno': s.get('amount_refunded', 0) / 100.0, 'Zákazník': s.get('name'),
                             'E-mail': s.get('email'), 'Stav': status})
stripe_refunds = [{'Stripe ID': s['id'], 'Datum': s['dt'], 'Rezervace': s.get('bookingNumber'), 'Měna': s['currency'].upper(),
                   'Částka platby': s_amt(s), 'Refundováno': s['amount_refunded'] / 100.0} for s in st if s.get('amount_refunded')]
# Stripe výplaty -> banka (CZK, Fio CZ CZK)
spo = load('stripe_payouts_cz.json'); st_bank = [b for b in bank if b['source'] == 'STRIPE']
stripe_payout_rows = []; used_sb = set()
for p in sorted(spo, key=lambda x: x['arrival_date']):
    arr = datetime.utcfromtimestamp(p['arrival_date']); amt = p['amount'] / 100.0
    b = next((b for b in st_bank if b['bid'] not in used_sb and b['currency'] == 'CZK' and cents(b['amount']) == p['amount'] and abs((b['dt'] - arr).days) <= 4), None)
    if b: used_sb.add(b['bid'])
    status = 'DORAZILO' if b else ('MIMO OBDOBÍ (po 30.11.)' if arr > BANK_END else ('Před obdobím (2025)' if arr < PERIOD_START else 'NEDOHLEDÁNO V BANCE'))
    stripe_payout_rows.append({'Stripe výplata': p['id'], 'Vytvořeno': datetime.utcfromtimestamp(p['created']), 'Připsání (Stripe)': arr,
                               'Částka CZK': amt, 'Stav': status, 'Banka datum': b['dt'] if b else None, 'Banka účet': b['acct'] if b else None})
stripe_bank_other = [b for b in st_bank if b['bid'] not in used_sb]

# ================================================================= GP bez páru (po všech krocích párování)
# informativně: možný protějšek s větším časovým odstupem
_free_all = [g for g in gp_card_in if g['gid'] not in used_g]
for row in cc_rows:
    if row['Stav'] not in ('CHYBÍ V GP',): continue
    best = None
    for g in _free_all:
        if g['currency'] == row['Měna'] and cents(g['amount_gross']) == cents(row['Částka']):
            dd = (g['dt'].date() - row['Datum platby'].date()).days
            if abs(dd) <= 60 and (best is None or abs(dd) < abs(best[0])): best = (dd, g)
    if best:
        row['Poznámka'] = '; '.join(x for x in [row['Poznámka'], f"možný protějšek v GP: {best[1]['date']} {best[1]['office']} karta {best[1]['card_last4']} ({best[0]:+d} dní)"] if x)
gp_unmatched = []
# Přehled vratek a chargebacků v GP: částka × zápočty D (o kolik GP snížil další výplaty) × doklad v Renteonu
_rid_by_gid = {gg: rid for rid, (stt, gids, _n) in match_cc.items() for gg in gids}
gp_refunds = []
for g in sorted([g for g in gp_card_in if g.get('tx_type') in ('R', 'C') and g['amount_gross'] < 0], key=lambda g: (g['merchant_id'], g['eff'])):
    ds = [gp[x] for x in g.get('d_rows', [])]
    dsum = round(sum(d['amount_gross'] for d in ds), 2)
    rid = _rid_by_gid.get(g['gid']); rr = pay[rid] if rid is not None else None
    if not ds: how = 'Započteno hned v dávce (výplata téhož dne nižší)'
    elif cents(dsum) == cents(g['amount_gross']): how = f'Započteno v {len(ds)} částech proti dalším příjmům'
    else: how = f'ZAPOČTENO JEN ČÁSTEČNĚ: {dsum:.2f} z {g["amount_gross"]:.2f} (zbytek v dalším výpisu?)'
    gp_refunds.append({'Merchant': g['merchant_id'], 'Pobočka': g['office'], 'Typ': {'R': 'vratka', 'C': 'chargeback'}[g['tx_type']],
                       'Datum v GP': g['dt'], 'Výpis': g['source_file'], 'Karta': g['card_last4'], 'Měna': g['currency'],
                       'Částka': g['amount_gross'], 'Zápočty D (součet)': dsum if ds else None, 'Počet D': len(ds),
                       'Zápočet': how, 'Doklad Renteon': rr['FinanceDocumentNumber'] if rr else None,
                       'Datum Renteon': rr['dt'] if rr else None, 'Rezervace': rr['BookingNumber'] if rr else None,
                       'Stav': 'SPÁROVÁNO s Renteonem' if rr else ('BEZ DOKLADU V RENTEONU' + (' (chargeback – viz GP poplatky a chargebacky)' if g['tx_type'] == 'C' else ''))})
_free = [g for g in gp_card_in if g['gid'] not in used_g]
_pos = [g for g in _free if g['amount_gross'] > 0]; _neg = [g for g in _free if g['amount_gross'] < 0 and g.get('tx_type') != 'D']
storno = {}
for n in sorted(_neg, key=lambda x: x['dt']):
    for p_ in sorted(_pos, key=lambda x: abs((x['dt'] - n['dt']).total_seconds())):
        if p_['gid'] in storno or p_['card_last4'] != n['card_last4'] or p_['currency'] != n['currency']: continue
        if cents(p_['amount_gross']) != -cents(n['amount_gross']): continue
        if 0 <= (n['dt'] - p_['dt']).days <= 45:
            storno[p_['gid']] = n['gid']; storno[n['gid']] = p_['gid']; break
for g in gp_card_in:
    if g['gid'] in used_g: continue
    neg = g['amount_gross'] < 0
    if g['gid'] in storno:
        other = gp[storno[g['gid']]]
        status = 'Stržení a vrácení na stejnou kartu (kauce/storno) – bez dopadu'
        gp_unmatched.append({'Merchant': g['merchant_id'], 'Pobočka': g['office'], 'Datum': g['dt'], 'Čas': g.get('time'),
                             'Karta': g['card_last4'], 'Značka': g.get('brand'), 'Terminál': g.get('terminal_id'), 'Typ': g.get('tx_type'),
                             'Měna': g['currency'], 'Částka': g['amount_gross'], 'Netto': g['amount_net'], 'Stav': status,
                             'Výpis': g['source_file'], 'Pozn.': f"protipoložka {other['date']} {other['amount_gross']}"})
        continue
    if g.get('tx_type') == 'D':
        p_ = gp[g['parent']] if g.get('parent') is not None else None
        if p_:
            status = 'Zápočet vratky/chargebacku proti dalším příjmům (D) – bez dopadu'
            gp_unmatched.append({'Merchant': g['merchant_id'], 'Pobočka': g['office'], 'Datum': g['dt'], 'Čas': g.get('time'),
                                 'Karta': g['card_last4'], 'Značka': g.get('brand'), 'Terminál': g.get('terminal_id'), 'Typ': 'D',
                                 'Měna': g['currency'], 'Částka': g['amount_gross'], 'Netto': g['amount_net'], 'Stav': status, 'Výpis': g['source_file'],
                                 'Pozn.': f"část {p_.get('tx_type')} {p_['amount_gross']} ({p_['source_file']})"})
            continue
        status = 'GP – zápočet (D), původní vratka mimo dodané výpisy'
    elif neg and g.get('tx_type') == 'C':
        status = 'CHARGEBACK NA KARTU BEZ ZÁZNAMU V RENTEONU'
    elif neg:
        status = 'VRATKA NA KARTU BEZ ZÁZNAMU V RENTEONU'
    elif abs(g['amount_gross']) <= 1.0:
        status = 'Testovací/ověřovací transakce (≤ 1)'
    else:
        status = 'PLATBA KARTOU BEZ ZÁZNAMU V RENTEONU'
    gp_unmatched.append({'Merchant': g['merchant_id'], 'Pobočka': g['office'], 'Datum': g['dt'], 'Čas': g.get('time'),
                         'Karta': g['card_last4'], 'Značka': g.get('brand'), 'Terminál': g.get('terminal_id'), 'Typ': g.get('tx_type'),
                         'Měna': g['currency'], 'Částka': g['amount_gross'], 'Netto': g['amount_net'], 'Stav': status, 'Výpis': g['source_file'], 'Pozn.': None})


# ================================================================= 4) Ostatní příjmy bez párování (informativně)
comgate = [b for b in bank if b['source'] == 'COMGATE']
unknown_bank = [b for b in bank if b['source'] is None and b['bid'] not in used_b and b['currency'] == 'EUR']

def brow(b, extra=None):
    d = {'Účet': b['acct'], 'Datum': b['dt'], 'Částka': b['amount'], 'Měna': b['currency'], 'Protistrana': b['name'], 'VS': b['vs'], 'Text': b['text'][:160]}
    if extra: d.update(extra)
    return d

gid_office = {}
for rid, (stt, gids, _n) in match_cc.items():
    for gg in gids: gid_office[gg] = pay[rid]['OfficeCode']
gp_all_rows = [{'Entita': ent_g(g), 'Merchant': g['merchant_id'], 'Merchant pobočka (GP)': g['merchant_office'], 'Pobočka (terminál)': gid_office.get(g['gid'], g['office']), 'Terminál': g.get('terminal_id'),
                'Datum': g['dt'], 'Měsíc': g['dt'].strftime('%Y-%m'), 'Karta': g['card_last4'], 'Značka': g.get('brand'), 'Typ': g.get('tx_type'),
                'Měna': g['currency'], 'Částka': g['amount_gross'], 'Netto': g['amount_net'], 'Spárováno s Renteonem': 'ano' if g['gid'] in used_g else 'ne',
                'Výpis': g['source_file']} for g in gp_card_in]
results = {
    'cc_rows': cc_rows, 'gp_all_rows': gp_all_rows, 'gp_unmatched': gp_unmatched, 'adm_rows': adm_rows,
    'broker_rows': broker_rows, 'broker_month': broker_month, 'direct_rows': direct_rows,
    'payout_rows': payout_rows, 'gp_bank_unmatched': [brow(b) for b in gp_bank_unmatched],
    'stripe_rows': stripe_rows, 'stripe_unmatched': stripe_unmatched, 'stripe_refunds': stripe_refunds,
    'stripe_payout_rows': stripe_payout_rows, 'st_vs_gp': st_vs_gp, 'stripe_bank_other': [brow(b) for b in stripe_bank_other],
    'stripe_sk': {'renteon_n': len(ren_st_sk), 'renteon_sum': round(sum(r['Amount'] for r in ren_st_sk), 2),
                  'bank_payouts': [brow(b) for b in bank if b['source'] == 'STRIPE' and b['entity'] == 'SK'],
                  'renteon_rows': [{'Datum platby': r['dt'], 'Doklad': r['FinanceDocumentNumber'], 'Rezervace': r['BookingNumber'],
                                    'Partner': r['Partner'], 'Měna': r['CurrencyCode'], 'Částka': r['Amount']} for r in ren_st_sk]},
    'comgate': [brow(b) for b in comgate], 'cg_rows': cg_rows, 'gp_refunds': gp_refunds,
    'unknown_bank_eur': [brow(b) for b in unknown_bank],
    'gp_dups_removed': len(gp_dups), 'gp_card_before_2026': len(gp_card_before),
    'stats_cc': dict(stats_cc),
    'gp_checks': load('gp_checks.json'),
    'counts': {'renteon_cz': sum(1 for r in pay if r['entity'] == 'CZ'), 'renteon_sk': sum(1 for r in pay if r['entity'] == 'SK'),
               'gp_card_in': len(gp_card_in), 'bank_incoming': len(bank), 'stripe_succeeded_2026': len(st)},
}
json.dump(results, open('/home/claude/recon/results.json', 'w'), ensure_ascii=False, default=str)

# --------- konzolový souhrn
def cnt(rows, key='Stav'): return Counter(r[key] for r in rows).most_common()
print('CC passes:', dict(stats_cc))
print('\nKARTY Renteon CC stav:'); [print(f'  {v:5d}  {k}') for k, v in cnt(cc_rows)]
print('\nGP bez páru:'); [print(f'  {v:5d}  {k}') for k, v in cnt(gp_unmatched)]
print('\nPřímé převody:'); [print(f'  {v:5d}  {k}') for k, v in cnt(direct_rows)]
print('\nGP výplaty:'); [print(f'  {v:5d}  {k}') for k, v in cnt(payout_rows)]
print('GP příjmy v bance bez výplaty v GP:', len(gp_bank_unmatched))
print('\nStripe Renteon CZ:'); [print(f'  {v:5d}  {k}') for k, v in cnt(stripe_rows)]
print('Stripe bez páru:'); [print(f'  {v:5d}  {k}') for k, v in cnt(stripe_unmatched)]
print('Stripe výplaty:'); [print(f'  {v:5d}  {k}') for k, v in cnt(stripe_payout_rows)]
print('\nBrokeři:')
for b in broker_rows: print(f"  {b['Entita']} {b['Broker']:30s} Ren {b['Renteon 2026 celkem (EUR)']:>11,.2f} (led-říj {b['z toho leden–říjen']:>11,.2f}) | Banka {b['Banka leden–listopad (EUR)']:>11,.2f} | diff {b['Banka − Renteon (led–říj)']:>10,.2f}")
print('\nComgate výplaty v bance:', len(comgate), round(sum(b['amount'] for b in comgate), 2))
print('Comgate tx:'); [print(f'  {v:5d}  {k}') for k, v in cnt(cg_rows)]
print('GP dups removed:', len(gp_dups))

# dump bank broker receipts for analysis
json.dump([{'entity': b['entity'], 'broker': b['broker'], 'date': b['dt'].strftime('%Y-%m-%d'), 'amount': b['amount'], 'currency': b['currency'], 'text': b['text'][:120]}
           for b in bank if b['source'] == 'BROKER'], open('/home/claude/recon/brokers/bank_broker.json', 'w'), ensure_ascii=False)
