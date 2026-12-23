import sys;sys.path.insert(0,'/home/claude/work/scripts')
import json,csv,re
from verdikty import V,MAN
D={d['rz']:d for d in json.load(open('data.json'))}
C={x['rz']:x for x in csv.DictReader(open('prehled.csv',encoding='utf-8-sig'),delimiter=';')}
NEP={'9H01179','9H06712','9H06693'}
rows=[];cars=[];err=0
cl=lambda s:re.sub(r'\s+',' ',s.replace('Exteriér - ','').replace('Karoserie - ','').replace('Karosérie - ','')).strip(' -')
for rz in sorted(set(D)|set(MAN)):
    if rz not in V: print('CHYBÍ',rz);err=1;continue
    v=V[rz]
    if rz in MAN:
        m=MAN[rz];it=m[6];spu=m[7];kmk=m[10];tot=m[5];meta=dict(vuz=m[0],km=m[1],prot=m[4],vrac=m[3]);PU=[]
        punames={'9H06011':['LZ Dveře - Deformace','Z Nárazník - Odření','PZ Dveře - Deformace'],'9H06072':['P Nárazník - Odření','Z Nárazník - Odření'],'9H06085':['Spoiler PN - Odření'],'9H06391':['P Nárazník - Deformace']}.get(rz,[])
    else:
        d=D[rz];it=[(cl(x),a) for x,a in d['A'] if a is not None];spu=round(d['havex_spu']/5000);tot=d['havex_total']
        kmk=tot-d['A_sum']-d['havex_spu'];meta=dict(vuz=d.get('vuz','').split(' TSI')[0],km=d.get('km'),prot=d['dat_protokolu'],vrac=d['vraceno']);punames=[cl(x) for x,_ in d['PU']]
    if len(v['A'])!=len(it): print('POČET A',rz,len(v['A']),len(it),[i[0][:25] for i in it]);err=1;continue
    if len(v['PU'])!=spu: print('POČET PU',rz,len(v['PU']),spu,punames);err=1;continue
    s=0;R=[]
    def add(n,vs,k):
        am=re.search(r'@(\d+)$',vs)
        if am: k=float(am.group(1));vs=vs[:am.start()]
        R.append(dict(rz=rz,pol=n,kc=k,v=vs[0],b=vs[2],duvod=vs[4:]));return k
    for (n,k),vs in zip(it,v['A']):
        if vs=='-': continue
        if vs=='SPLIT':
            s+=add('PZ Dveře - Znečištěné, čištění','O.F Ptačí trus na dveřích',350);s+=add('PZ Dveře - „případné“ rozleštění','N.P Leštění stejných dveří je v protokolu účtované ještě jednou samostatně',790);continue
        s+=add(n,vs,k)
    for i,vs in enumerate(v['PU']):
        n=punames[i] if len(punames)==spu else ' + '.join(punames) if spu==1 else {'9H01179':['Čelní sklo','Z a P nárazník'],'9H01008':['PP dveře a P nárazník','Čelní sklo'],'9H06025':['P Nárazník','Z Nárazník a víko kufru'],'9H06057':['PZ Dveře - Odření','LZ Dveře - Odření']}[rz][i]
        s+=add('Spoluúčast PU: '+n,vs,5000)
    for n,vs,k in v['extra']: s+=add(n,vs,k)
    inv=v['inv'];c=C.get(rz)
    dok=c['havex_doklad'] if c and '/' in c['havex_doklad'] else ''
    if inv is None: inv=float(c['havex_bez_dph']) if c else tot
    if rz=='8H85236': kmk=237
    diff=round(inv-kmk-s,2)
    if abs(diff)>2 : print('SOUČET',rz,'doklad',inv,'km',kmk,'položky',s,'rozdíl',diff)
    g=lambda t:sum(r['kc'] for r in R if r['v']==t)
    stav='nepodepsáno' if rz in NEP else 'podepsáno'
    zak=(c or {}).get('vlastnik') or {'9H06015':'Fabian','8H84178':'RX'}.get(rz,'')
    cars.append(dict(rz=rz,**meta,zak=zak,doklad=dok,ucet=inv,kmkc=round(kmk,2),N=g('N'),S=g('S'),O=g('O'),X=g('X'),stav=stav))
    rows+=R
json.dump(dict(rows=rows,cars=cars),open('out.json','w'),ensure_ascii=False,indent=1)
T=lambda k:sum(c[k] for c in cars)
print(len(cars),len(rows),'účet',T('ucet'),'km',T('kmkc'),'N',T('N'),'S',T('S'),'O',T('O'),'X',T('X'))
for st in('nepodepsáno','podepsáno'):
    q=[c for c in cars if c['stav']==st];print(st,len(q),sum(c['N'] for c in q),sum(c['S'] for c in q))
for z in('RX','Fabian'):
    q=[c for c in cars if c['zak']==z];print(z,len(q),sum(c['N'] for c in q),sum(c['S'] for c in q))
from collections import Counter
print({(v,b):(len([r for r in rows if r['v']==v and r['b']==b]),sum(r['kc'] for r in rows if r['v']==v and r['b']==b)) for v in 'NS' for b in 'MFPC'})
print('kryt motoru',len([r for r in rows if 'stejný kryt' in r['duvod']]),[r['rz'] for r in rows if 'stejný kryt' in r['duvod']])
for c in sorted(cars,key=lambda c:-c['N'])[:14]: print(c['rz'],c['zak'],c['N'],c['S'],c['doklad'])
