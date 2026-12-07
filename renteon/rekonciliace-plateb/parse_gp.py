#!/usr/bin/env python3
"""Parse GP PDF statements (CZ+SK). Rows: CARD, ADM (fees/chargebacks), PAYOUT. Integrity: sum vs 'tržby celkem'."""
import json, re, subprocess, sys, unicodedata
from pathlib import Path
from collections import Counter, defaultdict

GP_ROOT, OUT, CHECK_OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

DATE_START = re.compile(r'^\s*(\d{2}\.\d{2}\.\d{4})(?:\s+(\d{2}:\d{2}))?\s+(.*)$')
TIME_ONLY = re.compile(r'^\s*(\d{2}:\d{2})\b')
CARD = re.compile(r'^\d{6}\*{3,}\d{4}$')
AMT_FULL = re.compile(r'^-?\d{1,3}(?:[ \xa0]\d{3})*,\d{2}$')
SECTION = re.compile(r'Podrobný (?:přehled|prehľad) (?:plateb|platieb)')
END = re.compile(r'Poh\S{0,3}dávky\s*\(|Souhrn za platební|Súhrn za platobné|Souhrn za DCC|Súhrn za DCC|Souhrn zúčtovaných|Súhrn zúčtovaných')
META = {
 'merchant_id': re.compile(r'(?:merchant ID|číslo obchodníka):\s*(\d+)'),
 'merchant_name': re.compile(r'(?:název obchodníka|názov obchodníka):\s*(.+?)\s{2,}'),
 'currency': re.compile(r'(?:měna|mena):\s*(\w{3})'),
 'iban_last4': re.compile(r'IBAN:\s*\*+(\d{4})'),
}
PERIOD = re.compile(r'(?:sledované období|sledované obdobie):\s*([\d.]+)\s*>\s*([\d.]+)')
TOTAL = re.compile(r'(?:tržby celkem|tržby celkom):\s*(-?[\d \xa0]+,\d{2})')
COUNT = re.compile(r'počet transakc(?:í|ií):\s*(\d+)')

def num(s): return float(s.replace(' ','').replace('\xa0','').replace(',','.'))
def cols(s): return [c.strip() for c in re.split(r'\s{2,}', s.strip()) if c.strip()]

def adm_category(desc):
    d = desc.lower()
    if 'chb' in d or 'chargeback' in d: return 'CHARGEBACK'
    if 'settlement' in d: return 'FEE_SETTLEMENT'
    if 'serv.pop' in d or 'care' in d or 'analytics' in d or 'sim' in d or 'predautor' in d or 'poplatek' in d or 'popl' in d: return 'FEE_SERVICE'
    return 'ADM_OTHER'

BRAND_ROW = re.compile(r'^\s*([A-Za-z][A-Za-z ]+?)\s{2,}(-?\d{1,3}(?:[ \xa0]\d{3})*,\d{2})\s{2,}(-?\d{1,3}(?:[ \xa0]\d{3})*,\d{2})\s{2,}(\d+)\b')
def brand_summary(text):
    """Card totals from 'Souhrn zúčtovaných' brand table (excludes brandless ADM row and 'celkem')."""
    out_sum, out_cnt = 0.0, 0
    seg_starts = [m.end() for m in re.finditer(r'S[oú]u?hrn zúčtovaných', text)]
    for st in seg_starts:
        seg = text[st: st+6000]
        for ln in seg.split('\n'):
            if re.match(r'^\s*(celkem|celkom)\b', ln): break
            m = BRAND_ROW.match(ln)
            if m and not re.match(r'^(celkem|celkom|počet|tržby|výnos)', m.group(1).strip()):
                out_sum += num(m.group(2)); out_cnt += int(m.group(4))
    return round(out_sum,2), out_cnt
