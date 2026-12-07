"""Hromadné faktury z Renteonu (financeDocumentCollectiveInvoice) × platby brokerů v bance."""
import json,re,itertools,datetime as dt
from collections import defaultdict
D='/home/claude/recon/'
BANK=json.load(open(D+'brokers/bank_broker.json'))
NAME={'Booking.com Transport Limited':'Booking.com (Rentalcars)','Discover Car Hire':'Discover Car Hire','CARTRAWLER':'CarTrawler','OFRAN':'Ofran','AurumCars GmbH':'AurumCars',
      'Enjoy Travel Technology Limited':'Enjoy Travel','AUTO EUROPE':'Auto Europe','Auto Europe':'Auto Europe','Zest Car Rental':'Economy Car Rentals / Zest','BSP AUTO':'BSP Auto (Voyage Reduc)','BSP Autos':'BSP Auto (Voyage Reduc)','RENTCARS BV':'Rentcars'}
pd=lambda s: dt.date(int(s[6:10]),int(s[3:5]),int(s[0:2]))
# Dec-2025 collectives paid in 2026 – amounts from bank (docs are 2025, not in 2026 payment export)
KNOWN={('CZ','INV/26/4'):2390.49,('SK','INV/26/1'):1148.56}
rows=[]; paysused=set()
for ent in ['CZ','SK']:
    C=json.load(open(D+f'data/rnt_collective_{ent.lower()}.json')); P=json.load(open(D+f'data/payments_{ent.lower()}_merged.json'))
    amt=defaultdict(float)
    for p in P: amt[p['FinanceDocumentId']]+=p['Amount']
    by=defaultdict(list)
    for c in C:
        if not re.search(r'/26/',c['no']): continue
        tot=round(sum(amt.get(i['fd'],0) for i in c['items']),2)
        if (ent,c['no']) in KNOWN: tot=KNOWN[(ent,c['no'])]
        by[NAME.get(c['client'],c['client'])].append(dict(ent=ent,no=c['no'],client=c['client'],date=pd(c['date']),frm=c['from'][:10],to=c['to'][:10],n=len(c['items']),tot=tot,paid=0.0,pays=[]))
    for br,cs in by.items():
        cs.sort(key=lambda c:(c['date'],c['no']))
        pays=sorted([b for b in BANK if b['entity']==ent and b['broker']==br],key=lambda b:b['date'])
        def eur(b):
            if b['currency']=='EUR': return b['amount']
            m=re.search(r'([\d.]+) EUR',b['text']); return float(m.group(1)) if m else None
        for b in pays:
            a=eur(b); bd=dt.date.fromisoformat(b['date'])
            open_=[c for c in cs if c['paid']==0 and c['date']<=bd and c['tot']>0]
            # 1) reference
            m=re.search(r'INV\s*26\s*(\d+)',b['text'])
            pick=None
            if m: pick=[c for c in open_ if c['no']==f'INV/26/{m.group(1)}']
            rc=re.search(r'RC\s*(\d{1,2})\s*/?\s*(2[56])',b['text'])
            if br.startswith('Booking') and rc:
                mm,yy=int(rc.group(1)),rc.group(2)
                if yy=='25': pick=None; cs.append(dict(ent=ent,no='(2025)',client=br,date=bd,frm='',to='',n=0,tot=a,paid=a,pays=[f"{b['date']} {a:.2f} úhrada RC {mm}/25 (2025)"])); continue
                pick=[c for c in open_ if c['to'][3:5]==f'{mm:02d}' and c['frm'][3:5]==f'{mm:02d}'] or [c for c in open_ if c['to'][3:5]==f'{mm:02d}']
                if mm==8: a=round(a+14230.81,2)  # REB25 rabat 2025 stržený z RC 8/26
            if br=='CarTrawler' and ent=='CZ' and b['date']<'2026-02-01':
                cs.append(dict(ent=ent,no='(2025)',client=br,date=bd,frm='',to='',n=0,tot=a,paid=a,pays=[f"{b['date']} {a:.2f} úhrada 2025"])); continue
            if br=='AurumCars' and 'OSR/25' in b['text']:
                cs.append(dict(ent=ent,no='(2025)',client=br,date=bd,frm='',to='',n=0,tot=a,paid=a,pays=[f"{b['date']} {a:.2f} úhrada 2025"])); continue
            if br=='Ofran' and b['date']=='2026-03-02':   # INV/26/6 (12/2025, 337.87) + INV/26/10 337.13
                pick=[c for c in open_ if c['no']=='INV/26/10']; a=round(a-337.87,2)
            if br=='Ofran' and b['date']=='2026-06-17':   # INV/26/28 556.60 − dobropis PRG/26/858 89.83 (není v hromadné)
                pick=[c for c in open_ if c['no']=='INV/26/28']; a=round(a+89.83,2)
            if not pick:
                for tol in (0.05,):
                    for n in range(1,5):
                        for comb in itertools.combinations(open_[-8:],n):
                            if abs(sum(c['tot'] for c in comb)-a)<=tol: pick=list(comb); break
                        if pick: break
            if not pick:   # Ofran zaokrouhluje, Auto Europe krátí ~5 %
                best=None
                for n in range(1,5):
                    for comb in itertools.combinations(open_[-8:],n):
                        s=sum(c['tot'] for c in comb); 
                        if s and 0.93<=a/s<=1.012 and (best is None or abs(s-a)<abs(best[0]-a)): best=(s,list(comb))
                if best: pick=best[1]
            if pick:
                s=sum(c['tot'] for c in pick)
                for c in pick:
                    share=round(a*c['tot']/s,2) if s else 0
                    c['paid']+=share; c['pays'].append(f"{b['date']} {a:.2f}"+(f" (z {s:.2f})" if len(pick)>1 or abs(s-a)>0.05 else ''))
            else:
                cs.append(dict(ent=ent,no='—',client=br,date=bd,frm='',to='',n=0,tot=0,paid=a,pays=[f"{b['date']} {a:.2f} NEPŘIŘAZENO: {b['text'][:60]}"]))
        if br=='CarTrawler' and ent=='CZ':   # CarTrawler platí podle vlastních remittance → FIFO
            cs=[c for c in cs if c['no']!='—']
            for c in cs:
                if c['no'].startswith('INV'): c['paid']=0.0; c['pays']=[]
            fifo=[b for b in pays if b['date']>='2026-02-01']
            q=[c for c in cs if c['no'].startswith('INV') and c['tot']>0]
            for b in fifo:
                a=b['amount']; bd=dt.date.fromisoformat(b['date'])
                for c in q:
                    if a<=0.005: break
                    need=round(c['tot']-c['paid'],2)
                    if need<=0.005: continue
                    x=min(need,a); c['paid']=round(c['paid']+x,2); c['pays'].append(f"{b['date']} {x:.2f} (FIFO z {b['amount']:.2f})"); a=round(a-x,2)
                if a>0.005: cs.append(dict(ent=ent,no='—',client=br,date=bd,frm='',to='',n=0,tot=0,paid=a,pays=[f"{b['date']} {a:.2f} přeplatek po FIFO"]))
        rows+=cs
