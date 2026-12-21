# HAVEX – protokoly o vrácení vozidel (Petr Beyr)

Zpracování protokolů o vrácení vozidel, které posílá HAVEX Mobility (petr.beyr@havexmobility.cz).

## Postup
1. **Stažení** – Spark: `from:petr.beyr@havexmobility.cz after:<datum>`. Každé vozidlo má „Protokol o vrácení vozidla“ + „ProtokolKontroly“ (fotky), někdy „Kilometry“.
   **Pozor:** sémantické hledání Sparku s filtrem `from:` vrací jen ~20 „nejrelevantnějších“ výsledků – nové maily přebijí starší FW/Re:. Vždy hledat i podle jednotlivých RZ (z avíz vrácení od Dvořákové) a obecně „protokol o vrácení“ s `after:` bez `from:` (protokoly posílá i Tesařová – jana.tesarova@havex.cz, HAVEX-auto/CAR CLUB s.r.o., předmět „PP <RZ>“, ručně psaný sken bez součtů; ACJC aj.). Kontrolovat, že ProtokolKontroly patří ke stejné RZ (8H84670 přišel s kontrolou 9H06026).
   FW zprávy jsou jen upomínky se stejnými přílohami. Opravené protokoly chodí jako RE: (nahradit původní).
   Ukládat jako `RZ Protokol o vraceni vozidla.pdf`, `RZ ProtokolKontroly.pdf`, `RZ Kilometry.pdf`.
2. **Roztřídění Fabian / RX Auto** – vozidlo patří Fabianovi, pokud ve Vyfakturuj existují faktury na Fábián Automotive Kft s danou RZ.
   Vyhledání (v přihlášené záložce app.vyfakturuj.cz/faktury/):
   ```js
   const f=document.querySelector('form[action*="ajax/invoices"]');
   const fd=new FormData(f); fd.set('-data-filter-[vfiSearch]','8H84601');
   const j=await (await fetch(f.action,{method:'POST',body:fd,credentials:'include'})).json();
   // j.data.items = HTML tabulka – hledat "Fábián Automotive Kft"
   ```
   Výstup: `Downloads/Protokoly_Beyr/Fabian` a `Downloads/Protokoly_Beyr/RX Auto`.
3. **Razítko RX Auto** (Fabian) – `stamp.py` vloží razítko do pole „předávajícího“.
4. **Vyúčtování pro Fabiana** – `parse.py` → `data.json`, pak `vyuctovani_cz.py` / `vyuctovani_en.py`.
   Podmínky Fabian: spoluúčast za každou PU: oprava pod 10 000 Kč = orientační cena + 21 % (max. 10 000), jinak 10 000 Kč (počet PU dle HAVEX protokolu); škody v oddílu A (hradí nájemce) = cena dle HAVEX + 21 %; nadlimitní km 7 Kč bez DPH.
   Datum dokladu = datum HAVEX protokolu. Při zpětném datu nastavit splatnost min. 10 dní od dneška (jinak hned odejdou automatické upomínky).
   Pozor: parse.py nenačte položku PU, jejíž částka je na řádku nad popisem (9H06057) – vždy porovnat počet PU s „Spoluúčast hrazená klientem“.
   Razítko (`data/razitko_rx.pdf`) lze v nouzi vyříznout z dříve odeslaného „Damage statement“: v DS je razítko+podpis v oblasti cca 407,237,540,277 (pt); přeložit na stránku tak, aby padlo do 220,611,345,651 (to očekávají stamp.py i vyuctovani_*.py).
