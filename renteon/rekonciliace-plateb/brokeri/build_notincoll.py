"""Faktury brokerům (TA/BT/PD) z Renteonu 2026, které nejsou v žádné hromadné faktuře."""
import json,datetime as dt
from collections import defaultdict
D='/home/claude/recon/'
pd=lambda s: dt.date(int(s[6:10]),int(s[3:5]),int(s[0:2])) if s else None
NOTE={'PRG/26/2252':'Partner ECONOMY CAR RENTALS (Zest), ale faktura vystavena na koncového klienta → nebyla v hromadné pro Zest. Vystavit na Economy Car Rentals / Zest a zahrnout do hromadné.',
 '001/26/253':'Partner Gesmarket (DoYouSpain), faktura vystavena na koncového klienta (BT) → DoYouSpain ji nikdy nedostal. Vystavit na Gesmarket Internet para Vender S.L.',
 'PRG/26/3325':'Partner AUTO EUROPE, faktura TA na firmu klienta – ověřit, kdo 30 € platí (není v hromadné pro Auto Europe).',
 'PRG/26/4507':'Partner Booking, faktura TA 12 € na firmu klienta – doúčtování, Booking platí jen 1 fakturu na rezervaci → doúčtovat klientovi.',
 'PRG/26/4406':'Partner Booking, 24,01 € zaplaceno klientem přes Stripe 6.11. – v Renteonu chybně TA. Bez dopadu.',
 'OSR/26/679':'Doúčtování k Booking rezervaci – zaplaceno kartou Comgate, v Renteonu chybně TA. Bez dopadu.',
 'PRG/26/858':'Dobropis Ofran −89,83 – Ofran ho zohlednil v platbě 17.6. (467 €). Bez dopadu.',
 'PRG/26/1411':'Dobropisy CarTrawler (26-PRG-1048) – mimo hromadnou, CarTrawler fakturu nezaplatil. Bez dopadu.',
 'PRG/26/1490':'Dobropis CarTrawler 26-PRG-448 – duplicitní řádek, oprávněně nezaplaceno. Bez dopadu.'}
DIRECT={'Web',None,'None'}
out=[]
for ent in ['cz','sk']:
    C=json.load(open(D+f'data/rnt_collective_{ent}.json')); P=json.load(open(D+f'data/payments_{ent}_merged.json'))
    K={b['Number']:b for b in json.load(open(D+f'data/rnt_contracts_{ent}_2026.json'))}
    last_to=max(pd(c['to'][:10]) for c in C)
    inc={i['fd'] for c in C for i in c['items']}
    br=[p for p in P if p['PaymentTypeCode'] in ('BT','TA','PD') and p['PaymentDate']>='2026' and p['FinanceDocumentId'] not in inc and p['Client']!='Carwiz International']
    g=defaultdict(list)
    for p in br: g[p['BookingNumber']].append(p)
    for bn,ps in g.items():
        s=round(sum(p['Amount'] for p in ps),2)
        if abs(s)<0.02: continue
        ps=[p for p in ps if abs(p['Amount'])>0]; p0=ps[-1]
        if p0['Partner'] in DIRECT and p0['Client'] not in ('Travel Drive GmbH',): continue   # přímí klienti – řeší list Přímé převody
        k=K.get(bn,{}); din=pd((k.get('DateIn') or '')[:10]); closed=k.get('IsClosed')
        nos=[p['FinanceDocumentNumber'] for p in ps]
        note=next((NOTE[n] for n in nos if n in NOTE),'')
        if note and ('Bez dopadu' in note): st='BEZ DOPADU'
        elif note: st='CHYBÍ V HROMADNÉ – opravit'
        elif not closed: st='ČEKÁ – smlouva ještě otevřená (půjde do hromadné po vrácení)'
        elif din and din>last_to: st='ČEKÁ – vráceno po '+last_to.strftime('%d.%m.')+' (prosincová hromadná)'
        else: st='CHYBÍ V HROMADNÉ – dofakturovat brokerovi'
        if st.startswith('CHYBÍ') and not note and p0['Client']=='Travel Drive GmbH': note='S Travel Drive zatím neexistuje žádná hromadná faktura – založit hromadnou (CZ i SK).'
        out.append({'Entita':ent.upper(),'Broker (partner)':p0['Partner'] or p0['Client'],'Faktura vystavena na':p0['Client'],'Rezervace':bn,'Doklady':', '.join(f"{p['FinanceDocumentNumber']} {p['PaymentTypeCode']} {p['Amount']}" for p in ps),
            'Datum dokladu':p0['PaymentDate'][:10],'Vrácení vozu':din.isoformat() if din else '','Smlouva uzavřena':'ano' if closed else 'ne','Částka':s,'Stav':st,'Co udělat':note})
json.dump(out,open(D+'brokers/notincoll.json','w'),ensure_ascii=False,indent=0)
from collections import Counter
print(Counter(o['Stav'] for o in out))
for o in out:
    if o['Stav'].startswith('CHYBÍ') or o['Stav']=='BEZ DOPADU': print(o['Entita'],o['Broker (partner)'][:20],o['Rezervace'],o['Doklady'],o['Vrácení vozu'],o['Částka'],o['Stav'][:30])
