"""Vytáhne z OCR textu ústřižků terminálů klíčová pole (terminál, datum, čas, částka, karta, typ, autorizace)."""
import re, json, glob, os, sys

GP_TERMS = ['476426', '11292316', '617587', '619996', '570590', '428239']
AMT_RE = re.compile(r'(?<![\d.,])(\d{1,3}(?:[ .]\d{3})*|\d+)[,.](\d{2})(?!\d)')
DATE_RE = re.compile(r'(?<!\d)([0-3]?\d)[./-]([01]?\d)[./-]((?:20)?2[4-7]|(?:2|4|8)8?2[4-7])(?!\d)')
TIME_RE = re.compile(r'(?<!\d)([0-2]\d)[:.]([0-5]\d)(?:[:.]([0-5]\d))?(?!\d)')
L4_RE = re.compile(r'(?:\*{2,}|X{2,}|x{2,}|Last 4[^\d]{0,15}|[•·]{2,})\s*(\d{4})(?!\d)')
AUTH_RE = re.compile(r'(?:Auth\w*|Autoriz\w*|AUTH\w*|APPR\w*|Schv\w*)[^\d\n]{0,12}(\d{6})', re.I)


def fix_year(y):
    y = y[-2:]
    return '20' + y


def parse(txt):
    t = txt.replace('O0', '00')
    terms = set(re.findall(r'NEXG\d{4}', t))
    for gt in GP_TERMS:
        if gt in t:
            terms.add(gt)
    amts = []
    for line in t.splitlines():
        cur = None
        if re.search(r'€|EUR|EVR', line):
            cur = 'EUR'
        elif re.search(r'K[čc]|CZK', line):
            cur = 'CZK'
        for m in AMT_RE.finditer(line):
            v = float(m.group(1).replace(' ', '').replace('.', '') + '.' + m.group(2))
            if 0 < v < 100000:
                amts.append((v, cur))
    dates = []
    for m in DATE_RE.finditer(t):
        d, mo, y = int(m.group(1)), int(m.group(2)), fix_year(m.group(3))
        if 1 <= d <= 31 and 1 <= mo <= 12:
            dates.append(f'{y}-{mo:02d}-{d:02d}')
    times = [f'{m.group(1)}:{m.group(2)}' for m in TIME_RE.finditer(t) if int(m.group(1)) < 24]
    l4 = re.findall(L4_RE, t)
    auth = re.findall(AUTH_RE, t)
    up = t.upper()
    kinds = [k for k, pats in {
        'REFUND': ['REFUND', 'VRÁCEN', 'VRACEN', 'NAVRAT'],
        'CANCEL': ['CANCELLATION', 'STORNO', 'ZRUŠ', 'ZRUS', 'VOID'],
        'PREAUTH': ['PRE-AUTH', 'PREAUTH', 'PREDAUTOR', 'PŘEDAUTOR', 'RESERVATION'],
        'COMPLETION': ['COMPLETION', 'DOKONČ', 'DOKONC'],
        'SALE': ['SALE', 'PRODEJ', 'PLATBA', 'UCTENKA PRO OBCH', 'CUSTOMER RECEIPT', 'MERCHANT'],
        'DECLINED': ['DECLINED', 'ZAMÍTN', 'ZAMITN', 'NOT APPROVED', 'NESCHV'],
    }.items() if any(p in up for p in pats)]
    return {'terms': sorted(terms), 'amts': amts, 'dates': sorted(set(dates)), 'times': sorted(set(times)),
            'l4': sorted(set(l4)), 'auth': sorted(set(auth)), 'kinds': kinds}


if __name__ == '__main__':
    d = sys.argv[1]
    out = {}
    for f in glob.glob(os.path.join(d, '*.txt')):
        k = os.path.basename(f).split('.')[0]
        out.setdefault(k, {'terms': set(), 'amts': [], 'dates': set(), 'times': set(), 'l4': set(), 'auth': set(), 'kinds': set()})
        p = parse(open(f, errors='ignore').read())
        o = out[k]
        for fld in ('terms', 'dates', 'times', 'l4', 'auth', 'kinds'):
            o[fld] |= set(p[fld])
        o['amts'] += [a for a in p['amts'] if a not in o['amts']]
    for k, o in out.items():
        for fld in ('terms', 'dates', 'times', 'l4', 'auth', 'kinds'):
            o[fld] = sorted(o[fld])
    json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, indent=0)
    print(len(out))
