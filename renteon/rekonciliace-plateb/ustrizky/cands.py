import json,datetime as dt
R=json.load(open('results.json')); M=json.load(open('brokers/missing_by_contract.json'))
gu=R['gp_unmatched']; cg=[c for c in R['cg_rows'] if not c.get('Doklad Renteon')]
gall=R['gp_all_rows']
def D(s): return dt.datetime.fromisoformat(str(s)[:19])
out={}
for r in M:
    a=r['Částka']; d=D(r['Datum platby']); l4=r['Karta (posl. 4)']; ent=r['Entita']; cur=r['Měna']
    c=[]
    for g in gu:
        ge='SK' if g['Merchant']=='7311240834' else 'CZ'
        if ge!=ent: continue
        gd=D(g['Datum']); dd=(gd-d).days
        sc=[]
        if l4 and g['Karta']==l4: sc.append('karta')
        if g['Měna']==cur and abs(abs(g['Částka'])-abs(a))<=max(1,abs(a)*0.02): sc.append('částka')
        if 'karta' in sc or ('částka' in sc and abs(dd)<=45):
            c.append(f"GP {g['Datum'][:16]} T{g['Terminál']} *{g['Karta']} {g['Částka']} {g['Měna']} [{','.join(sc)}] {g['Stav'][:30]}")
    if ent=='CZ':
        for g in cg:
            gd=D(g['Datum Comgate']); dd=(gd-d).days
            if g['Měna']==cur and abs(abs(g['Částka'])-abs(a))<=max(1,abs(a)*0.02) and abs(dd)<=45:
                c.append(f"CG {g['Datum Comgate'][:16]} {g['Terminál']} {g['Částka']} {g['Měna']} {g['Stav'][:40]}")
    # také spárované GP se stejnou kartou (může být spárováno jinam)
    m=[f"GPm {g['Datum'][:16]} T{g['Terminál']} {g['Částka']} {g['Měna']}" for g in gall if l4 and g['Karta']==l4 and g['Spárováno s Renteonem']=='ano' and g['Entita']==ent and abs((D(g['Datum'])-d).days)<=60]
    out[r['Doklad']]={'r':f"{r['Doklad']} {r['Datum platby'][:16]} {a} {cur} *{l4} {r['Zapsal (Renteon)']} {r['Stav'][:20]}",'c':c,'m':m}
json.dump(out,open('slips/cands.json','w'),ensure_ascii=False,indent=0)
for k,v in out.items():
    print(v['r']); [print('   ',x) for x in v['c']]; [print('   ',x) for x in v['m'][:3]]
