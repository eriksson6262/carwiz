# Příloha pro HAVEX: jen položky v limitu a neprokázané. Bez údajů o zákaznících RX Auto a bez uznaných položek.
import json,re,collections
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.utils import get_column_letter as L
from PIL import Image,ImageDraw,ImageFont
W='/home/claude/work/vraceni/';O='/mnt/user-data/outputs/havex/'
d=json.load(open(W+'out4.json'));R=d['rows'];C={c['rz']:c for c in d['cars']}
def typ(r):
    p=(r['pol']+' '+r['p2']).lower()
    if r['pol']=='Spoluúčast vyšší než oprava': return 'Rozdíl spoluúčasti a ceny opravy'
    if r['pu']or r['pol'].startswith('Spoluúčast PU'): return 'Spoluúčast na pojistné události'
    if re.search('deform|pdr|vyrovn',p): return 'Důlky (PDR)'
    if 'disk' in p: return 'Disky'
    if re.search('tepov|zneči|čišt|vysát|koberec|interiér - jiné',p) : return 'Čištění a tepování'
    if 'rozleš' in p or 'lešt' in p: return 'Leštění škrábanců'
    return 'Retuš, ošetření plastů a ostatní'
VN={'N':'V limitu','S':'Neprokázané'};BN={'M':'změřeno na fotce HAVEX','F':'z fotky HAVEX','P':'text katalogu / protokolu','C':'chybí průkazná fotka'}
for v in 'NS':
    a=collections.defaultdict(lambda:[0,0])
    for r in R:
        if r['v']==v:a[typ(r)][0]+=1;a[typ(r)][1]+=r['kc']
    print(v,sorted(((k,*x) for k,x in a.items()),key=lambda x:-x[2]))
print('PU',sum(1 for r in R if typ(r).startswith('Spoluúčast')),sum(r['kc'] for r in R if typ(r).startswith(('Spoluúčast','Rozdíl'))))
print('C',[(r['rz'],r['pol'],r['kc'],r['duvod']) for r in R if r['v']=='S' and r['b']=='C'])
bad=[(r['rz'],r['duvod']) for r in R if r['v'] in 'NS' and re.search('Pozor|přeměř|Fabi|Fábi|zákazn|klient|nájem|FA 2|RX ',r['duvod']+r['pol'])];print('KONTROLA TEXTŮ',bad)
F='Arial';wb=Workbook();hf=PatternFill('solid',fgColor='1F4E5F');th=Side(style='thin',color='C9D3D8');K='#,##0.00'
def head(ws,r,h,w):
    for i,(x,y) in enumerate(zip(h,w),1):
        c=ws.cell(r,i,x);c.font=Font(name=F,bold=True,color='FFFFFF',size=10);c.fill=hf;c.alignment=Alignment(wrap_text=True,vertical='center');ws.column_dimensions[L(i)].width=y
def put(ws,r,vals,fmt={},b=False):
    for i,x in enumerate(vals,1):
        c=ws.cell(r,i,x);c.font=Font(name=F,size=10,bold=b);c.alignment=Alignment(vertical='top',wrap_text=True);c.border=Border(bottom=th)
        if i in fmt:c.number_format=fmt[i]
s=wb.active;s.title='Souhrn';v=wb.create_sheet('Vozidla');p=wb.create_sheet('Položky')
head(p,1,['RZ','Vozidlo','Doklad HAVEX','Položka','Druh','Účtováno bez DPH','Posouzení','Podklad','Důvod'],[11,30,14,46,24,14,14,22,64])
r=2
for x in [x for x in R if x['v'] in 'NS']:
    c=C[x['rz']];put(p,r,[x['rz'],c['vuz2'],c['doklad'] or 'podle protokolu',re.sub(r'\s+',' ',x['pol']),typ(x),x['kc'],VN[x['v']],BN[x['b']],x['duvod']],{6:K});r+=1