5. **Faktury Fabianovi** – Vyfakturuj, přenesená daňová povinnost, CZK, popis CZ+EN „vyúčtování po vrácení vozidla“.
   Rychle: formulář kopie poslední Fabian faktury (`/faktury/crud/<id>/kopie/`, např. 13313741 = FA 20262074) – v přihlášené záložce
   načíst fetchem, nahradit `crud[items][*][]` (count/mj/text/price/data/vatRate=0/vatRateType=32) a POSTnout FormData; číslo a csrf se berou z čerstvě načteného formuláře.
   Položky: škody (A × 1,21), spoluúčast (n× PU), nadlimitní km (km × 7 Kč). Splatnost 22 dní.
   PDF faktury: `public.vyfakturuj.cz` je pro curl (cloud i Mac) blokované – stáhnout v záložce Vyfakturuj fetchem jako blob a `a.download` (uloží do ~/Downloads).
   E-mail Fabianovi: z faktury@ na penzugy@fabianautomotive.hu, cc daniel.pszota@fabianautomotive.hu; přílohy faktura + Damage statement + „RZ Vehicle inspection protocol with photos.pdf“ (= ProtokolKontroly).
   Beyrovi: odpověď do jeho vlákna z erik@ s `RZ Protokol o vraceni vozidla - podepsano.pdf`.
   Kooperativa (Gieselová): tabulka `Ukonceni_PS_Kooperativa_<datum>.xlsx` + protokoly `RZ.pdf`; čísla PS z DETAIL_PREDPIS xlsx (e-mail „Předpis pojistného … 6667100466“).
   Razítko bez přístupu k ~/Downloads: vyrenderovat oblast razítka z posledního odeslaného „Damage statement“ (příloha v Spark, `faktury@` → penzugy@)
   `pdftoppm -r 400` (cca x 410–540, y 404–448 pt od shora u jednostránkového DS; u DS z listopadu 2026 s oddílem B je razítko níž – x 400–545, y 565–613 pt; podpisovou linku pod razítkem odříznout), bílou zprůhlednit a vložit PNG do A4 PDF na 218,611 (šířka 125 pt) →
   `data/razitko_rx.pdf`. Nejčistší zdroj (automaticky: `python3 mkstamp.py <podepsany_protokol.pdf> data/razitko_rx.pdf`): dříve podepsaný protokol (`Protokoly_Beyr/<datum>/Beyr/*podepsano.pdf`) – razítko je v něm image XObject `/FormXob…` (s SMask), umístěný `125 0 0 39.82 218 611 cm`; zkopírovat ho na prázdnou A4 se stejnou matici (jen tento XObject v /Resources). Nepoužívat celou stránku DS jako zdroj – v PDF zůstane skrytý text předchozích vyúčtování.
5b. **Český nájemce (ne Fabian, např. DC-tec, Pro Construction)** – fakturuje se 1:1 dle HAVEX protokolu + 21 % DPH (ne přirážka):
   kopie poslední nájemní faktury odběratele, položky „Vyúčtování po vrácení vozidla RZ … – neakceptovatelné poškození vozidla dle protokolu č. <č. HAVEX>“
   (oddíl A), „… – spoluúčast z pojistné události (n×)“ (spoluúčast dle HAVEX), nadlimitní km dle smlouvy (DC-tec 9 Kč/km bez DPH; km z přílohy „Kilometry“ od HAVEX, chodí často dodatečně jako FW); text nad položkami s odkazem na protokol,
   splatnost 22 dní, datum = datum HAVEX protokolu. Vzor FA 20261996 (Pro Construction), FA 20262104 (DC-tec, 9H01004).
