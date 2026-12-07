"""Druhé kolo párování „chybějících" plateb kartou: karta + částka s tolerancí překlepů, jiné datum, rozdělené platby,
platby po uzávěrce GP/Comgate dat. Výstup: slips/rematch.json"""
import json, datetime as dt, itertools

R = json.load(open('results.json'))
M = json.load(open('brokers/missing_by_contract.json'))
GP_END = {'CZ': dt.datetime(2026, 11, 29, 23, 59), 'SK': dt.datetime(2026, 11, 29, 23, 59)}
CG_END = dt.datetime(2026, 11, 27, 23, 59)


def D(s):
    return dt.datetime.fromisoformat(str(s)[:19])


gu = []
for i, g in enumerate(R['gp_unmatched']):
    if g['Stav'].startswith('Zápočet') or g['Stav'].startswith('Testovací') or g['Stav'].startswith('Stržení a vrácení'):
        continue
    gu.append({'src': 'GP', 'id': f'GP{i}', 'ent': 'SK' if g['Merchant'] == '7311240834' else 'CZ', 'dt': D(g['Datum']),
               'card': g['Karta'], 'amt': g['Částka'], 'cur': g['Měna'], 'term': g['Terminál'] or g['Merchant'],
               'stav': g['Stav']})
for i, c in enumerate(R['cg_rows']):
    if c.get('Doklad Renteon') or c['Stav'].startswith('Stržení a vrácení'):
        continue
    amt = c['Částka']
    gu.append({'src': 'CG', 'id': f'CG{i}', 'ent': 'CZ', 'dt': D(c['Datum Comgate']), 'card': None, 'amt': amt,
               'cur': c['Měna'], 'term': c['Terminál'], 'stav': c['Stav']})


def digits_close(a, b):
    sa, sb = f'{abs(a):.2f}', f'{abs(b):.2f}'
    if len(sa) != len(sb):
        return False
    diff = [i for i in range(len(sa)) if sa[i] != sb[i]]
    if len(diff) == 1:
        return True
    if len(diff) == 2 and diff[1] == diff[0] + 1 and sa[diff[0]] == sb[diff[1]] and sa[diff[1]] == sb[diff[0]]:
        return True
    if len(diff) == 2 and sa.replace('.', '')[1:] == sb.replace('.', '')[1:]:
        return True
    return False


used = set()
res = {}
rows = sorted(M, key=lambda r: r['Datum platby'])


def pick(r, cond, label):
    best = None
    for g in gu:
        if g['id'] in used or g['ent'] != r['Entita'] or g['cur'] != r['Měna']:
            continue
        if (g['amt'] < 0) != (r['Částka'] < 0):
            continue
        dd = (g['dt'] - D(r['Datum platby'])).total_seconds() / 86400
        if cond(g, dd):
            if best is None or abs(dd) < abs(best[1]):
                best = (g, dd)
    if best:
        used.add(best[0]['id'])
        g = best[0]
        return {'how': label, 'gp': [g], 'diff': round(g['amt'] - r['Částka'], 2)}


def card(r):
    return r['Karta (posl. 4)']


passes = [
    ('Karta i částka sedí, posun času', lambda r, g, dd: g['card'] == card(r) and abs(g['amt'] - r['Částka']) < 0.005 and abs(dd) <= 3),
    ('Karta sedí, částka ±0,10 (zaokrouhlení/překlep)', lambda r, g, dd: g['card'] == card(r) and abs(g['amt'] - r['Částka']) <= 0.10 and abs(dd) <= 3),
    ('Karta sedí, překlep v číslicích částky', lambda r, g, dd: g['card'] == card(r) and digits_close(g['amt'], r['Částka']) and abs(dd) <= 3),
    ('Karta i částka sedí, jiné datum (do Renteonu zapsáno jindy)', lambda r, g, dd: g['card'] == card(r) and abs(g['amt'] - r['Částka']) < 0.005 and abs(dd) <= 150),
    ('Bez karty v Renteonu – částka sedí, ±3 dny', lambda r, g, dd: not card(r) and abs(g['amt'] - r['Částka']) < 0.005 and abs(dd) <= 3 and g['src'] == 'GP'),
    ('Comgate – částka sedí, ±3 dny', lambda r, g, dd: g['src'] == 'CG' and abs(g['amt'] - r['Částka']) < 0.005 and abs(dd) <= 3),
]
for label, cond in passes:
    for r in rows:
        if r['Doklad'] in res:
            continue
        x = pick(r, lambda g, dd, r=r, cond=cond: cond(r, g, dd), label)
        if x:
            res[r['Doklad']] = x

# rozdělené platby: 2 transakce se stejnou kartou týž den, součet ±0,10
for r in rows:
    if r['Doklad'] in res or not card(r):
        continue
    c = [g for g in gu if g['id'] not in used and g['ent'] == r['Entita'] and g['card'] == card(r) and g['cur'] == r['Měna']
         and abs((g['dt'] - D(r['Datum platby'])).days) <= 3]
    for a, b in itertools.combinations(c, 2):
        if abs(a['amt'] + b['amt'] - r['Částka']) <= 0.10:
            used |= {a['id'], b['id']}
            res[r['Doklad']] = {'how': 'Rozděleno na 2 transakce (stejná karta)', 'gp': [a, b], 'diff': round(a['amt'] + b['amt'] - r['Částka'], 2)}
            break

# stejná karta, jiná částka, ±3 dny → nalezeno, ale rozdíl
for r in rows:
    if r['Doklad'] in res or not card(r):
        continue
    x = pick(r, lambda g, dd, r=r: g['card'] == card(r) and abs(dd) <= 3, 'Karta sedí, jiná částka')
    if x:
        res[r['Doklad']] = x

# dokončení předautorizace jiný den: předautorizace při převzetí, completion (škoda/doúčtování) až při vrácení,
# v Renteonu zapsáno ještě později → stejná karta, completion až 60 dní před zápisem v Renteonu
for r in rows:
    if r['Doklad'] in res or not card(r) or r['Částka'] < 0:
        continue
    x = pick(r, lambda g, dd, r=r: g['card'] == card(r) and -60 <= dd <= 3 and g['src'] == 'GP',
             'Dokončení předautorizace v jiný den (karta sedí)')
    if x:
        res[r['Doklad']] = x

for r in rows:
    if r['Doklad'] in res:
        continue
    d = D(r['Datum platby'])
    if d > GP_END[r['Entita']]:
        res[r['Doklad']] = {'how': 'Po uzávěrce dat GP (30.11.) – čeká na prosincový výpis', 'gp': [], 'diff': None}

out = {}
for r in M:
    x = res.get(r['Doklad'])
    if x:
        x = dict(x)
        x['gp'] = [{k: (v.strftime('%Y-%m-%d %H:%M') if k == 'dt' else v) for k, v in g.items()} for g in x['gp']]
    out[r['Doklad']] = x
json.dump(out, open('slips/rematch.json', 'w'), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter((v or {}).get('how', 'NENALEZENO') for v in out.values()))
for r in M:
    x = out[r['Doklad']]
    if x and x['gp']:
        print(r['Doklad'], r['Částka'], r['Měna'], '|', x['how'], '|', [(g['dt'], g['term'], g['card'], g['amt']) for g in x['gp']], 'diff', x['diff'])
print('--- nenalezeno')
for r in M:
    if not out[r['Doklad']]:
        print(r['Doklad'], r['Datum platby'][:16], r['Částka'], r['Měna'], card(r), r['Zapsal (Renteon)'])
