"""Finální stav „chybějících" plateb kartou po kontrole ústřižků z terminálů (přílohy rezervací v Renteonu).
Vstup: brokers/missing_by_contract.json, slips/rematch.json, slips/slipconfirm.json, results.json
Výstup: brokers/missing_verified.json"""
import json, os

R = json.load(open('results.json'))
M = json.load(open('brokers/missing_by_contract.json'))
RM = json.load(open('slips/rematch.json'))
SC = json.load(open('slips/slipconfirm.json'))
IMG = {}
for ent, f in (('CZ', 'slips/cz_index.json'), ('SK', 'slips/sk_index.json')):
    for k, v in json.load(open(f)).items():
        for d in v['docs']:
            IMG[(ent, d)] = IMG.get((ent, d), 0) + 1


IMGB = {}
for ent, f in (('CZ', 'slips/cz_index.json'), ('SK', 'slips/sk_index.json')):
    for k, v in json.load(open(f)).items():
        IMGB[(ent, v['bnum'])] = IMGB.get((ent, v['bnum']), 0) + 1


def gp(prefix, card, amt):
    for g in R['gp_all_rows']:
        if g['Datum'].startswith(prefix) and (card is None or g['Karta'] == card) and abs(g['Částka'] - amt) < 0.005:
            return {'src': 'GP', 'dt': g['Datum'][:16], 'term': g['Terminál'] or g['Merchant'], 'card': g['Karta'], 'amt': g['Částka']}
    raise SystemExit(f'GP nenalezeno {prefix} {card} {amt}')


def cg(prefix, amt):
    for c in R['cg_rows']:
        if c['Datum Comgate'].startswith(prefix) and abs(c['Částka'] - amt) < 0.005:
            return {'src': 'CG', 'dt': c['Datum Comgate'][:16], 'term': c['Terminál'], 'card': None, 'amt': c['Částka']}
    raise SystemExit(f'CG nenalezeno {prefix} {amt}')