6. **Renteon** – RX vozy deaktivovat aktivitou „Deaktivace vozu“ (def. 121) s neaktivním stavem 31 = „Koupit zpět – pronájem“ (buyback lease), ne 32 (subrent). Fabian vozy v Renteonu nejsou.
   Postup: nejdřív uzavřít otevřenou aktivitu (Převod/Vnitřní, stav OBSAZENÝ) – `#/fleet/carActivity/<carId>/edit?carActivityId=<id>`, DateIn = datum vrácení HAVEX, MilesIn = km z HAVEX protokolu (nastavit přes angular scope `carActivity.DateIn/MilesIn/FuelTankSectionIn`, pak Potvrdit). Editovat jde jen poslední otevřená aktivita.
   Pak karta auta `#/fleet/cars/<carId>/edit?editing=1` → Akce → Deaktivovat (`activateDeactivate(car)`), `car.CarInactiveStatusId=31`, `CarInactiveStatusDate` = datum vrácení. Aktivity: `/api/carActivity/getSimpleList?CarId=…`.
   Pozor: formulář aktivity je nevalidní bez `FuelTankIn` – po nastavení `FuelTankSectionIn` zavolat `scope.setFuelIn()`, pak `confirm(carActivity)`. V modálu deaktivace (scope s `deactivate`) nastavit `car.CarInactiveStatusId/CarInactiveStatusDate` a zavolat `save()` (POST `/api/car/deactivate`).
   Totéž platí pro vozy Carnetto RX vrácené ACJC (otevřená aktivita „Vnitřní – Příprava na vrácení“ → DateIn = datum čestného prohlášení, km = MilesOut; deaktivace stav 31). Vozy 9H03xxx, které v CZ nejsou, jsou v SK Renteonu. Některé vozy Carnetto RX (např. 8H85907) jsou v SK Renteonu, kde má deaktivace jiná čísla stavů (8H85907 = stav 62). ACJC vozy bývají deaktivované dřív než přijde čestné prohlášení – před změnou zkontrolovat `IsActive`; otevřená „Dlouhodobka“ = B2B nájem, uzavřít k datu prohlášení a upozornit Erika na fakturaci (9H03566, 7. 12. 2026).
7. **Ukončení pojistek** – Kooperativa (Gieselová) / Generali (Herrmann); pojišťovnu určit z výpisu Kooperativy (předpis pojistného, CSV) a vyúčtování flotily Generali.
   Kontrola, co ještě běží: všechna vrácená RZ (předměty „protokol o vrácení vozidla“ + Beyrovy „Doklad … po vrácení“, vč. Fabian vozů – i ty pojišťuje RX) porovnat s posledním `DETAIL_PREDPIS_6667100466` (stav **Z** = platná, S = storno) a „Sestava report vyúčtování“ Generali RS 4785635732 (podsmlouva bez data konce = platná). Doklady „za spoluúčast na PU“ nejsou vrácení.
   Tabulky `Ukonceni_PS_Kooperativa_<datum>.xlsx` / `Ukonceni_PS_Generali_<datum>.xlsx` (sloupce: Č., RZ, Vozidlo, VIN, č. PS, č. návrhu/flotila, vlastník, datum vrácení) + podepsané protokoly `RZ.pdf`. 25. 11. 2026 dohnáno 8× Koop (vč. 8H85002/8H85008/8H85103/8H85117 vrácených v srpnu–září) a 2× Generali (8H84668, 8H84700).
   Vozy Carnetto RX vrácené přes AUTOCENTRUM Jičín (Šulcová, „ukončení HAV“ + čestné prohlášení) = Generali RS 6287974108 (Herrmann). Čísla podsmluv: „Detailní vyúčtování pojistného“ (info@carnetto.cz, 1. den v měsíci, `Vyuctovani - detailni sestava.htm`) – párovat podle VIN. E-mail = přeposlání mailu ACJC (příloha čestného prohlášení) s výčtem RZ – VIN – podsmlouva, předmět „Carnetto RX – žádost o ukončení pojištění N vozidel (RS 6287974108)“, ukončení ke dni čestného prohlášení. Účet info@carnetto.cz se ve Sparku nesynchronizuje (prázdný) – když podsmlouvy nejsou po ruce, stačí RZ – VIN (Herrmann dohledá).

