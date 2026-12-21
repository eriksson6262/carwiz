"""Nové tyrkysové smlouvy (diff dvou přehledů) → doplatky do dneška + skupiny pravidelných faktur.

Použití:
  python3 tyrkys_vozy.py novy.xlsx 2000-01-01 > data/new.json
  python3 tyrkys_vozy.py stary.xlsx 2000-01-01 > data/old.json
  python3 doplatky.py data/new.json data/old.json [dnes=YYYY-MM-DD]

Klíč diffu = (RZ, start, konec, cena) – prodloužení (stejná RZ, nová smlouva) se bere jako nová položka.
Doplatek = všechna měsíční období, která už začala (start ≤ dnes), 1 řádek na vůz:
  "rz: X, (období: dd.mm.rrrr-dd.mm.rrrr) model", cena = J × počet období.
Pravidelná faktura: start = první dosud nevyfakturované období, typ „Podle data“,
konec = začátek posledního celého období (poslední fa kryje přesně do konce smlouvy B).
Neúplné poslední období = J/30 × dny → samostatná jednorázová pravidelná fa.
Vozy se stejným startem i koncem se slučují do jedné pravidelné faktury.
Před vystavením ověř ve Vyfakturuj, že staré pravidelné fa (prodloužení) skončily
těsně před novým startem a že RZ není na žádné vystavené fa od začátku nové smlouvy.
"""
import json, sys, datetime as dt
from collections import defaultdict
from dateutil.relativedelta import relativedelta

D = dt.date.fromisoformat
F = lambda d: d.strftime("%d.%m.%Y")


def main(new, old, dnes=None):
    today = D(dnes) if dnes else dt.date.today()
    n, o = json.load(open(new)), json.load(open(old))
    ko = {tuple(r[:4]) for r in o}
    nove = [r for r in n if tuple(r[:4]) not in ko]
    total, groups = 0, defaultdict(list)
    for rz, a, b, j, row, firma in nove:
        S, B = D(a), D(b)
        k = 0
        while S + relativedelta(months=k) <= today and S + relativedelta(months=k) <= B:
            k += 1
        konec_dopl = S + relativedelta(months=k) - dt.timedelta(1)
        total += j * k
        print(f"DOPLATEK {rz} ({firma}) {F(S)}-{F(konec_dopl)}: {k} × {j} = {j*k}")
        nxt = S + relativedelta(months=k)
        m = 0
        while nxt + relativedelta(months=m + 1) - dt.timedelta(1) <= B:
            m += 1
        if m:
            groups[(F(nxt), F(nxt + relativedelta(months=m - 1)))].append((rz, j))
        zbytek_od = nxt + relativedelta(months=m)
        if zbytek_od <= B:
            dny = (B - zbytek_od).days + 1
            print(f"  JEDNORÁZOVĚ {rz} {F(zbytek_od)}-{F(B)}: {j}/30 × {dny} = {round(j/30*dny, 2)}")
    print(f"DOPLATKY CELKEM bez DPH: {total}")
    for (s, e), vozy in sorted(groups.items()):
        print(f"PRAVIDELNÁ {' '.join(v[0] for v in vozy)}: start {s}, konec {e}, " +
              ", ".join(f"{rz} {j}" for rz, j in vozy))


if __name__ == "__main__":
    main(*sys.argv[1:])
