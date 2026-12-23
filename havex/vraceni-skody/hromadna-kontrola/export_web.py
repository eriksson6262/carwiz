import json,re
from PIL import Image
o=json.load(open('out2.json'));S='/home/claude/work/out/site/'
def model(s):
    s=s.strip()
    if re.match(r'^[A-Z0-9]{17}$',s): return 'model v protokolu neuveden'
    s=s.replace('ŠJKODA','ŠKODA').replace('ŠKODA','Škoda').replace('škoda','Škoda')
    s=re.sub(r'\b(KAROQ|FABIA|KAMIQ|karoq)\b',lambda m:m.group(1).capitalize(),s)
    s=re.sub(r'\s(NU7\w+|NW4\w+|NZ5\w+|PS7\w+|PJ3\w+|PV5\w+|KP1\w+).*$','',s)
    s=re.sub(r'\s1,5$','',s)
    return s if s.startswith(('Škoda','CUPRA')) else 'Škoda '+s
def pol(s):
    s=s.replace('Spoluúčast PU: ','').replace('- - ','- ').replace('JIné','Jiné').replace('zluta repkova','žlutá řepková')
    s=re.sub(r'\s+',' ',s);s=re.sub(r'^Interiér - Jiné - (Jiné|Komplet)\b','Interiér komplet',s);s=re.sub(r'^Interiér - Podlaha\+zavazadlový prostor - ','Kufr - ',s)
    return s[0].upper()+s[1:]
W,H=600,450;cars=[]
for c in o['cars']:
    tiles=[];its=[]
    for r in [r for r in o['rows'] if r['rz']==c['rz']]:
        f=r['foto'];f=[f[0],f[-1]] if len(f)>1 else f
        t=[]
        for x in f:
            if x not in tiles: tiles.append(x)
            t.append(tiles.index(x))
        its.append(dict(p=pol(r['pol']),pu=int(r['pol'].startswith('Spoluúčast PU')),kc=round(r['kc'],2),v=r['v'],b=r['b'],d=r['duvod'],f=t))
        r['p2']=its[-1]['p'];r['pu']=its[-1]['pu']
    if tiles:
        im=Image.new('RGB',(W*2,H*((len(tiles)+1)//2)),'white')
        for i,x in enumerate(tiles): im.paste(Image.open(x).convert('RGB').resize((W,H)),((i%2)*W,(i//2)*H))
        im.save(f"{S}img/{c['rz']}.jpg",quality=80)
    c['vuz2']=model(c['vuz'])
    cars.append(dict(rz=c['rz'],vuz=c['vuz2'],prot=c['prot'],dok=c['doklad'],ucet=round(c['ucet'],2),km=c['kmkc'],N=c['N'],S=c['S'],O=c['O'],X=c['X'],st=c['stav'],t=len(tiles),it=its))
json.dump(cars,open(S+'data.json','w'),ensure_ascii=False,separators=(',',':'))
json.dump(o,open('out3.json','w'),ensure_ascii=False)
print(sum(c['t'] for c in cars),len(cars),sorted(set(c['vuz'] for c in cars)))
