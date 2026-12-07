import json,datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.utils import get_column_letter
D='/home/claude/recon/'
F='Arial'; BASE=Font(name=F,size=10); B=Font(name=F,size=10,bold=True); H1=Font(name=F,size=14,bold=True); H2=Font(name=F,size=11,bold=True)
HF=PatternFill('solid',fgColor='1F3864'); HFont=Font(name=F,size=10,bold=True,color='FFFFFF')
FILL={'R':PatternFill('solid',fgColor='F8CBAD'),'A':PatternFill('solid',fgColor='FFE699'),'G':PatternFill('solid',fgColor='C6EFCE'),'X':PatternFill('solid',fgColor='EDEDED')}
def cls(s):
    s=str(s or '')
    if s.startswith(('NEZAPLAC','ZAPLACENO MÉNĚ','CHYBÍ','NEVYFAKT','PO TERMÍNU','ZKRÁC','BUDE STRŽ')): return 'R'
    if s.startswith(('ČEKÁ','PROVĚŘIT','ZAPLACENO VÍC','STRŽENO','RABAT')): return 'A'
    if s.startswith(('ZAPLACENO','BEZ DOPADU','ÚHRADA')): return 'G'
    return None
wb=Workbook(); ws0=wb.active; ws0.title='Souhrn'
def table(name,rows,cols,widths={},money=()):
    ws=wb.create_sheet(name)
    for j,c in enumerate(cols,1):
        x=ws.cell(row=1,column=j,value=c); x.font=HFont; x.fill=HF; x.alignment=Alignment(wrap_text=True,vertical='center')
    for i,r in enumerate(rows,2):
        k=cls(r.get('Stav'))
        for j,c in enumerate(cols,1):
            x=ws.cell(row=i,column=j,value=r.get(c)); x.font=BASE
            if c in money: x.number_format='#,##0.00;-#,##0.00;"-"'
            if c=='Stav' and k: x.fill=FILL[k]
    for j,c in enumerate(cols,1): ws.column_dimensions[get_column_letter(j)].width=widths.get(c,14)
    ws.freeze_panes='A2'; ws.auto_filter.ref=f"A1:{get_column_letter(len(cols))}{max(2,len(rows)+1)}"
    return ws
# --- data
CO=[r for r in json.load(open(D+'brokers/collective2.json')) if r['Hromadná faktura'] not in ('INV/26/1','INV/26/2','INV/26/5','INV/26/6','INV/26/7') or r['Částka hromadné (Renteon)']>0]
CO=[r for r in CO if not (r['Částka hromadné (Renteon)']==0 and r['Hromadná faktura'].startswith('INV'))]
NOTE={('CZ','CarTrawler'):'CarTrawler platí podle vlastních remittance – přiřazeno postupně (FIFO). Chybí 1 783,95 € = zbytek CTR 5_26 (schváleno 9.6. na 2 251,82 €, celá částka nikdy nepřišla). Urgovat s remittance CTR 5_26.',
 ('CZ','Booking.com (Rentalcars)'):'Booking krátí jednotlivé rezervace (jiná kategorie/délka, duplicity, doúčtování) – rozpis na listu „Booking – rozpory“. RC 8/26: strženo 14 230,81 € REB25 = rabat za 2025 (smluvní, není dluh).',
 ('CZ','Enjoy Travel'):'INV/26/42 (červenec 210,44 €) nezaplacena – urgovat.',('CZ','BSP Auto (Voyage Reduc)'):'INV/26/54 (září 169,10 €) nezaplacena – urgovat.',
 ('CZ','Auto Europe'):'Auto Europe krátí každou hromadnou o ~5 % („discrepancies and adjustments“). Rozporovat, nebo brát jako jejich provizi.',('SK','Auto Europe'):'Krácení ~5 % jako CZ.',
 ('SK','CarTrawler'):'Chybí 65,09 € = chargeback 26-001-567 (klient vzal peníze přes banku) + 37,29 € 26-001-511 (CarTrawler tvrdí zaplaceno).',
 ('CZ','Discover Car Hire'):'INV/26/56 zaplacena o 18,68 € méně (4 870,68 z 4 889,36).',('CZ','Ofran'):'Ofran zaokrouhluje platby na celá eura; INV/26/68 −6,70 €.'}
