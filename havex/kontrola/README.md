# Kontrola fakturace HAVEX vs. přehled zápůjček

1. `python3 tyrkys_vozy.py prehled.xlsx > data/sheet.json` – tyrkysová vozidla (sloupec E) s A/B/J.
2. Export pravidelných faktur z Vyfakturuj (built-in browser, přihlášený účet):
   - `/faktury/pravidelne-faktury/`, filtr „Vše“, projet stránky přes `Data_filter.loadPage(p,1)`
     a posbírat `input[name="groupOperation[]"]` (ID).
   - Každé ID: `fetch('/faktury/crud-pravidelne/<id>/')`, číst `crud[odberatelSearch]`, `crud[vfpName]`,
     `crud[-form-::date::vfpDateStart]`, `crud[vfpRepeatType]`, `crud[-form-::date::vfpDateEnd]`,
     `crud[vfpRepeatCount]`, `crud[items][count|price|text][]`. Max ~6 požadavků paralelně
     (víc → server vrací stránky bez formuláře), s opakováním.
   - Aktivní = ID z filtru „Aktivní“.
   - Formát `rec.json`: `[id, aktivni(1/0), start, D|N|C, konec, pocet, perioda, [[ks, cena, text], ...]]`.
3. `python3 kontrola_pravidelnych.py data/sheet.json data/rec.json`
4. Vystavené faktury: `/faktury/crud/<id>/` má stejná pole `crud[items]…` – podle nich ověřit doplatky
   (součet měsíců × J vs. počet cyklů od startu).

## Nový přehled od Dvořákové (postup)
1. `tyrkys_vozy.py` na nový i předchozí přehled (baseline na Drive `RX Auto Claude/prehled-zapujcek`), pak
   `python3 doplatky.py data/new.json data/old.json` → doplatky + skupiny pravidelných faktur.
2. Ve Vyfakturuj ověřit: nové RZ nemají aktivní pravidelnou fa ani vystavenou fa od startu nové smlouvy;
   u prodloužení stará pravidelná fa skončila těsně před novým startem (stará cena se ruší).
3. Doplatky = 1 souhrnná fa na HAVEX (kopie poslední souhrnné, 1 řádek na vůz, cena = J × počet období).
4. Pravidelné fa: kopie `/faktury/crud-pravidelne/<id>/kopie/`, POST s `crud[odberatelSearch]`, `crud[vfpName]`,
   `crud[-form-::date::vfpDateStart]`, `crud[startMonth|startYear]`, `crud[vfpRepeatType]=2` (podle data),
   `crud[-form-::date::vfpDateEnd]` = začátek posledního celého období; text položky `rz: X, (období: DD.{m}.-DD-1.{m+1}.) model`.
5. Nový přehled nahrát na Drive jako baseline.

Historie: 30.11.2026 FA 20262266 (baseline do 31.10.); 21.12.2026 FA 20262414 – 17 smluv, 375 664 Kč bez DPH,
pravidelné 130182–130190 (baseline do 30.11.2026).