F, D, P, C, X = 'NALEZENO', 'NALEZENO – JINÁ ČÁSTKA', 'PŘEDAUTORIZACE NEDOKONČENA', 'ČEKÁ – prosincový výpis', 'CHYBÍ'
# ruční závěry z prohlídky ústřižků (doklad → (kategorie, transakce, poznámka, dopad))
MAN = {
    'PRG/26/1654': ([gp('2026-05-23 15:15', '3843', 1000.0)], 'Ústřižky rez. 26-OSR-120 (foto DNG): předaut. 1 000 € 3.5. 14:32 + PREAUTH COMPLETION 1 000,00 € 23.5. 15:15 T428239 karta 3843. V Renteonu zapsáno až 22.6. a na 1 100 € – víc, než byla předautorizace (dokončit šlo max. 1 000 €).'),
    'PRG/26/1275': ([gp('2026-05-31 10:11', '6084', 763.63)], 'Ústřižek PREAUTH COMPLETION 763,63 € 31.5. 10:11 T617587 karta 6084 (předaut. 1 500 € 18.5.). V Renteonu překlep 736,63.'),
    'OSR/26/118': ([gp('2026-05-06 08:32', '2968', 63.98)], 'Ústřižky (jiná verze rezervace 26-OSR-136): předaut. 1 100 € kartou 5241 (zrušena 13.5.) + PRODEJ 63,98 € 6.5. 08:32 T428239 karta 2968. V Renteonu 15,97 € a karta z předautorizace.'),
    'OSR/26/527': ([gp('2026-09-10 16:10', '4288', 105.31)], 'Pravděpodobně: v GP nespárovaná platba 105,31 € 10.9. 16:10 T428239 kartou 4288 (o 7 dní později, jiná karta). Ústřižek u rezervace není.'),
    'OSR/26/357': ([gp('2026-07-29 10:06', '6862', 663.09)], 'Ústřižek: PRODEJ 663,09 € 29.7. 10:06 T428239 karta 6862. V Renteonu karta z předautorizace (9161) a překlep 663,90.'),
    'PRG/26/1525': ([gp('2026-05-27 14:36', '8967', 37.99)], 'Ústřižek (zrušení předaut. 750 € karta 8967) → platba 37,99 € 27.5. T428239 karta 8967; v Renteonu jiná karta a datum.'),
    'PRG/26/3575': ([gp('2026-09-17 23:12', '1764', 1162.05)], 'Ústřižek: PRODEJ 1 162,05 € 17.9. 23:12 T476426 karta 1764 (předaut. kartou 6463). Překlep 1162,50.'),
    'PRG/26/522': ([gp('2026-03-28 12:59', '2810', 344.17)], 'Ústřižek: PRODEJ 344,17 € 28.3. 12:59 T476426 karta 2810. V Renteonu 334,17 a karta z předautorizace.'),
    'PRG/26/2165': ([gp('2026-07-16 10:37', '6259', 211.95)], 'Ústřižek: PRODEJ 211,95 € 16.7. 10:37 T476426 karta 6259. V Renteonu 221,95 a karta z předautorizace (0580).'),
    'PRG/26/3336': ([cg('2026-08-28 12:23', 199.77)], 'Ústřižek: Comgate NEXG0434 PRODEJ 199,77 € 28.8. 12:23 karta 0946. V Renteonu 338,78.'),
    '001/26/551': ([gp('2026-06-12 20:43', '7327', 779.0)], 'Ústřižky jen předaut. 800 € + platba 14,76 (2.6.); v GP dokončení 779,00 € 12.6. kartou 7327. V Renteonu 738,00.'),
    '001/26/783': ([gp('2026-08-06 17:43', '6012', 1200.0)], 'Ústřižek předaut. 1 200 € (DCC ILS) 3.8.; v GP dokončení 1 200,00 € 6.8. kartou 6012. V Renteonu 1 189,00.'),
    '001/26/1071': ([gp('2026-09-10 15:46', '1051', 46.0), gp('2026-10-03 19:07', '1051', 0.12)], 'Amex 1051: 46,00 € (10.9.) + 0,12 € (3.10., ústřižek PLATBA 0,12) = 46,12.'),
    '001/26/1082': ([gp('2026-08-03 21:06', '0322', 200.0)], 'Ústřižky 24.7.: předaut. 1 200 € + platba 101,88 (spárováno jinde); nespárováno jen 200,00 € 3.8. kartou 0322. 307,50 nedoloženo celé.'),
    '001/26/1015': ([gp('2026-09-18 09:58', '5301', 164.69), gp('2026-09-23 20:38', '9892', 400.0)], 'Ústřižky: PLATBA 164,69 € 18.9. karta 5301 + předaut. 400 € karta 9892 dokončená 23.9. = 564,69.'),
    '001/26/1313': ([gp('2026-11-20 10:59', '3753', 278.05), gp('2026-11-20 11:01', '3753', 46.76)], 'Rozděleno na 2 transakce kartou 3753: 278,05 + 46,76 = 324,81 (Renteon 324,17).'),
}
SPECIAL = {
    'OSR/26/174': (X, 'Ústřižky jen předautorizace 1 200 € (8.6.) a její zrušení (17.6.); platba 15,97 € na terminálu neproběhla.'),
    'PRG/26/2357': (X, 'Na ústřižku jen NÁVRAT (vratka) 217,80 € 24.7. 12:41 T476426 karta 3539 – platba 94,98 € neproběhla; vratka 217,80 € naopak v Renteonu chybí.'),
    'PRG/26/2406': (X, 'Ústřižky patří k jiné platbě (předaut. 900 € + prodej 1 049,49 € 19.6.); k 91,43 € ústřižek není.'),
    'PRG/26/251': (X, 'Přiložené ústřižky jen ze září 2025 (předaut. 800 € a zrušení); vratka 1 702,03 Kč na terminálu doložena není.'),
    'PRG/26/904': (X, 'Ústřižek: PRODEJ 30,00 € 8.5. 12:33 T617587 karta 4849 – v GP je, ale párování ji přiřadilo k PRG/26/957 (rez. 26-PRG-817, 13.5.). Jedna z dvou plateb po 30 € chybí – ověřit PRG/26/957.'),
    'OSR/26/459': ('VRATKA NEPROBĚHLA', 'Ústřižky jen zrušení předautorizace 1 200 € (18.8.); vratka 60 € na kartu neproběhla – peníze zůstaly RX Auto (klient je nedostal).'),
    'OSR/26/518': (X, 'Ústřižek patří k platbě 73,98 € Comgate 26.8. (doklad OSR/26/483); k 71,04 € ústřižek není.'),
    'OSR/26/524': (X, 'Ústřižky jen Comgate předaut. 700 € + prodej 250 € 24.8. (spárováno s OSR/26/478); k 140 € ústřižek není.'),
    'OSR/26/652': (X, 'Ústřižky jen Comgate prodej 99,82 € 22.9. (OSR/26/598), předaut. 900 € a její zrušení 5.10.; k 19,95 € ústřižek není.'),
    'OSR/26/693': (X, 'Ústřižek jen zrušení předautorizace 200 € kartou 8774 (26.10.); k 59,29 € ústřižek není, karta 8774 v GP není.'),
    'OSR/26/659': (X, 'Ústřižky jen předaut. 200 € / prodej 282 € 25.8. (spárováno jinde) a zrušení; k 1 736,17 Kč ústřižek není.'),
    'PRG/26/2627': (P, 'Ústřižek (jiná verze rezervace 26-PRG-2117) je PŘEDAUTORIZACE 206,77 € 5.8. 08:18 T476426 karta 3698 (+ předaut. 200 €); dokončení v GP není. Klient pak zaplatil 1 721,15 Kč (OSR/26/417).'),
    'PRG/26/4259': (P, 'Ústřižek je PŘEDAUTORIZACE 60 € (27.10. 17:57 T617587 karta 2941), dokončení (completion) chybí – peníze nestrženy.'),
    'PRG/26/1110': (P, 'Ústřižek je PŘEDAUTORIZACE 60 € (21.5. 12:39 T617587 karta 8579), nedokončena – peníze nestrženy.'),
    'PRG/26/1307': (P, 'Ústřižek je PŘEDAUTORIZACE 60,02 € (2.6. 10:16 T476426 karta 7108), nedokončena – peníze nestrženy.'),
    'PRG/26/3887': (P, 'Ústřižek je PŘEDAUTORIZACE 77,34 € (6.10. 08:55 T476426 karta 6613), nedokončena – peníze nestrženy.'),
    '001/26/222': ('BEZ DOPADU', 'Ústřižek jen předaut. 100 € kartou 4004 (3.4.); platba 88,56 i vratka 88,56 (001/26/227) jsou jen v Renteonu a vzájemně se ruší.'),
    '001/26/227': ('BEZ DOPADU', 'Protipoložka k 001/26/222 – bez peněžního pohybu.'),
    '001/26/1275': (X, 'Vratka 1 € na terminálu doložena není (ústřižky: storno předaut. 450 €, platby 241,99 a 195,65).'),
}