for r in CO: r['Pozn.']=NOTE.get((r['Entita'],r['Broker']),'') if r['Stav'] in ('NEZAPLACENO','ZAPLACENO MÉNĚ') else ''
NI=json.load(open(D+'brokers/notincoll.json'))
order={'CHYBÍ':0,'BEZ':1,'ČEK':2}
NI.sort(key=lambda r:(order.get(r['Stav'][:5].split()[0][:5] if False else r['Stav'][:3],3) if False else (0 if r['Stav'].startswith('CHYBÍ') else 1 if r['Stav'].startswith('BEZ') else 2),r['Entita'],r['Broker (partner)']))
UB=json.load(open(D+'brokers/unbilled.json'))
for r in UB:
    t=r['Typ']; r['Stav']='VYFAKTUROVÁNO – NEZAPLACENO (chargeback, dobropis)' if r['Pozn.'] else ('NEVYFAKTUROVÁNO – pokuta (výzva klientovi / DC Group?)' if t=='pokuta' else 'NEVYFAKTUROVÁNO – '+t)
UB.sort(key=lambda r:(r['Entita'],r['Typ']!='pokuta',-r['Nevyfakturováno']))
BI=json.load(open(D+'brokers/broker_items.json'))['items']
BK=[r for r in BI if r['Broker']=='Booking.com' and not r['Stav'].startswith(('ČEKÁ','PŘEPLAC'))]
for r in BK:
    if r['Stav'].startswith('NEZAPLACENO – doúčt'): r['Stav']='ZKRÁCENO – doúčtování (Booking platí 1 fakturu na rezervaci)'
    elif r['Stav'].startswith('NEZAPLACENO – rekl'): r['Stav']='ZKRÁCENO – odmítnuto celé (nad tolerancí) → rozporovat'
OPEN=[]
for ent in ['cz','sk']:
    for b in json.load(open(D+f'data/rnt_contracts_{ent}_2026.json')):
        if b['IsClosed']: continue
        e=b['DateEstimatedIn']; ed=dt.date(int(e[6:10]),int(e[3:5]),int(e[0:2]))
        if (dt.date(2026,12,7)-ed).days>=3:
            OPEN.append({'Entita':ent.upper(),'Rezervace':b['Number'],'Broker / zdroj':b['AgencyName'] or 'přímý klient','Výdej':b['DateOut'][:10],'Plánované vrácení':e[:10],'Dní po termínu':(dt.date(2026,12,7)-ed).days,'Smlouva celkem':b['Total'],'Uhrazeno':b['TotalPaid'],'Měna':b['CurrencyCode'],'Stav':'PO TERMÍNU – smlouva neuzavřena'})
OPEN.sort(key=lambda r:-r['Dní po termínu'])
# --- sheets
c1=['Entita','Broker','Hromadná faktura','Datum','Období','Počet faktur','Částka hromadné (Renteon)','Zaplaceno','Rozdíl','Platby','Stav','Pozn.']
ws1=table('Hromadne faktury x platby',CO,c1,{'Broker':24,'Hromadná faktura':14,'Období':22,'Platby':48,'Stav':22,'Pozn.':70},('Částka hromadné (Renteon)','Zaplaceno','Rozdíl'))
c2=['Entita','Broker (partner)','Faktura vystavena na','Rezervace','Doklady','Datum dokladu','Vrácení vozu','Smlouva uzavřena','Částka','Stav','Co udělat']
table('Chybi v hromadne',NI,c2,{'Broker (partner)':26,'Faktura vystavena na':26,'Doklady':44,'Stav':44,'Co udělat':80},('Částka',))
c3=['Entita','Broker','Období','Rezervace brokera','Náš doklad','Rezervace','Fakturováno','Zaplaceno','Nezaplaceno','Důvod (broker)','Stav','Co dělat']
table('Booking - rozpory',BK,c3,{'Období':22,'Náš doklad':40,'Důvod (broker)':40,'Stav':40,'Co dělat':70},('Fakturováno','Zaplaceno','Nezaplaceno'))
c4=['Entita','Broker / zdroj','Rezervace','Měna','Výdej','Vrácení','Smlouva celkem','Uhrazeno/vyfakturováno','Nevyfakturováno','Typ','Nevyfakturované položky','Vystavené doklady','Stav','Pozn.']
table('Nevyfakturovano na smlouvach',UB,c4,{'Broker / zdroj':24,'Nevyfakturované položky':80,'Vystavené doklady':50,'Stav':44,'Pozn.':40},('Smlouva celkem','Uhrazeno/vyfakturováno','Nevyfakturováno'))
c5=['Entita','Rezervace','Broker / zdroj','Výdej','Plánované vrácení','Dní po termínu','Smlouva celkem','Uhrazeno','Měna','Stav']
table('Otevrene smlouvy po terminu',OPEN,c5,{'Broker / zdroj':28,'Stav':32},('Smlouva celkem','Uhrazeno'))
# --- Souhrn
ws=ws0; ws['A1']='Brokeři 2026 – nevyfakturované a nezaplacené (CZ + SK)'; ws['A1'].font=H1
ws['A2']='Stav k 7. 12. 2026. Zdroje: Renteon – hromadné faktury, jednotlivé faktury a smlouvy; banka Fio/ČS (platby brokerů do 30. 11.). Částky v EUR.'; ws['A2'].font=Font(name=F,size=9,italic=True)
hdr=['Entita','Broker','Hromadné faktury 2026','Zaplaceno','Nezaplaceno po splatnosti','Ve splatnosti','Chybí v hromadné (dofakturovat)','Co udělat']
r0=4
for j,h in enumerate(hdr,1):
    x=ws.cell(row=r0,column=j,value=h); x.font=HFont; x.fill=HF; x.alignment=Alignment(wrap_text=True,vertical='center')