8. **Poznámky 10. 12. 2026**
   - Pole „Uživatel“ v protokolu HAVEX = rychlé vodítko: „RX Auto, s.r.o. Maďarsko“ = Fabian (vždy ověřit ve Vyfakturuj).
   - Ruční pokyn „plná spoluúčast 10 000 Kč za každou PU“ (i když je oprava levnější): v `data.json` u vozu `"spu_flat": true` (+ případně upravit `pu_count`, např. 9H06188 = 2 PU, i když HAVEX počítal 1).
   - Faktura přes kopii FA 20262074 (`/faktury/crud/13313741/kopie/`) – formulář vrací datum dnes, ale POST s `vfiCreated`/`vfiTaxablePeriod` = datum protokolu projde; splatnost min. 10 dní od dneška.
   - PDF faktury stažené z vestavěného prohlížeče (`a.download`) se do `~/Downloads` neuloží – Spark je nenajde. Náhradní postup (10. 12. 2026): fakturu poslat přímo z Vyfakturuj (POST `/system/datapopup/vf/invoices/sendMail/` s `id`, `mailPatternId=1004` → formulář `sendInvoice[...]`, PDF jako příloha, adresy penzugy@ + cc Pszota jsou v odběrateli) a Damage statement + protokol kontroly poslat zvlášť Sparkem z faktury@ (soubory přes Drive `RX Auto Claude/faktury/Fabian <datum>`).
   - (21. 12. 2026) Odpověď `sendMail` je JSON – formulář je v `j.datapopup.find(x=>x.popup).popup.html` (DOMParser → `forms[0]`); pošli FormData z formuláře + `id` + `mailPatternId=1004`, předmět/text lze přepsat (CZ/EN). Odeslání ověřit v historii detailu faktury.
   - (21. 12. 2026) U Fabian vozů s PU (nebo když HAVEX chce vysvětlení poškození, např. práh) poslat z erik@ Danielovi Pszotovi + Péteru Kovácsovi (Peter.Kovacs@fabianautomotive.hu) žádost o popis nehody (jak, kde, kdy, řidič, fotky) – bez něj nelze likvidovat z HAV. Vyúčtování takového vozu poslat až po odpovědi.
   - Přílohy Spark z Drive: po nahrání víc souborů najednou počkat ~1 min na synchronizaci a zkontrolovat počet příloh v konceptu (jinak část chybí).
   - Vozy Carnetto Kamiq (EURO FLEET SERVIS / ŠkoFIN) mají kromě Generali RS 6287974108 i pojistku Kooperativy v IS 6667100466 (např. 8H85895, 8H85910, 8H85919) – při vrácení přes ACJC ukončit obě.
   - Výnosy RX vozu bez reportu: `api/carActivity/getSimpleList?CarId=` → unikátní `BookingId` → `api/booking/<id>`: `Total − TotalVat` (bez DPH), `TotalRent`; € × 24,3. Splátka HAVEX z platebního kalendáře „PK <smlouva>.pdf“ (e-maily „Přehled zápůjček … odebrané napřímo“).

