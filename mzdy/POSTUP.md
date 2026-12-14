# Mzdy – měsíční bonusy Tomáš Svačinka a Dan Kašovský

Bonus se počítá vždy za **předchozí měsíc** (v říjnu se dělá září).

## Složky bonusu

| Složka | Zdroj | Sazba |
|---|---|---|
| Provize z doplňkového prodeje | Renteon → Přehledy → Odbyt → **Doplňkový prodej** (`#/report/sales/additionalSales`), přednastavený „Předchozí měsíc“, Export do Excelu; list „Doplňkový prodej“, sloupec **TotalServiceBonusAmount** | dle Renteonu |
| Noční výpůjčky | Fotka sdílené poznámky (nadpis = měsíc, sekce **Carwiz** a **ACE**), kterou kluci posílají do WhatsApp skupiny **PRG** (číst přes WhatsApp Web v Chromu); každá čárka = 1 noční výpůjčka. Sečíst Carwiz + ACE na osobu | 600 Kč / ks |
| Pickupy | Měsíční mail od **Mateusze Oseka** (`mateusz.osek@osekrent.pl` → `erik@rxauto.cz`, předmět „Report“, chodí kolem 13. v měsíci; najdeš ve Sparku filtrem `from:mateusz.osek@osekrent.pl`), příloha `Closed agreements 2024 Prague updated -NN.xlsx`; list daného měsíce (např. `SEP 26`); počet smluv (`PRG-…`) se sloupcem **AgentOut** = `tsvacinka` / `dkasovsky` | 240 Kč / ks |

Login v Renteonu: Tomáš = `tsvacinka`, Dan = `dkasovsky`.

## Výpočet

```
bonus = TotalServiceBonusAmount + noci × 600 + pickupy × 240
```

## Poznámky
- Export z Renteonu jde stáhnout i bez souboru: v záložce Renteonu přes angular `$http.post('/cs/api/report/getAdditionalSalesExcel', {IsByDateOut:false, DateFrom:'01.MM.YYYY.', DateTo:'DD.MM.YYYY.'}, {responseType:'arraybuffer'})` a rozparsovat SheetJS.
- Report „Na konci“ (IsByDateOut=false) = podle data vrácení, stejně jako closed agreements.
- Pro čárky v poznámce platí číslo napsané za čárkami.
- Do repa nikdy neukládat konkrétní částky ani exporty (osobní/mzdové údaje) – jen postup.

---

# Mzdy – Carwiz SK (Bratislava, BTS)

Bonus za **předchozí měsíc** pro BTS tým (Peter Remeš, Miro Bednár, Slavomír Tvrdý, Martin Šimora).

| Složka | Zdroj | Sazba |
|---|---|---|
| Provize z doplňkového prodeje | SK Renteon `https://cwslovakia.s6.renteon.com/sk/#/report/sales/additionalSales` (Doplnkový predaj), předchozí měsíc, list „Doplnkový predaj“, sloupec **TotalServiceBonusAmount** (EUR) | dle Renteonu |
| Odpracované hodiny | Výkazy „Carwiz – výplata – <jméno>.xlsx“ (řádek SPOLU), případně píše Erik | **sazba z výkazu** (Peter, Miro 8 €/h; Slavomír Tvrdý, Martin Šimora 7 €/h) |

```
bonus = TotalServiceBonusAmount + hodiny × sazba z výkazu
```

- Kdo v reportu nemá řádek (nic neprodal), má provizi 0.
- Export stejně jako u CZ: angular `$http.post('/sk/api/report/getAdditionalSalesExcel', {IsByDateOut:false, DateFrom, DateTo}, {responseType:'arraybuffer'})` + SheetJS. Přihlášení drží vestavěný prohlížeč Claude desktop appky.

---

# Odeslání účetní
Výsledné bonusy (jen jména a částky, CZ v Kč, SK v €) + případná dovolená (zeptat se Erika) poslat mailem z `erik@rxauto.cz` na **hanka@rav-technology.cz**, předmět „Mzdy za M/YYYY“.

---

# Brigádníci CZ (hodinová mzda)
Valentin, Jirka Pavel – hodiny píše Erik, 200 Kč/h. Uvádět v mailu Hance u RX Auto, s.r.o.

---

# Report: poměr hodin a výpůjček (BTS)
Odpracované hodiny SK týmu (výkazy, řádek SPOLU / hodiny od Erika) proti úkonům v SK Renteonu.
- Zdroj úkonů: Podrobný prehľad rezervácií (`/api/Report/getDetailedBookingOverview`, xlsx, jen `BookingTypeCode = C`), parsovat ve stránce, ven jen počty.
  - **výdej** = `UserNameIssue` podle měsíce `DateOut` (OfficeOutCode BTS)
  - **příjem** = `UserCloseName` podle měsíce `DateIn` (OfficeInCode BTS)
  - `UserOpenName` je ten, kdo rezervaci založil (brokeři/API) – nepoužívat.
- Ukazatele: hodin / výdej, hodin / úkon (výdej + příjem), za pobočku i po lidech.
- Rozpad po lidech až od 07/2026 (dřív vše pod „Jana Novotná“).