CAND = {}
cj = json.load(open('slips/cands.json'))
for k, v in cj.items():
    CAND[k] = [x.split('[')[0].strip() for x in v['c'] if 'karta' in x]
out = []
for r in M:
    d = r['Doklad']; a = r['Částka']; n = max(IMG.get((r['Entita'], d), 0), IMGB.get((r['Entita'], r['Smlouva / rezervace']), 0))
    tx, note, cat = [], '', None
    if d in MAN:
        tx, note = MAN[d]
    elif SPECIAL.get(d):
        cat, note = SPECIAL[d]
    elif d in SC:
        tx = SC[d]['gp']; note = 'Dle ústřižku (shoda: ' + ', '.join(SC[d]['ev']) + ').'
    elif RM.get(d) and RM[d]['gp']:
        tx = RM[d]['gp']; note = RM[d]['how'] + '.'
    elif RM.get(d):
        cat = C; note = 'Platba 30.11. – GP výpis za listopad končí 29.11., transakce přijde v prosincovém výpisu (Comgate data do 27.11.).'
    elif r['Stav'].startswith('COMGATE'):
        cat = D; note = r.get('Poznámka') or 'Comgate – rozdíl částky (viz list Comgate).'
    else:
        cat = X; note = 'Žádné přílohy u rezervace.' if n == 0 else 'Ústřižek k této platbě mezi přílohami není.'
    if d == '001/26/1348':
        note += ' Zbytek 150,00 € (28.11. 15:02 kartou 9939) je v GP spárován s jiným dokladem – pravděpodobně dvojí zápis v Renteonu.'
    got = round(sum(t['amt'] for t in tx), 2) if tx else None
    diff = round(got - a, 2) if tx else None
    if tx:
        cat = F if abs(diff) <= 1 else D
    if cat == D and not tx:
        cgr = next((c for c in R['cg_rows'] if c.get('Doklad Renteon') == d), None)
        if cgr:
            got = cgr['Částka']; diff = round(got - a, 2)
            tx = [{'src': 'CG', 'dt': cgr['Datum Comgate'][:16], 'term': cgr['Terminál'], 'card': None, 'amt': got}]
            note = f"Comgate {cgr['Datum Comgate'][:16]} {got:.2f} € vs Renteon {a:.2f} € – překlep při zápisu do Renteonu."
            if abs(diff) <= 1:
                cat = F
        else:
            diff = None
    if cat == X and a < 0:
        cat = 'VRATKA NEDOLOŽENA'
        note = note + ' Vratka na kartu v GP/Comgate není – klient peníze zřejmě nedostal (Renteon je eviduje jako vrácené).'
    # dopad (o kolik méně peněz než v Renteonu): +chybí / −přebývá
    if cat in (F, 'BEZ DOPADU', C):
        miss = 0.0
    elif cat == D:
        miss = -diff if diff is not None else None
    elif cat in ('VRATKA NEPROBĚHLA', 'VRATKA NEDOLOŽENA'):
        miss = 0.0
    else:
        miss = a
    if cat == X and d in CAND and CAND[d]:
        note += ' Nejbližší v GP (jiná částka/datum): ' + ' | '.join(CAND[d][:2])
    out.append({**r, 'Ústřižků v Renteonu': n, 'Ověřený stav': cat,
                'GP/Comgate transakce': '; '.join(f"{t['src']} {t['dt']} {t['term']} {('*'+t['card']) if t.get('card') else ''} {t['amt']:.2f}" for t in tx),
                'Přijato (GP/Comgate)': got, 'Rozdíl přijato − Renteon': diff, 'Skutečně chybí': miss, 'Zjištění': note})
