"""ČS EUR účet 2211702263 – PDF výpisy → JSON (kontrola proti Celkem přišlo/odešlo)."""
import subprocess, re, glob, json, sys
src = sys.argv[1] if len(sys.argv) > 1 else '/mnt/user-data/uploads/Downloads/recon_2026/cs_eur'
num = lambda s: float(s.replace(' ', '').replace(' ', '').replace('+', ''))
out = []; checks = []
for f in sorted(glob.glob(src + '/*.pdf')):
    t = subprocess.run(['pdftotext', '-layout', f, '-'], capture_output=True, text=True).stdout
    per = re.search(r'Období:\s*([\d.]+)\s*-\s*([\d.]+)', t)
    inn = num(re.search(r'Celkem přišlo:\s*([+\-\d \.]+)', t).group(1).strip()); outt = num(re.search(r'Celkem odešlo:\s*([+\-\d \.]+)', t).group(1).strip())
    lines = t.split('\n'); txs = []
    for i, l in enumerate(lines):
        m = re.match(r'\s{40,}(\d\d\.\d\d\.\d{4}) (\S.*?)\s{2,}(.*?)\s+([+\-][\d ]+\.\d\d)\s*$', l)
        if not m: continue
        rest = m.group(3)
        ca = re.match(r'(\S+)?\s*(\S+)?', rest.strip())
        name = ''; detail = []
        for l2 in lines[i + 1:i + 7]:
            if re.match(r'\s{40,}\d\d\.\d\d\.\d{4} ', l2): break
            s2 = l2.strip()
            if s2: detail.append(re.sub(r'\s{2,}', ' | ', s2))
        if len(lines) > i + 1:
            mm = re.match(r'\s{60,}(\S.*?)\s{2,}', lines[i + 1] + '  ')
            name = mm.group(1).strip() if mm else ''
        txs.append({'date': m.group(1), 'type': m.group(2).strip(), 'counter': rest.strip(), 'name': name, 'amount': num(m.group(4)),
                    'detail': ' / '.join(detail)[:300], 'source_file': f.split('/')[-1], 'currency': 'EUR', 'account': 'CS_EUR_2211702263'})
    pi = round(sum(x['amount'] for x in txs if x['amount'] > 0), 2); po = round(sum(x['amount'] for x in txs if x['amount'] < 0), 2)
    checks.append((f.split('_')[-1], per.group(1) + '-' + per.group(2), inn, pi, outt, po))
    out += txs
for c in checks: print(c, 'OK' if abs(c[2] - c[3]) < 0.01 and abs(c[4] - c[5]) < 0.01 else 'ROZDÍL')
json.dump(out, open('/home/claude/recon/data/cs_eur_2026.json', 'w'), ensure_ascii=False)
print(len(out))