pe=r-1;p.freeze_panes='B2';p.auto_filter.ref=f'A1:I{pe}'
head(v,1,['RZ','Vozidlo','Vráceno','Protokol','Účtováno bez DPH a bez nadlimitních km','V limitu','Neprokázané'],[11,32,13,13,20,15,15])
r=2
g=lambda t:datetime.strptime(re.sub(r'\s','',t),'%d.%m.%Y') if t and re.search(r'\d',t) else ''
for z,c in sorted(C.items()):
    put(v,r,[z,c['vuz2'],g(c['vrac']),g(c['prot']),round(c['ucet']-c['kmkc'],2),f"=SUMIFS('Položky'!$F$2:$F${pe},'Položky'!$A$2:$A${pe},A{r},'Položky'!$G$2:$G${pe},\"V limitu\")",f"=SUMIFS('Položky'!$F$2:$F${pe},'Položky'!$A$2:$A${pe},A{r},'Položky'!$G$2:$G${pe},\"Neprokázané\")"],{3:'d.m.yyyy',4:'d.m.yyyy',5:K,6:K,7:K});r+=1
ve=r-1;put(v,r,['Celkem','','','']+[f'=SUM({k}2:{k}{ve})' for k in 'EFG'],{5:K,6:K,7:K},True);v.freeze_panes='B2';v.auto_filter.ref=f'A1:G{ve}'
for k,w in zip('ABCD',(34,18,11,72)): s.column_dimensions[k].width=w
s['A1']='Vyúčtování vrácených vozidel HAVEX Mobility: rozporované položky';s['A1'].font=Font(name=F,size=14,bold=True)
s['A2']='RX Auto, s.r.o. Protokoly od 24. 9. do 22. 12. 2026. Částky v Kč bez DPH. Stav k 28. 12. 2026.';s['A2'].font=Font(name=F,size=10)
head(s,4,['Posouzení','Částka','Položek','Význam'],[34,18,11,72])
for i,(a,t) in enumerate([('V limitu','podle katalogu opotřebení DEKRA jde o přípustné opotřebení, nebo o zjevnou chybu v účtu'),('Neprokázané','z protokolu nejde ověřit, že poškození limit překračuje: chybí změření nebo průkazná fotka')],5):
    put(s,i,[a,f"=SUMIFS('Položky'!$F$2:$F${pe},'Položky'!$G$2:$G${pe},A{i})",f"=COUNTIF('Položky'!$G$2:$G${pe},A{i})",t],{2:K})
put(s,7,['Celkem rozporováno','=SUM(B5:B6)','=SUM(C5:C6)',''],{2:K},True)
put(s,8,['Účtováno celkem bez nadlimitních km',f'=Vozidla!E{ve+1}',f'=COUNTA(Vozidla!A2:A{ve})','třetí sloupec = počet vozidel'],{2:K})
for ws in wb:
    ws.sheet_view.showGridLines=False;ws.page_setup.orientation='landscape';ws.page_setup.paperSize=9;ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0;ws.sheet_properties.pageSetUpPr.fitToPage=True
p.print_title_rows=v.print_title_rows='1:1'
wb.save(O+'Priloha_rozporovane_polozky_HAVEX.xlsx')
# koláž důkazů
ft=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',26)
im=Image.new('RGB',(1640,1340),'white');dr=ImageDraw.Draw(im)
for i,(f,t) in enumerate([('8H84702_14','8H84702: důlek pod 25 mm, účtováno 5 000 Kč'),('9H06036_05','9H06036: důlek pod 25 mm, účtováno 5 000 Kč'),('8H85167_09','8H85167: důlek pod 25 mm, účtováno 4 200 Kč'),('9H06015_08','9H06015: bod asi 4 mm, účtováno 5 000 Kč')]):
    a=Image.open(W+'ph/'+f+'.jpg').convert('RGB').resize((800,600));x=i%2*840;y=i//2*680
    im.paste(a,(x,y+50));dr.text((x,y+8),t,fill='#1F4E5F',font=ft)
im.save(O+'fotky_meridlo_v2.jpg',quality=86)