json.dump(out, open('brokers/missing_verified.json', 'w'), ensure_ascii=False, indent=1)
from collections import defaultdict
s = defaultdict(lambda: [0, 0.0, 0.0])
for o in out:
    k = o['Ověřený stav']; s[k][0] += 1
    if o['Skutečně chybí']:
        s[k][1 if o['Měna'] == 'EUR' else 2] += o['Skutečně chybí']
for k, v in s.items():
    print(f'{k:35s} {v[0]:3d}  chybí EUR {v[1]:9.2f}  CZK {v[2]:10.2f}')
tot = [sum(o['Skutečně chybí'] or 0 for o in out if o['Měna'] == c) for c in ('EUR', 'CZK')]
print('CELKEM skutečně chybí EUR %.2f CZK %.2f' % tuple(tot))

# převody (TA/BT) nedohledané v bance – ověření ústřižky ve všech verzích rezervace
TR = {
    'OSR/26/168': ('KARTA', gp('2026-06-03 14:47', '3699', 101.13), 'Ústřižek: PRODEJ 101,13 € 3.6. 14:47 T428239 karta 3699 – zaplaceno kartou, v Renteonu chybně jako převod (TA).'),
    'OSR/26/680': ('KARTA', gp('2026-08-07 16:20', '9009', 391.38), 'Ústřižek: PRODEJ 391,38 € 7.8. 16:20 T428239 karta 9009 – zaplaceno kartou, v Renteonu chybně jako převod (TA) a až 12.10.'),
    '001/26/51': ('KARTA', gp('2026-01-20 16:54', '7800', 105.79), 'Ústřižek (rez. 26-001-68): PLATBA 105,79 € 20.1. 16:54 T11292316 karta 7800 – zaplaceno kartou, v Renteonu chybně jako převod (TA).'),
    '001/26/270': ('KARTA', gp('2026-04-27 20:05', '6048', 168.85), 'Ústřižek: PLATBA 168,85 € 27.4. 20:05 T11292316 karta 6048 – zaplaceno kartou, v Renteonu chybně jako převod (TA).'),
    '001/26/1000': ('KARTA', gp('2026-07-08 13:24', '2904', 1534.43), 'Ústřižek: PLATBA 1 534,43 € 8.7. 13:24 T11292316 karta 2904 – zaplaceno kartou, v Renteonu chybně jako převod (BT) a až 21.9.'),
    'PRG/26/3189': ('DUPLICITA', None, 'Ústřižek: PRODEJ 175,68 € 30.8. 18:22 T476426 karta 6723 – tato platba je v Renteonu už jako karta (PRG/26/3191, spárováno). Převod TA je druhý zápis téže platby.'),
    'PRG/26/3776': ('DUPLICITA', None, 'Ústřižek: PRODEJ 144,67 € 30.9. 10:22 T476426 karta 5164 – tato platba je v Renteonu už jako karta (PRG/26/3778, spárováno). Převod TA je druhý zápis téže platby.'),
    'PRG/26/4529': ('CHYBÍ', None, 'Ústřižky jen zrušení předautorizace 750 € (24.6.); k převodu 71,03 € doklad není, v bance ani GP nenalezen.'),
}
json.dump({k: {'typ': t, 'gp': g, 'note': n} for k, (t, g, n) in TR.items()}, open('brokers/transfers_verified.json', 'w'), ensure_ascii=False, indent=1)