## Přehled vrácených vozů – Drive `RX Auto Claude/vystupy/prehled_vraceni.csv` + xlsx (Erik 21. 12. 2026, VÉST PRŮBĚŽNĚ; CSV je v .gitignore, necommitovat)
Jeden řádek na RZ, každý nový protokol / doklad HAVEX / faktura se sem zapíše. Sloupce: rz; vlastnik (Fabian/RX); typ (vrácení / spoluúčast PU během nájmu);
havex_doklad; havex_bez_dph (co platíme HAVEX, dle dokladu „RZ Doklad č. 5/2026/xxxx“ od Beyra na faktury@; dokud doklad nepřijde, částka z protokolu);
pocet_PU; vybrano_zdroj + vybrano_bez_dph; rozdil = vybráno − HAVEX; vysledek (OK / 0 – bez marže / ZTRÁTA / ČEKÁ); pojistovna; PS; stav_pojisteni; poznamka.
- **Fabian:** vybráno = naše faktura „Vyúčtování po vrácení“ (přenesená DPH = bez DPH). **Fabian musí vždy platit víc než my HAVEX** (škody × 1,21, PU 10 000 Kč vs. HAVEX 5 000) – rozdíl ≤ 0 = chyba, hlásit Erikovi. Pozor na PU: když HAVEX doklad má víc PU než naše faktura, doúčtovat.
- **RX krátkodobě:** vybráno = Renteon za celou dobu vozu (všechny smlouvy přes `api/carActivity/getSimpleList` → `api/booking/<id>`): `TotalInsurance` + služby 16/5 (s DPH /1,21), EUR × 24,3.
- **RX B2B / Dlouhodobka / vůz mimo Renteon:** vybráno = přefakturace ve Vyfakturuj (položky „vrácení vozidla“, „spoluúčast“, „poškození“, „nadlimitní“), s DPH /1,21. Nenalezeno = ZTRÁTA → navrhnout přefakturaci (OSEK 10 000/PU, ostatní 1:1 + DPH).
- Doklady HAVEX za spoluúčast PU během nájmu (vůz dál v nájmu) = typ „spoluúčast PU během nájmu“ – přefakturovat aktuálnímu nájemci.
- **Pojištění:** stav z posledního `DETAIL_PREDPIS_6667100466` (Kooperativa, Z = platná, S = storno, sloupec Pojistné období DO = konec) a „Sestava report vyúčtování“ Generali RS 4785635732 (podsmlouva v seznamu = platná). Vrácený vůz se stavem Z / v Generali = **ukončit** (Gieselová / Herrmann) a hlídat potvrzení. Kooperativa stornuje k datu zpracování, ne k datu vrácení (např. vráceno 23.11., storno 10.12.) – žádost posílat hned s protokolem.
- Xlsx verze pro Erika: Drive `RX Auto Claude/vystupy/Prehled vraceni HAVEX <datum>.xlsx`.
- CSV zapisovat přes `csv.writer(delimiter=';')` – texty se středníkem musí být v uvozovkách (21. 12. 2026 měly řádky 9H065xx/9H06693/9H06703 kvůli neuzavřenému „;“ ve stav_pojisteni posunuté sloupce). Po zápisu ověřit, že všechny řádky mají 14 polí.
- Konektor Drive neumí přepsat obsah souboru – nová verze = nový soubor + starý do koše, takže **file id se mění**. Soubor vždy hledat podle názvu (`title contains 'prehled_vraceni'`, netrashed), ne podle id z promptu (21. 12. 2026: id 1bPDx… v koši, aktuální 1U7Mdz…).

## Spuštění
```
python3 parse.py data/data.json data/*"Protokol o vraceni vozidla.pdf"
python3 vyuctovani_cz.py data/data.json output/ data/razitko_rx.pdf
python3 vyuctovani_en.py data/data.json output/ data/razitko_rx.pdf
```
Protokoly, razítko a výstupy patří do `data/` a `output/` (necommitují se).

## Náklady vs. výnosy po vrácení
`naklady_vs_vynosy.py output/vysledek.xlsx data/` – vstupy v `data/`: `all.json` (parse.py ze všech protokolů), `vyf.json` (Fabian: nájem CZK, škody, pokuty z Vyfakturuj), `renteon.json` (RX: RentIncome/TotalIncome bez DPH z `/cs/api/report/getIncomeAndExpenseComparison`, Type car, IncomeType 2), `contracts.json` (RZ → smlouva HAVEX), `insurance.json` (RZ → měsíční pojistné HAV, počátek, smlouva; Kooperativa = DETAIL_PREDPIS xlsx z e-mailu „Předpis pojistného“, Generali = report vyúčtování RS 4785635732).
Nájem HAVEX = splátka × měsíce smlouvy (+ splátka/30 × dny prodloužení); sazby z e-mailů „Přehled zápůjček“ / platebních kalendářů. Předčasné vrácení nájem nesnižuje. Pojištění HAV platí RX (POV je ve splátce HAVEX) – počítá se předpis × 12/365 × dny do vrácení.
Fabian se fakturuje měsíčně (25.–24., 31.–30., 17.–16. nebo 30.–29. podle vozu, EUR); když vůz vrátí po konci posledního fakturovaného období, dofakturovat dny do vrácení (sazba/30 × dny).