today=dt.date(2026,12,7)
out=[]
for c in rows:
    diff=round(c['paid']-c['tot'],2)
    due=c['date']+dt.timedelta(days=30)
    if c['no']=='(2025)': st='ÚHRADA ZA 2025'
    elif c['no']=='—': st='PLATBA BEZ HROMADNÉ FAKTURY'
    elif abs(diff)<=0.05: st='ZAPLACENO'
    elif c['paid']==0 and today<=due+dt.timedelta(days=15): st='ČEKÁ – ve splatnosti'
    elif c['paid']==0: st='NEZAPLACENO'
    elif diff<0: st='ZAPLACENO MÉNĚ'
    else: st='ZAPLACENO VÍC'
    out.append({'Entita':c['ent'],'Broker':NAME.get(c['client'],c['client']),'Hromadná faktura':c['no'],'Datum':c['date'].isoformat(),'Období':f"{c['frm']}–{c['to']}" if c['frm'] else '',
        'Počet faktur':c['n'],'Částka hromadné (Renteon)':c['tot'],'Zaplaceno':round(c['paid'],2),'Rozdíl':diff,'Platby':'; '.join(c['pays']),'Stav':st})
json.dump(out,open(D+'brokers/collective2.json','w'),ensure_ascii=False,indent=0)
agg=defaultdict(lambda:[0.0,0.0])
for o in out:
    if o['Stav'] in ('NEZAPLACENO','ZAPLACENO MÉNĚ'): agg[(o['Entita'],o['Broker'])][0]+=-o['Rozdíl']
for o in out: print(o['Entita'],o['Broker'][:14],o['Hromadná faktura'],o['Datum'],o['Částka hromadné (Renteon)'],o['Zaplaceno'],o['Rozdíl'],o['Stav'],'|',o['Platby'][:70])
print({k:round(v[0],2) for k,v in agg.items()})
