"""Nevyfakturované položky: uzavřené smlouvy 2026, kde Total > TotalPaid. Položka smlouvy − vyfakturováno (po názvu služby)."""
import json, re
from collections import defaultdict
D='/home/claude/recon/'
rows=[]
for ent,cf,uf,pf in [('CZ','data/rnt_contracts_cz_2026.json','data/rnt_unbilled_cz.json','data/payments_cz_merged.json'),('SK','data/rnt_contracts_sk_2026.json','data/rnt_unbilled_sk.json','data/payments_sk_merged.json')]:
    C={b['Number']:b for b in json.load(open(D+cf))}
    P=json.load(open(D+pf)); pdoc={}
    for p in P: pdoc.setdefault(p['FinanceDocumentNumber'],p)
    for r in json.load(open(D+uf)):
        b=C[r['bn']]; left=round(b['Total']-b['TotalPaid'],2)
        def grp(n,tf=False,dm=False):
            nl=n.lower()
            if tf or 'přestup' in nl or 'pokut' in nl or 'fine' in nl or 'penalt' in nl and 'smok' not in nl: return 'pokuta'
            if dm or 'poškoz' in nl or 'damage' in nl: return 'škoda'
            if 'palivo' in nl or 'fuel' in nl or 'natank' in nl or 'tankov' in nl: return 'palivo'
            if 'čištěn' in nl or 'dirty' in nl or 'clean' in nl or 'smok' in nl: return 'čištění/kouření'
            if 'půjčení' in nl or 'prodlou' in nl: return 'nájem/prodloužení'
            if 'kilomet' in nl: return 'km navíc'
            return re.sub(r'[^a-zá-ž]','',nl)[:14]
        inv=defaultdict(float); det=defaultdict(list)
        for d in r['docs']:
            for it in d['items']: inv[grp(it['n'])]+=it.get('AmountTotal',it.get('Amount',0)) or 0
        con=defaultdict(float)
        for s in r['svc']:
            q=s['q'] or 1
            tot=s['a']*q if (q>1 and grp(s['n'],s['tf'],s['dmg']) not in ('nájem/prodloužení',)) else s['a']
            g=grp(s['n'],s['tf'],s['dmg']); con[g]+=tot; det[g].append(f"{s['n'][:45]}{' %d×%.2f'%(q,s['a']) if q>1 else ' %.2f'%tot}")
        diffs={g:round(con[g]-inv.get(g,0),2) for g in con if con[g]-inv.get(g,0)>0.5}
        import itertools
        pick=None
        ks=list(diffs)
        for n in range(1,len(ks)+1):
            for comb in itertools.combinations(ks,n):
                if abs(sum(diffs[k] for k in comb)-left)<=1.0: pick=comb; break
            if pick: break
        billed_unpaid = round(left - sum(diffs[k] for k in pick),2) if pick else None
        if not pick:
            # nevysvětleno položkami → pravděpodobně vyfakturováno, ale nezaplaceno / dobropis
            ext=[k for k in ks if k in ('pokuta','škoda','palivo','čištění/kouření','km navíc')]
            pick=tuple(ext)
        un=[(g, diffs[g], ' + '.join(det[g])) for g in pick]
        sumun=round(sum(x[1] for x in un),2)
        cats=set(g if g in ('pokuta','škoda','palivo','čištění/kouření','nájem/prodloužení','km navíc') else 'jiné' for g,_,_ in un)
        docs=', '.join(f"{d['no']} ({pdoc.get(d['no'],{}).get('PaymentTypeCode','?')} {d['total']})" for d in r['docs'])
        cb = any(d['no'] in ('PRG/26/1067','PRG/26/1638','PRG/26/3457') for d in r['docs'])
        rows.append({'Entita':ent,'Broker / zdroj':b['AgencyName'] or 'přímý klient','Rezervace':r['bn'],'Měna':b['CurrencyCode'],
            'Výdej':b['DateOut'][:10],'Vrácení':(b['DateIn'] or '')[:10],'Smlouva celkem':b['Total'],'Uhrazeno/vyfakturováno':b['TotalPaid'],
            'Nevyfakturováno':left,'Typ':', '.join(sorted(cats)) or '?',
            'Nevyfakturované položky':'; '.join(f"{g}: {a:.2f} ({t})" for g,a,t in un) or '(položky jsou vyfakturované – doklad nezaplacen / dobropis)',
            'Kontrola (součet položek)':sumun,'Vystavené doklady':docs,
            'Pozn.':'chargeback – dobropis vystaven, klientovi poslán odkaz k úhradě' if cb else ''})
json.dump(rows,open(D+'brokers/unbilled.json','w'),ensure_ascii=False,indent=0)
from collections import Counter
print(len(rows)); print(Counter(r['Typ'] for r in rows))
print('mismatch',[ (r['Rezervace'],r['Nevyfakturováno'],r['Kontrola (součet položek)']) for r in rows if abs(r['Nevyfakturováno']-r['Kontrola (součet položek)'])>1])
