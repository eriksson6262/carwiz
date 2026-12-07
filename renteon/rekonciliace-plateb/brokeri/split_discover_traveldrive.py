import openpyxl,json,copy,datetime as dt
from openpyxl.worksheet.table import Table
D='/home/claude/recon/'
def fmt(s): # '25.11.2026. 18:00' already in Renteon format
    return s
def load(ent):
    P=json.load(open(D+f'data/payments_{ent}_merged.json')); K={b['Number']:b for b in json.load(open(D+f'data/rnt_contracts_{ent}_2026.json'))}
    return {p['FinanceDocumentNumber']:p for p in P},K
def extra_row(ent,docno):
    P,K=load(ent); p=P[docno]; b=K[p['BookingNumber']]
    ct=dt.datetime.fromisoformat(p['CreationTime'][:19]).strftime('%d.%m.%Y. %H:%M')
    return [docno,b['VoucherNumber'],b['Number'],ct,b['DateOut'],b['DateIn'],p['Amount'],'EUR']
def build(src,out,title,header3,rows,party):
    wb=openpyxl.load_workbook(src); ws=wb.active; ws.title=title
    ws['A3']=header3
    for cell,v in zip(['A5','A6','A7'],party): ws[cell]=v
    tmpl=[copy.copy(ws.cell(row=13,column=j)._style) for j in range(1,9)]
    for r in range(13,ws.max_row+1):
        for j in range(1,9): ws.cell(row=r,column=j).value=None
    for i,row in enumerate(rows,13):
        for j,v in enumerate(row,1):
            c=ws.cell(row=i,column=j,value=v); c._style=copy.copy(tmpl[j-1])
    tot=13+len(rows)
    for j in range(1,9): ws.cell(row=tot,column=j,value='' if j!=7 else '=SUBTOTAL(109,Table1[Total])')._style=copy.copy(tmpl[j-1])
    ws.cell(row=tot,column=7).number_format=ws.cell(row=13,column=7).number_format
    t=ws.tables['Table1']; t.ref=f'A12:H{tot}'
    if t.autoFilter: t.autoFilter.ref=f'A12:H{tot}'
    for r in range(tot+1,ws.max_row+1):
        for j in range(1,9): ws.cell(row=r,column=j).value=None
    wb.save(out); return sum(r[6] for r in rows)
DCH=['Discover Car Hire, JSC','K.Ulmana gatve 2, LV-1004, Riga, Latvia','LV40103690968']
TD=['Travel Drive GmbH','Grafenauweg 8, 6300 Zug, Switzerland','CHE-132.261.137']
# Hromadka = jen najmy uzavrene do konce mesice a zahrnute v puvodnim vyuctovani.
# Co prepadlo (uzavreno v 11, ale neni v listopadove hromadce) jde do dalsiho obdobi (12/26) – automaticky ukol.
# Puvodni faktury na Discover byly stornovany a znovu vystaveny na Travel Drive 07.12.2026 (nova cisla nize).
SPLIT={'cz':{'TD':['26-PRG-3184','26-PRG-3196','26-PRG-3236'],'extra':[]},
       'sk':{'TD':['26-001-1240','26-001-1251','26-001-1264'],'extra':[]}}
REISSUE={'26-PRG-3196':('PRG/26/4677','07.12.2026. 21:19'),'26-PRG-3236':('PRG/26/4679','07.12.2026. 21:22'),'26-PRG-3184':('PRG/26/4681','07.12.2026. 21:23'),
         '26-001-1240':('001/26/1390','07.12.2026. 21:27'),'26-001-1251':('001/26/1392','07.12.2026. 21:28'),'26-001-1264':('001/26/1394','07.12.2026. 21:29')}
res={}
for ent,inv,tdinv in [('cz','INV 26 74','INV 26 79'),('sk','INV 26 34','INV 26 36')]:
    wb=openpyxl.load_workbook(f'orig_{ent}.xlsx'); ws=wb.active
    rows=[[c.value for c in r[:8]] for r in ws.iter_rows(min_row=13) if r[0].value]
    dch=[r for r in rows if r[2] not in SPLIT[ent]['TD']]; td=[r for r in rows if r[2] in SPLIT[ent]['TD']]+[extra_row(ent,d) for d in SPLIT[ent]['extra']]
    for r in td:
        if r[2] in REISSUE: r[0],r[3]=REISSUE[r[2]]
    td.sort(key=lambda r:r[5] or '')
    E='CZ' if ent=='cz' else 'SK'
    a=build(f'orig_{ent}.xlsx',f'out/DSC_{E}_{inv.replace(" ","-")}-11-26_DCH.xlsx',f'Collective invoices {inv}','Issue date: 01.12.2026. (revised 07.12.2026.)',dch,DCH)
    b=build(f'orig_{ent}.xlsx',f'out/TD_{E}_{tdinv.replace(" ","-")}-11-26.xlsx',f'Collective invoices {tdinv}','Issue date: 07.12.2026.',td,TD)
    res[ent]=(round(a,2),round(b,2),[r[2] for r in td])
print(res)