keys=sorted({(r['Entita'],r['Broker']) for r in CO if r['Hromadná faktura'].startswith('INV')},key=lambda k:(k[0],k[1]))
NB={'ECONOMY CAR RENTALS':'Economy Car Rentals / Zest','Gesmarket Internet para Vender S.L.':'DoYouSpain (Gesmarket)','AUTO EUROPE':'Auto Europe','Travel Drive GmbH':'Travel Drive'}
for e,b in [('CZ','Travel Drive'),('SK','Travel Drive'),('SK','DoYouSpain (Gesmarket)')]:
    if (e,b) not in keys: keys.append((e,b))
for r in NI: r['_br']=NB.get(r['Broker (partner)'],r['Broker (partner)'])
ws_ni='Chybi v hromadne'; ws_co="'Hromadne faktury x platby'"
ACT={('CZ','Travel Drive'):'Žádná hromadná faktura s Travel Drive neexistuje – založit (listopad 205,94 €).',('SK','Travel Drive'):'Žádná hromadná faktura – založit (listopad 155,35 €).',
     ('SK','DoYouSpain (Gesmarket)'):'001/26/253 (160 €, duben) vystavena na klienta místo na Gesmarket – vystavit znovu na DoYouSpain.',
     ('CZ','Economy Car Rentals / Zest'):'PRG/26/2252 (268,59 €, červenec) vystavena na klienta místo na Zest – vystavit na Zest.'}
for i,(e,b) in enumerate(keys, r0+1):
    ws.cell(row=i,column=1,value=e); ws.cell(row=i,column=2,value=b)
    rng=f"{ws_co}!$A:$A,\"{e}\",{ws_co}!$B:$B,\"{b}\""
    ws.cell(row=i,column=3,value=f'=SUMIFS({ws_co}!$G:$G,{rng},{ws_co}!$C:$C,"INV*")')
    ws.cell(row=i,column=4,value=f'=SUMIFS({ws_co}!$H:$H,{rng},{ws_co}!$C:$C,"INV*")')
    ws.cell(row=i,column=5,value=f'=-SUMIFS({ws_co}!$I:$I,{rng},{ws_co}!$K:$K,"NEZAPLACENO")-SUMIFS({ws_co}!$I:$I,{rng},{ws_co}!$K:$K,"ZAPLACENO MÉNĚ")')
    ws.cell(row=i,column=6,value=f'=-SUMIFS({ws_co}!$I:$I,{rng},{ws_co}!$K:$K,"ČEKÁ*")')
    amt=round(sum(r['Částka'] for r in NI if r['Entita']==e and r['_br']==b and r['Stav'].startswith('CHYBÍ')),2)
    c=ws.cell(row=i,column=7,value=amt or None)
    if amt: c.comment=None
    ws.cell(row=i,column=8,value=ACT.get((e,b)) or NOTE.get((e,b),''))
    for j in range(1,9):
        x=ws.cell(row=i,column=j); x.font=BASE
        if 3<=j<=7: x.number_format='#,##0.00;-#,##0.00;"-"'
        if j==8: x.alignment=Alignment(wrap_text=True,vertical='top')
