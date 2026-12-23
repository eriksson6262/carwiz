import json,re,unicodedata
from collections import OrderedDict
o=json.load(open('out.json'));idx=json.load(open('ph.json'))
K=OrderedDict()
for rz,n,fn,m in idx: K.setdefault(rz,OrderedDict()).setdefault(n,dict(m=m,f=[]))['f'].append(fn)
norm=lambda s:re.sub(r'[^a-z0-9 ]','',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode())
MANUAL={}
exec(open('/home/claude/work/scripts/manual_match.py').read())
bad=[]
used={}
for i,r in enumerate(o['rows']):
    r['i']=i;r['foto']=[]
    if r['v'] not in 'NS': continue
    k=K.get(r['rz'],{});p=norm(r['pol'].replace('Spoluúčast PU: ',''))
    if (r['rz'],r['pol'][:30]) in MANUAL:
        for n in MANUAL[(r['rz'],r['pol'][:30])]: r['foto']+=k[n]['f']
        continue
    best=None;bs=0
    for n,x in k.items():
        if (r['rz'],n) in used or x['m'].get('ak')=='AK': continue
        a=norm(x['m'].get('prvek','')) ;d=norm(x['m'].get('druh',''))[:7];c=norm(x['m'].get('cast',''))
        s=0
        if a and a in p and a not in('komplet','jine','akceptovatelnost'): s+=5
        if d and d in p: s+=2
        if a in('komplet','jine','akceptovatelnost') and c and c[:5] in p and d and d in p: s+=3
        if x['m'].get('zp') and norm(x['m']['zp'])[:6] in p: s+=1
        if s>bs: bs=s;best=n
    if best is not None and bs>=5: used[(r['rz'],best)]=1;r['foto']=k[best]['f']
    else: bad.append((r['rz'],r['pol'][:60],r['kc'],r['v']+r['b'],[(n,x['m'].get('prvek'),x['m'].get('druh'),x['m'].get('cast')) for n,x in k.items() if (r['rz'],n) not in used and x['m'].get('ak')!='AK']))
json.dump(o,open('out2.json','w'),ensure_ascii=False)
print(len(bad))
for b in bad: print(b)
