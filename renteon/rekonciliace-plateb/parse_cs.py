#!/usr/bin/env python3
"""Parse Česká spořitelna PDF statements (6534456309/0800)."""
import json, re, subprocess, sys
from pathlib import Path
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
ENTRY = re.compile(r'^\s{20,}(\d{2}\.\d{2}\.\d{4})\s+(\S.*?)\s{2,}(\S+/\d{4})?\s*(\d+)?\s+([+-][\d ]+\.\d{2})\s*$')
ENTRY2 = re.compile(r'^\s{20,}(\d{2}\.\d{2}\.\d{4})\s+(.+?)\s+([+-][\d ]+\.\d{2})\s*$')
rows = []; checks = []
for fp in sorted(SRC.glob('Vypis_z_uctu_0-6534456309_z_*.pdf')):
    t = subprocess.run(['pdftotext','-layout',str(fp),'-'],capture_output=True,text=True).stdout
    L = t.split('\n'); cur = None; file_rows = []
    for ln in L:
        m = ENTRY2.match(ln)
        if m and 'zůstatek' not in ln.lower():
            date, mid, amt = m.groups()
            parts = re.split(r'\s{2,}', mid.strip())
            cur = {'source_file': fp.name, 'date': date, 'type': parts[0], 'counter_account': next((p for p in parts[1:] if re.search(r'/\d{4}$', p)), None),
                   'vs': next((p for p in parts[1:] if re.fullmatch(r'\d{1,10}', p)), None),
                   'amount': float(amt.replace(' ','')), 'text': ''}
            file_rows.append(cur); continue
        if cur is not None and ln.strip() and not re.match(r'^\s*(M\||Strana|PŘEHLED|Zaúčtováno|Provedeno|Popis)', ln.strip()):
            if len(cur['text']) < 300: cur['text'] += ' ' + re.sub(r'\s{2,}', ' | ', ln.strip())
    inc = re.search(r'Celkem přišlo:\s*([\d ]+\.\d{2})', t); out = re.search(r'Celkem odešlo:\s*(-[\d ]+\.\d{2})', t)
    ps_in = round(sum(r['amount'] for r in file_rows if r['amount'] > 0), 2); ps_out = round(sum(r['amount'] for r in file_rows if r['amount'] < 0), 2)
    checks.append({'file': fp.name, 'stmt_in': float(inc.group(1).replace(' ','')) if inc else None, 'parsed_in': ps_in,
                   'stmt_out': float(out.group(1).replace(' ','')) if out else None, 'parsed_out': ps_out})
    rows.extend(file_rows)
for c in checks: print(c, 'OK' if c['stmt_in'] is not None and abs(c['stmt_in']-c['parsed_in'])<0.05 and abs(c['stmt_out']-c['parsed_out'])<0.05 else 'MISMATCH')
gp = [r for r in rows if 'global' in r['text'].lower() and r['amount'] > 0]
print(f"rows {len(rows)} | GP incoming {len(gp)} sum {round(sum(r['amount'] for r in gp),2)}")
OUT.write_text(json.dumps(rows, ensure_ascii=False))