rows, checks = [], []
for fp in sorted(GP_ROOT.rglob("*.pdf")):
    text = unicodedata.normalize('NFC', subprocess.run(['pdftotext','-layout',str(fp),'-'],capture_output=True,text=True).stdout)
    meta = {k: (r.search(text).group(1).strip() if r.search(text) else None) for k, r in META.items()}
    pm = PERIOD.search(text)
    meta['period_from'], meta['period_to'] = (pm.group(1).rstrip('.'), pm.group(2).rstrip('.')) if pm else (None, None)
    lines = text.split('\n')
    in_detail, file_rows = False, []
    for i, ln in enumerate(lines):
        if SECTION.search(ln): in_detail = True; continue
        if END.search(ln): in_detail = False; continue
        if not in_detail: continue
        m = DATE_START.match(ln)
        if not m: continue
        date, tm, rest = m.groups()
        if not tm and i+1 < len(lines):
            t2 = TIME_ONLY.match(lines[i+1])
            if t2: tm = t2.group(1)
        c = cols(rest)
        if not c: continue
        amts = [num(x) for x in c if AMT_FULL.match(x)]
        if not amts: continue
        base = dict(meta, source_file=fp.name, date=date, time=tm, amount_gross=amts[0], amount_net=amts[-1])
        mcard = re.match(r'^(\d{6}\*{3,}\d{4})\s+(\S.*)$', c[0])
        if mcard:  # card + brand glued with single space (Maestro 19-digit PAN)
            c = [mcard.group(1), mcard.group(2)] + c[1:]
        if CARD.match(c[0]):
            brand = c[1] if len(c) > 1 else None
            term = next((x for x in c[2:] if re.fullmatch(r'\d{6,8}', x)), None)
            ref = None
            if term:
                idx = c.index(term)
                if idx+1 < len(c) and re.fullmatch(r'\d{1,8}', c[idx+1]): ref = c[idx+1]
            ttype = next((x for x in c if re.fullmatch(r'[RDCNF]', x)), None)
            file_rows.append(dict(base, kind='CARD', card_last4=c[0][-4:], brand=brand, terminal_id=term, reference=ref, tx_type=ttype, description=None))
        elif c[0].lower().startswith('platba'):
            file_rows.append(dict(base, kind='PAYOUT', description=' '.join(c[:2])))
        else:
            # ADM line: description is everything before 'ADM' token
            joined = rest
            desc = re.split(r'\s+ADM\b', joined)[0].strip()
            ttype = next((x for x in c if re.fullmatch(r'[RDCNF]', x)), None)
            file_rows.append(dict(base, kind='ADM', category=adm_category(desc), description=desc, tx_type=ttype))
    rows.extend(file_rows)
    summ_total = round(sum(num(x) for x in TOTAL.findall(text)), 2)
    b_sum, b_cnt = brand_summary(text)
    cards = [r for r in file_rows if r['kind']=='CARD']
    parsed_total = round(sum(r['amount_gross'] for r in file_rows if r['kind'] in ('CARD','ADM')), 2)
    checks.append({'file': fp.name, **{k: meta[k] for k in ('merchant_id','currency','period_from','period_to')},
                   'summary_count': sum(int(x) for x in COUNT.findall(text)),
                   'parsed_card': sum(1 for r in file_rows if r['kind']=='CARD'),
                   'parsed_adm': sum(1 for r in file_rows if r['kind']=='ADM'),
                   'summary_total': summ_total, 'parsed_total': parsed_total,
                   'diff': round(parsed_total - summ_total, 2),
                   'brand_sum': b_sum, 'brand_cnt': b_cnt,
                   'card_sum': round(sum(r['amount_gross'] for r in cards),2), 'card_cnt': len(cards),
                   'card_diff': round(sum(r['amount_gross'] for r in cards) - b_sum, 2)})

bad = [c for c in checks if abs(c['card_diff']) > 0.05 or c['card_cnt'] != c['brand_cnt']]
print(f"Files: {len(checks)} | rows: {len(rows)} | kinds: {Counter(r['kind'] for r in rows)}")
print(f"Files where CARD list != brand summary (sum or count): {len(bad)}")
for c in bad: print("  ", {k:c[k] for k in ('file','brand_cnt','card_cnt','brand_sum','card_sum','card_diff')})
print("ADM categories:", Counter(r.get('category') for r in rows if r['kind']=='ADM'))
OUT.write_text(json.dumps(rows, ensure_ascii=False))
CHECK_OUT.write_text(json.dumps(checks, ensure_ascii=False, indent=1))
