#!/usr/bin/env python3
"""Parse all Fio bank CSV files into a unified DataFrame."""
import csv, json, sys, re
from pathlib import Path
from glob import glob
from collections import Counter

FIO_DIR = Path(sys.argv[1])
OUT = Path(sys.argv[2])

ACCOUNT_LABELS = {
    "2501438835": "CZ_RX_CZK",
    "2702688339": "SK_RX_EUR",
    "2801438837": "CZ_RX_EUR",
}

all_rows = []
for fp in sorted(glob(str(FIO_DIR / "Vypis_z_uctu-*.csv"))):
    name = Path(fp).name
    m = re.match(r"Vypis_z_uctu-(\d+)_(\d{8})-(\d{8})_cislo-(\d+)\.csv", name)
    if not m: continue
    acct, dfrom, dto, cnum = m.groups()
    label = ACCOUNT_LABELS.get(acct, acct)
    
    with open(fp, encoding='utf-8-sig') as f:
        content = f.read()
    lines = content.split('\n')
    header_idx = None
    for i, line in enumerate(lines):
        if line.startswith('"ID operace"'):
            header_idx = i; break
    if header_idx is None: continue
    
    reader = csv.reader(lines[header_idx:], delimiter=';', quotechar='"')
    rows = list(reader)
    headers = rows[0]
    for r in rows[1:]:
        if not r or not r[0]: continue
        rec = dict(zip(headers, r + [''] * (len(headers) - len(r))))
        amount_str = rec.get('Objem', '').replace(' ', '').replace('\xa0', '').replace(',', '.')
        try: amount = float(amount_str)
        except: amount = None
        all_rows.append({
            'account_label': label, 'account_number': acct,
            'statement_number': cnum, 'period_from': dfrom, 'period_to': dto,
            'op_id': rec.get('ID operace'), 'date': rec.get('Datum'),
            'amount': amount, 'currency': rec.get('Měna'),
            'counter_account': rec.get('Protiúčet'), 'counter_name': rec.get('Název protiúčtu'),
            'bank_code': rec.get('Kód banky'), 'ks': rec.get('KS'), 'vs': rec.get('VS'),
            'ss': rec.get('SS'), 'note': rec.get('Poznámka'), 'message': rec.get('Zpráva pro příjemce'),
            'type': rec.get('Typ'), 'performed_by': rec.get('Provedl'),
            'specification': rec.get('Upřesnění'), 'bic': rec.get('BIC'),
            'instruction_id': rec.get('ID pokynu'),
        })

print(f"Loaded {len(all_rows)} rows across {len(set(r['account_label'] for r in all_rows))} accounts")
by_acc = Counter(r['account_label'] for r in all_rows)
print("By account (all transactions):", by_acc.most_common())
by_acc_income = {}
for r in all_rows:
    if r['amount'] and r['amount'] > 0:
        d = by_acc_income.setdefault(r['account_label'], {'count': 0, 'sum': 0.0})
        d['count'] += 1; d['sum'] += r['amount']
print("Incoming by account:", by_acc_income)
OUT.write_text(json.dumps(all_rows, ensure_ascii=False))
