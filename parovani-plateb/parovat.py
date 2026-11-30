#!/usr/bin/env python3
"""Spáruje platby ze Spořitelny s neuhrazenými fakturami ve Vyfakturuj."""
import csv, json, re
from pathlib import Path

base = Path('/home/claude/parovani_plateb')

# Load invoices
invoices = []
with open(base/'neuhrazene_faktury_RX_Auto_2026-11-30.csv', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        invoices.append({
            'cislo': r['cislo'],
            'vs': r['vs'],
            'odberatel': r['odberatel'],
            'castka': float(r['castka']),
            'status': r['status'],
        })

# Load payments
payments = json.loads((base/'platby_sporitelna.json').read_text(encoding='utf-8'))

# Build VS → invoice map
by_vs = {inv['vs']: inv for inv in invoices}

# Match
matched = []          # (invoice, payment) - exact VS + amount
vs_match_no_amount = [] # VS matches but amount differs (partial/overpay)
unmatched_pay = []    # payments with no matching invoice
amount_match_in_text = []  # VS not matching but invoice number in message text

for p in payments:
    vs = p['vs']
    castka = p['castka']
    zprava = p.get('zprava','')

    # Try direct VS match
    if vs in by_vs:
        inv = by_vs[vs]
        if abs(inv['castka'] - castka) < 0.01:
            matched.append((inv, p))
        else:
            vs_match_no_amount.append((inv, p))
        continue

    # Try finding any invoice number in message (for grouped payments or wrong VS)
    found_in_msg = []
    for inv in invoices:
        if inv['vs'] in zprava:
            found_in_msg.append(inv)
    if found_in_msg:
        amount_match_in_text.append((found_in_msg, p))
        continue

    unmatched_pay.append(p)

# Build set of matched invoice numbers (by exact VS+amount)
matched_cisla = {inv['cislo'] for inv, _ in matched}

# Also mark invoices mentioned in grouped payment messages as "likely paid"
likely_paid = set()
for invs, p in amount_match_in_text:
    for inv in invs:
        likely_paid.add(inv['cislo'])

still_unpaid = [i for i in invoices if i['cislo'] not in matched_cisla and i['cislo'] not in likely_paid]

# Output
print(f"=== PÁROVÁNÍ PLATEB ===")
print(f"Platby ze Spořitelny (posledních 30 dní): {len(payments)}")
print(f"Neuhrazené faktury ve Vyfakturuj: {len(invoices)}")
print()
print(f"✅ EXAKTNÍ SHODA (VS + částka): {len(matched)}")
for inv, p in sorted(matched, key=lambda x: x[0]['cislo'], reverse=True):
    print(f"  {inv['cislo']}  {inv['castka']:>12,.2f} Kč  {inv['odberatel'][:35]:35}  ← platba {p['datum']}")
print()
print(f"⚠️  VS SEDÍ, ČÁSTKA NESEDÍ: {len(vs_match_no_amount)}")
for inv, p in vs_match_no_amount:
    print(f"  {inv['cislo']}  fakturováno {inv['castka']:,.2f}  ×  přišlo {p['castka']:,.2f}  ({inv['odberatel'][:30]})")
print()
print(f"📎 VS NESEDÍ, ALE V ZPRÁVĚ NALEZENA ČÍSLA FAKTUR: {len(amount_match_in_text)}")
for invs, p in amount_match_in_text:
    cisla = ', '.join(i['cislo'] for i in invs)
    soucet = sum(i['castka'] for i in invs)
    print(f"  Platba {p['castka']:>12,.2f} Kč → faktury {cisla} (součet {soucet:,.2f})  [{p['zprava'][:60]}]")
print()
print(f"❌ PLATBY BEZ SHODY VE VYFAKTURUJ ({len(unmatched_pay)}):")
for p in unmatched_pay:
    print(f"  {p['datum']}  VS={p['vs'] or '-':14}  {p['castka']:>12,.2f} Kč  {p['protistrana']:28}  {p['zprava'][:50]}")
print()
print(f"=== STÁLE NEUHRAZENÉ FAKTURY ({len(still_unpaid)}) ===")
by_status = {}
for i in still_unpaid:
    by_status.setdefault(i['status'], []).append(i)

# Sort statuses: po splatnosti first (negative), then by days
def sort_key(s):
    m = re.search(r'(-?\d+)', s)
    if m: return int(m.group(1))
    if 'Dnes' in s: return 0
    if 'Zítra' in s: return 1
    return 999
for status in sorted(by_status.keys(), key=sort_key):
    print(f"\n-- {status} --")
    for i in sorted(by_status[status], key=lambda x: x['castka'], reverse=True):
        print(f"  {i['cislo']}  {i['castka']:>12,.2f} Kč  {i['odberatel']}")

soucet_match = sum(inv['castka'] for inv,_ in matched)
soucet_unpaid = sum(i['castka'] for i in still_unpaid)
print(f"\n\n=== SOUHRN ===")
print(f"Spárováno exaktně:          {soucet_match:>14,.2f} Kč  ({len(matched)} faktur)")
print(f"Pravděpodobně uhrazeno:     {sum(sum(i['castka'] for i in invs) for invs,_ in amount_match_in_text):>14,.2f} Kč  (seskupené platby)")
print(f"Stále neuhrazeno celkem:    {soucet_unpaid:>14,.2f} Kč  ({len(still_unpaid)} faktur)")
