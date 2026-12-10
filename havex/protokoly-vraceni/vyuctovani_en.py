import sys, json, re, subprocess, pypdf
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from pypdf import Transformation

pdfmetrics.registerFont(TTFont('DV', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
pdfmetrics.registerFont(TTFont('DVB', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
registerFontFamily('DV', normal='DV', bold='DVB', italic='DV', boldItalic='DVB')

DATUM = "11.10.2026"
SPU_PCT, SPU_MIN, KM_RATE = 0.10, 10000, 7.0
PU_MARKUP = 1.21  # skutečná cena opravy PU + 21 %
DMG_MARKUP = 1.21  # škody (oddíl A) = cena opravy dle HAVEX + 21 %
SPU_FLAT = 10000  # PU Fabian: skutečná cena opravy, max. 10 000 Kč za každou pojistnou událost

def fmt(x): return f"{x:,.2f}"
import unicodedata
from en_map import T, VUZ
T = {unicodedata.normalize('NFC', k): v for k, v in T.items()}
def nice(s): return T[unicodedata.normalize('NFC', s)]
def esc(s): return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def spu_for(cost):
    return cost if cost < SPU_MIN else max(cost * SPU_PCT, SPU_MIN)

N = ParagraphStyle('n', fontName='DV', fontSize=8.5, leading=11)
S = ParagraphStyle('s', parent=N, fontSize=7.5, leading=9.5, textColor=colors.HexColor('#444444'))
B = ParagraphStyle('b', parent=N, fontName='DVB')
H = ParagraphStyle('h', fontName='DVB', fontSize=13, leading=16, spaceAfter=2)
SEC = ParagraphStyle('sec', fontName='DVB', fontSize=9, leading=12, spaceBefore=8, spaceAfter=3)
R = ParagraphStyle('r', parent=N, alignment=2)
RB = ParagraphStyle('rb', parent=B, alignment=2)

def table(rows, widths, total_row=True):
    t = Table(rows, colWidths=widths)
    st = [('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('LINEBELOW',(0,0),(-1,0),0.5,colors.grey),
          ('BOX',(0,0),(-1,-1),0.5,colors.grey),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
          ('TOPPADDING',(0,0),(-1,-1),2.5),('BOTTOMPADDING',(0,0),(-1,-1),2.5)]
    if total_row:
        st += [('LINEABOVE',(0,-1),(-1,-1),0.5,colors.grey),('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#f6f6f6'))]
    t.setStyle(TableStyle(st)); return t

def build(d, out, stamp, bbox=(220, 611, 345, 651)):
    DATUM = d['dat_protokolu']
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, topMargin=15*mm, bottomMargin=15*mm,
                            title=f"Damage statement {d['rz']}", author="RX Auto, s.r.o.")
    W = A4[0] - 36*mm
    cislo = f"DS-2026/{d['rz']}"
    el = []
    hdr = Table([[Paragraph("<b>RX Auto, s.r.o.</b><br/>Aviatická 1092/8, 161 00 Prague 6 – Ruzyně, Czech Republic<br/>Company ID: 06044310, VAT: CZ06044310", N),
                  Paragraph(f"Document no.: <b>{cislo}</b><br/>Date of issue: {DATUM}", R)]], colWidths=[W*0.6, W*0.4])
    hdr.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),0.8,colors.black),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    el += [hdr, Spacer(1, 8), Paragraph("VEHICLE RETURN DAMAGE STATEMENT", H), Spacer(1, 4)]
    info = Table([[Paragraph("<b>Customer</b>", N), Paragraph("<b>Vehicle</b>", N)],
        [Paragraph("Fábián Automotive Kft<br/>Garibaldi u. 1, 2040 Budaörs, Hungary<br/>Company ID: 1309213900<br/>VAT: HU29316476", N),
         Paragraph(f"{esc(VUZ[d['vuz']])}<br/>Reg. no.: <b>{d['rz']}</b>, VIN: {d['vin']}<br/>Return date: {d['vraceno']}<br/>Odometer at return: {int(d['km']):,} km", N)]],
        colWidths=[W/2, W/2])
    info.setStyle(TableStyle([('BOX',(0,0),(-1,-1),0.5,colors.grey),('INNERGRID',(0,0),(-1,-1),0.5,colors.grey),
                              ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eeeeee')),('VALIGN',(0,0),(-1,-1),'TOP')]))
    el += [info, Spacer(1, 4),
           Paragraph(f"Basis: vehicle return protocol of HAVEX Mobility s.r.o. no. {d['cislo']} dated {d['dat_protokolu']}.", S)]

    total = 0; letters = []
    # A
    if d['A']:
        sumA = round(sum(round(a * DMG_MARKUP, 2) for _, a in d['A'] if a), 2)
        rows = [[Paragraph("<b>Item</b>", N), Paragraph("<b>CZK excl. VAT</b>", R)]]
        rows += [[Paragraph(esc(nice(n)), N), Paragraph(fmt(round(a * DMG_MARKUP, 2)) if a else "–", R)] for n, a in d['A']]
        rows += [[Paragraph("<b>Total damage charged to the lessee</b>", N), Paragraph(f"<b>{fmt(sumA)}</b>", R)]]
        el += [Paragraph("A. Unacceptable damage – charged to the lessee", SEC), table(rows, [W*0.78, W*0.22])]
        total += sumA; letters.append('A')
    # B
    sumB = 0
    n = d['pu_count']; P = d['PU']
    if n:
        pol = f"Deductible under the agreed terms: actual repair cost per insurance claim plus 21 %, capped at CZK {fmt(SPU_FLAT)}."
        rows = [[Paragraph("<b>Insurance claim</b>", N), Paragraph("<b>Estimated cost</b>", R), Paragraph("<b>Deductible</b>", R)]]
        if n == len(P):
            for desc, c in P:
                sp = SPU_FLAT if (c >= SPU_FLAT or d.get("spu_flat")) else min(round(c * PU_MARKUP, 2), SPU_FLAT); sumB += sp  # spu_flat: plná spoluúčast 10 000 Kč za PU (ruční pokyn)
                rows.append([Paragraph(esc(nice(desc)), N), Paragraph(fmt(c), R), Paragraph(fmt(sp), R)])
        else:
            tc = sum(c for _, c in P); sumB = SPU_FLAT * n if tc >= SPU_FLAT * n else min(round(tc * PU_MARKUP, 2), SPU_FLAT * n)
            for desc, c in P:
                rows.append([Paragraph(esc(nice(desc)), N), Paragraph(fmt(c), R), Paragraph("", R)])
            rows.append([Paragraph(f"Deductible for {n} insurance claim{'' if n == 1 else 's'} (max. CZK {fmt(SPU_FLAT)} per claim)", N), Paragraph("", R), Paragraph(fmt(sumB), R)])
        rows.append([Paragraph(f"<b>Total deductible ({n} × claim)</b>", N), Paragraph("", R), Paragraph(f"<b>{fmt(sumB)}</b>", R)])
        LB = chr(ord('A') + len(letters))
        el += [Paragraph(f"{LB}. Damage handled as insurance claim – lessee's deductible", SEC),
               Paragraph(pol, S), Spacer(1, 3), table(rows, [W*0.56, W*0.22, W*0.22])]
        total += sumB; letters.append(LB)
    # C
    sumC = 0
    if d['km_over']:
        sumC = int(d['km_over'] * KM_RATE + 0.5)
        L = chr(ord('A') + len(letters))
        rows = [[Paragraph("<b>Item</b>", N), Paragraph("<b>CZK excl. VAT</b>", R)],
                [Paragraph(f"Excess mileage – {d['km_over']:,} km × CZK {fmt(KM_RATE)}", N), Paragraph(fmt(sumC), R)]]
        el += [Paragraph(f"{L}. Excess mileage", SEC), table(rows, [W*0.78, W*0.22], total_row=False)]
        total += sumC; letters.append(L)
    lbl = " + ".join(chr(ord('A') + i) for i in range(len(letters)))
    tot = Table([[Paragraph(f"<b>TOTAL DUE EXCL. VAT{' (' + lbl + ')' if len(letters) > 1 else ''}</b>", B), Paragraph(f"<b>CZK {fmt(total)}</b>", RB)]],
                colWidths=[W*0.70, W*0.30])
    tot.setStyle(TableStyle([('BOX',(0,0),(-1,-1),1,colors.black),('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#e8eef7')),
                             ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
    el += [Spacer(1, 10), tot, Spacer(1, 4),
           Paragraph("The amount will be invoiced. VAT will be applied in accordance with applicable regulations.", S), Spacer(1, 14)]
    sig = Table([[Paragraph(f"Prague, {DATUM}", N), Paragraph("For RX Auto, s.r.o.", R)], ["", ""],
                 [Paragraph("", N), Paragraph("Stamp and signature", ParagraphStyle('c', parent=S, alignment=2))]],
                colWidths=[W/2, W/2], rowHeights=[None, 18*mm, None])
    sig.setStyle(TableStyle([('LINEABOVE',(1,2),(1,2),0.5,colors.grey)]))
    el.append(sig)
    doc.build(el)
    # stamp
    bb = subprocess.run(['pdftotext', '-bbox', out, '-'], capture_output=True, text=True).stdout
    m = list(re.finditer(r'yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">Stamp<', bb))[-1]
    y0 = float(m.group(1))
    r = pypdf.PdfReader(out); w = pypdf.PdfWriter(); w.append(r)
    pg = w.pages[-1]; Hh = float(pg.mediabox.height)
    sp = pypdf.PdfReader(stamp).pages[0]
    sx0, sy0, sx1, sy1 = bbox
    sp.mediabox = pypdf.generic.RectangleObject([sx0, sy0, sx1, sy1]); sp.cropbox = sp.mediabox
    tx = A4[0] - 18*mm - (sx1 - sx0) - sx0 - 5
    ty = (Hh - y0) + 6 - sy0
    pg.merge_transformed_page(sp, Transformation().translate(tx, ty))
    w.write(out)
    return dict(rz=d['rz'], A=sum(a for _, a in d['A'] if a), B=sumB, C=sumC, total=total, havex=d['havex_total'], pages=len(r.pages))

if __name__ == '__main__':
    D = json.load(open(sys.argv[1])); outdir = sys.argv[2]; stamp = sys.argv[3]
    # volitelně 4. argument "x0,y0,x1,y1" = oblast razítka ve zdrojovém PDF (např. dříve odeslaný Damage statement)
    bbox = tuple(float(v) for v in sys.argv[4].split(',')) if len(sys.argv) > 4 else (220, 611, 345, 651)
    res = [build(d, f"{outdir}/Damage statement {d['rz']} - Fabian.pdf", stamp, bbox) for d in D]
    json.dump(res, open(f"{outdir}/summary.json", 'w'), indent=1)
    for x in res: print(x)
    print('TOTAL', sum(x['total'] for x in res), 'HAVEX', sum(x['havex'] for x in res))
