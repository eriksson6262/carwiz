# Párování plateb Česká spořitelna ↔ Vyfakturuj

Automatizované párování příchozích plateb z účtu RX Auto 6534456309/0800 (Česká spořitelna CZK) s neuhrazenými fakturami v Vyfakturuj.

## Postup

### 1. Zdroj plateb: Spark emaily "Přišla platba"
Česká spořitelna posílá informační emaily o každé příchozí platbě z adresy `ceskasporitelna@csas.cz` na `eriksson@seznam.cz` s předmětem "Přišla platba".

Email obsahuje strukturované pole:
- `Datum a čas platby`
- `Částka v měně účtu`
- `Variabilní symbol` (= číslo faktury bez písmen `FA`)
- `Číslo účtu protistrany`
- `Zpráva pro příjemce`

Spark MCP: `search { filter: "from:csas.cz subject:\"Přišla platba\" newer_than:30d" }` → list → `thread { message_id }` pro každé ID.

### 2. Neuhrazené faktury z Vyfakturuj
URL: `https://app.vyfakturuj.cz/faktury/seznam/?f_status=unpaid` + kliknutí na filter "Neuhrazené".

Scrape z DOM: čísla faktur `FA\d+` + odběratel + částka + datum splatnosti.

### 3. Párování
Match podle Variabilní symbol = číslo faktury (bez prefixu FA/ZF/PF):
- **Exaktní shoda** = VS + částka sedí → jistota 100%
- **Shoda VS, nesedí částka** = částečná úhrada / přeplatek
- **VS nesedí, ale faktura v zprávě** = seskupená platba (např. Fábián Automotive posílá sumárně se seznamem v poli zpráva)

### 4. Označení uhrazeno ve Vyfakturuj
API endpoint:
```
POST https://app.vyfakturuj.cz/system/datapopup/vf/invoices/pay/
Content-Type: application/x-www-form-urlencoded
```

**Krok A – otevření dialogu (získání CSRF tokenu):**
```
title=Nastavit+uhrazen%C3%AD&redirect=1&id=<INVOICE_ID>&popup=vf.invoices.pay
```

Response je JSON s HTML dialogu, v něm:
```html
<input name="payInvoice[-form-][_csrf]" value="<64-hex-token>">
```

**Krok B – odeslání platby:**
```
id=<INVOICE_ID>
popup=vf.invoices.pay
title=Nastavit uhrazení
redirect=1
payInvoice[-form-::date::vfiPaid]=<DD.MM.YYYY>
payInvoice[amountBit]=0
payInvoice[amountVal]=<ČÁSTKA s čárkou, např. "31 864,14">
payInvoice[-form-][_csrf]=<TOKEN>
payInvoice[-form-][save]=1
```

Úspěch = response `{"datapopup":[{"url":"","action":"redirect"}],"origin_popup":"vf.invoices.pay"}`.

## Mapování invoice ID
VS (číslo faktury) na interní invoice ID získáš scrape ze seznamu:
```js
Array.from(document.querySelectorAll('a[href*="/faktury/detail/"]'))
  .reduce((m,a) => {
    const m1 = a.href.match(/\/faktury\/detail\/(\d+)\//);
    const m2 = a.textContent.match(/^FA\s?(\d{6,})/);
    if(m1 && m2) m[m2[1]] = m1[1];
    return m;
  }, {});
```

## Nespárované platby – typy
- **AKCEPTACE PLATEBNICH KARET** (z 55550309/0800) – platební terminál, neúčtuje se do Vyfakturuj
- **FABIAN AUTOMOTIVE** skupinové platby s čísly faktur ve zprávě (bez VS)
- **DFN202........./GA** – VYFA zápočty GLOBAL ASSISTANCE
- Pravidelné leasingové splátky s neobvyklým VS (Kodiaq PH..., VYUCTOVANI...)

## Soubory
- `parovat.py` – párovací skript (čte neuhrazené faktury CSV + platby JSON, reportuje shody)

Výstupy (osobní data) ukládej na Drive do `RX Auto Claude/vyuctovani/`:
- `REPORT_parovani_plateb_<YYYY-MM-DD>.md`
- `neuhrazene_faktury_RX_Auto_<YYYY-MM-DD>.csv`
- `platby_sporitelna_<YYYY-MM-DD>.json`

## Druhé entity
- **RX Auto, s.r.o.** – hlavní účet 6534456309/0800 (CZK), Vyfakturuj účet (FA prefix od 2026 = `20262xxx`)
- **Carnetto RX, s.r.o.** – samostatný bankovní účet + samostatný Vyfakturuj účet (není v tomto skriptu)

## Ověření
Po POST stahuje seznam neuhrazených fakturu znovu a ověří že spárované VS zmizely.