last=r0+len(keys); t=last+1
ws.cell(row=t,column=2,value='CELKEM').font=B
for j in range(3,8):
    L=get_column_letter(j); x=ws.cell(row=t,column=j,value=f'=SUM({L}{r0+1}:{L}{last})'); x.font=B; x.number_format='#,##0.00;-#,##0.00;"-"'
for j,w in enumerate([8,28,16,14,16,14,18,90],1): ws.column_dimensions[get_column_letter(j)].width=w
r=t+2
ws.cell(row=r,column=1,value='Hlavní zjištění').font=H2; r+=1
cz=lambda v: f'{v:,.2f}'.replace(',',' ').replace('.',',')
ubp=round(sum(x['Nevyfakturováno'] for x in UB if x['Typ']=='pokuta' and x['Měna']=='EUR'),2)
ube=round(sum(x['Nevyfakturováno'] for x in UB if x['Typ']!='pokuta' and not x['Pozn.'] and x['Měna']=='EUR'),2)
F_=[('R','Po splatnosti brokeři dluží cca 2 800 € – největší je CarTrawler CZ 1 783,95 € (zbytek remittance CTR 5_26). Dál Booking krácení 465,68 €, Enjoy 210,44 € (červenec), BSP CZ 169,10 € (září), Auto Europe −5 % (99,65 €), CarTrawler SK chargeback 65,09 €, Discover 18,68 €.'),
    ('R','Nevyfakturováno brokerům: 6 faktur v Renteonu není v žádné hromadné faktuře – Zest 268,59 € a DoYouSpain 160 € (vystaveno na klienta místo na brokera), Travel Drive CZ+SK 361,29 € (s Travel Drive neexistuje hromadná faktura vůbec), Auto Europe 30 €. Viz list „Chybí v hromadné“.'),
    ('A','Discover CZ: rozdíl −2 356 € z předchozí verze byl dán měsíčním porovnáním. Podle hromadných faktur z Renteonu Discover zaplatil vše až na 18,68 €. PRG/26/3772 (1 661,31 €) patří k dlouhodobé smlouvě 26-PRG-2722 (vrácení 6. 1. 2027) – do hromadné půjde po vrácení.'),
    ('R',f'Nevyfakturováno na smlouvách: {len(UB)} uzavřených smluv má v Renteonu vyšší cenu, než kolik bylo vyfakturováno/uhrazeno. Většina jsou pokuty přidané do smlouvy ({sum(1 for x in UB if x["Typ"]=="pokuta")} smluv, {cz(ubp)} € + CZK) – faktura vzniká až po zaplacení klientem, ověřit, že jsou ve vymáhání (DC Group). Ostatní (škody, palivo, prodloužení, km) {cz(ube)} € – doúčtovat. 3 smlouvy jsou chargebacky s dobropisem (odkaz k úhradě poslán). List „Nevyfakturováno na smlouvách“.'),
    ('R',f'Neuzavřené smlouvy po termínu vrácení: {len(OPEN)} – nejstarší 25-001-644 (SK, vrácení 10. 9.) a 26-PRG-1797 (20. 9.). Do uzavření nejdou do hromadné faktury ani do doúčtování.'),
    ('A','Ve splatnosti (hromadné za říjen a listopad, platby přijdou v prosinci/lednu) – nesčítat jako dluh: sloupec F.')]
for k,txt in F_:
    c0=ws.cell(row=r,column=1,value={'R':'PROBLÉM','A':'POZOR','G':'OK'}[k]); c0.fill=FILL[k]; c0.font=B
    c=ws.cell(row=r,column=2,value=txt); c.font=BASE; c.alignment=Alignment(wrap_text=True,vertical='top'); ws.merge_cells(start_row=r,start_column=2,end_row=r,end_column=8)
    ws.row_dimensions[r].height=15*max(2,len(txt)//150+1); r+=1
r+=1; ws.cell(row=r,column=1,value='Legenda barev ve sloupci Stav: červená = řešit (nezaplaceno / chybí), žlutá = čeká nebo ověřit, zelená = v pořádku.').font=Font(name=F,size=9,italic=True)
ws.freeze_panes='A5'
out=D+'out/Brokeri_nevyfakturovano_nezaplaceno_2026.xlsx'; wb.save(out); print(out)
