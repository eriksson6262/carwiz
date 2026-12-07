import json,datetime as dt,glob,re,os
R=json.load(open('results.json')); M=json.load(open('brokers/missing_by_contract.json'))
RM=json.load(open('slips/rematch.json'))
I={}
for ent,f in (('CZ','slips/cz_index.json'),('SK','slips/sk_index.json')):
    if os.path.exists(f):
        for k,v in json.load(open(f)).items():
            for d in v['docs']: I.setdefault((ent,d),[]).append(k)
def txt(k): return '\n'.join(open(f,errors='ignore').read() for f in glob.glob(f'slips/ocr/{k}*.txt'))
def D(s): return dt.datetime.fromisoformat(str(s)[:19])
used=set()
for v in RM.values():
    for g in (v or {}).get('gp',[]): used.add(g['id'])
pool=[]
for i,g in enumerate(R['gp_unmatched']):
    if any(g['Stav'].startswith(p) for p in ('Zápočet','Testovací','Stržení a vrácení')): continue
    pool.append({'src':'GP','id':f'GP{i}','ent':'SK' if g['Merchant']=='7311240834' else 'CZ','dt':D(g['Datum']),'card':g['Karta'],'amt':g['Částka'],'cur':g['Měna'],'term':g['Terminál'] or g['Merchant']})
for i,c in enumerate(R['cg_rows']):
    if c.get('Doklad Renteon') or c['Stav'].startswith('Stržení a vrácení'): continue
    pool.append({'src':'CG','id':f'CG{i}','ent':'CZ','dt':D(c['Datum Comgate']),'card':None,'amt':c['Částka'],'cur':c['Měna'],'term':c['Terminál']})
out={}
for r in M:
    if RM.get(r['Doklad']): continue
    ks=I.get((r['Entita'],r['Doklad']),[])
    T='\n'.join(txt(k) for k in ks)
    best=None
    for g in pool:
        if g['id'] in used or g['ent']!=r['Entita'] or g['cur']!=r['Měna']: continue
        if abs(abs(g['amt'])-abs(r['Částka']))>0.10 or (g['amt']<0)!=(r['Částka']<0): continue
        dd=(g['dt']-D(r['Datum platby'])).days
        if abs(dd)>120: continue
        ev=[]
        if g['card'] and g['card'] in T: ev.append('karta '+g['card'])
        d1=g['dt'].strftime('%d/%m/%Y'); d2=g['dt'].strftime('%d.%m.%Y'); tm=g['dt'].strftime('%H:%M')
        if d1 in T or d2 in T: ev.append('datum')
        if tm in T: ev.append('čas '+tm)
        if g['term'] and g['term'] in T: ev.append('terminál')
        sc=len(ev)
        if ev and (best is None or sc>best[0]): best=(sc,g,ev)
    if best and best[0]>=2:
        used.add(best[1]['id']); g=best[1]
        out[r['Doklad']]={'how':'Dle ústřižku z terminálu (Renteon: jiné datum/karta)','gp':[{**g,'dt':g['dt'].strftime('%Y-%m-%d %H:%M')}],'diff':round(g['amt']-r['Částka'],2),'ev':best[2]}
    print(r['Doklad'],r['Částka'],len(ks),'->',(out[r['Doklad']]['gp'][0]['dt'],out[r['Doklad']]['gp'][0]['term'],out[r['Doklad']]['ev']) if r['Doklad'] in out else ('cand',best[1]['dt'],best[2]) if best else '-')
json.dump(out,open('slips/slipconfirm.json','w'),ensure_ascii=False,indent=1,default=str)
print(len(out))
