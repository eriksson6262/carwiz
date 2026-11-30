# AUTOCENTRUM Jičín / EURO FLEET SERVIS – faktury za škody a opravy

Kontrola faktur od ACJC (acjc.cz) a EFS (EURO FLEET SERVIS s.r.o., posílá je ACJC) za poškození, opravy a spoluúčasti
na vozech Carnetto RX / RX Auto: je potřeba škodu přefakturovat? Kolik nás oprava stála proti tomu, co jsme na voze
vybrali za pojištění a škody?

Běží v rámci naplánované úlohy „Hlídání protokolů o vrácení vozidel“ (nové maily za 26 h). Nic se neodesílá ani nefakturuje – jen přehled.

## Které faktury
Spark, `from:acjc.cz` (Kobrlová, Bártová, Rohlenová, Morávek, Drbohlav, Šulcová, Karban) **a** filtry `filename:2211`, `filename:3900`.
Servisní faktury 2211… (opravy RX vozů 1AD…, 8H829…, PU s krycím dopisem, disky, klíče) často chodí **jen jako přílohy upomínek
„Faktury po splatnosti“** nebo od Morávka („RX Auto disk 1ADU564“) – upomínky proto vždy otevřít a čísla porovnat se `zpracovane.csv`
(evidence už zpracovaných faktur; nové řádky připsat). Druh podle textu mailu / položek PDF:
- **řešit:** „poškozené …“ (např. disky, 3900260424), „spoluúčast“ + krycí dopis (3900…), oprava po PU (2211… + krycí dopis pojišťovny),
  oprava / dobropis k opravě, chybějící klíč či výbava, škody při vrácení (čestné prohlášení, „ukončení HAV“ s poškozením).
- **neřešit:** půjčovné, transport („Faktura č. 26xxx“ za přepravu), pokuty (řeší `pokuty/`), upomínky „Faktury po splatnosti“ (jen kontrola, zda v nich není nová škodní faktura).

Z PDF (`pdftotext -layout`): číslo, odběratel (Carnetto RX / RX Auto), DUZP, RZ (formát `8H8 5962` → `8H85962`), popis, částka bez DPH;
u PU z krycího dopisu: číslo PU, pojistné plnění, spoluúčast / rozdíl, který platíme my.

## Kdo měl vůz
Renteon CZ (`rxauto.s3.renteon.com`), u vozů, které tam nejsou, SK (`cwslovakia.s6.renteon.com`). Ve vestavěném prohlížeči
vložit `renteon_skody.js`, pak `await RS.init()` a `await RS.car('<RZ>', '<od>', '<do>')`.
Období: od převzetí vozu (nebo předchozí škodní faktury na tentýž vůz) do data faktury; u PU kolem data události.
- **Krátkodobý pronájem** – smlouvy v období: klient, broker, pojištění (`TotalInsurance`), spoluúčast klienta (`spoluucastNet`, 0/null s pojištěním = plné krytí),
  účtovaná škoda (služby 16 + 5, s DPH), záznamy v modulu Poškození (datum, smlouva).
- **Vůz není v Renteonu** (1AD…, část 8H829…) = dlouhodobý nájem mimo Renteon (OSEK aj.) – zkontrolovat odeslané přefakturace
  z `faktury@rxauto.cz` (např. FA 20261938 1ADX066, 20261939 1ADU559, 20261961 1ADU564): sedí počet PU (OSEK 10 000 Kč za každou PU)?
- **Dlouhodobka / B2B** – nájemce dohledat ve Vyfakturuj (hledat RZ, viz `havex/protokoly-vraceni/README.md` krok 2); OSEK = 10 000 Kč za PU (`osek/`),
  ostatní čeští nájemci 1:1 + 21 % DPH (postup 5b v `havex/protokoly-vraceni/README.md`).
- **Mimo nájem** (Líný, Převod, transport, Global Assistance) – škodu nese RX; uvést, kdo vůz převážel / měl (transport → reklamace u přepravce).

## Vyhodnocení
Na řádek: RZ · faktura · popis · náklad bez DPH · kdo měl vůz (smlouva, klient, období) · vybráno: pojištění + účtované škody (bez DPH, € × 24,3) · rozdíl.
Návrh **přefakturovat**, když:
- škoda vznikla na smlouvě, klient neměl plné krytí a účtovaná škoda < min(náklad s DPH, spoluúčast klienta), nebo škoda na smlouvě vůbec není;
- poškození je v modulu Poškození, ale na smlouvě není vyúčtované;
- vůz měl B2B nájemce (Vyfakturuj) a škoda/spoluúčast mu ještě nebyla fakturovaná.
Neúčtovat: plné krytí klienta (pojištění RX), škoda zjevně z doby mimo nájem, už vyúčtováno. Nejasné = „ověřit“ + proč.

## Praktické poznámky (30. 11. 2026)
- „Poškozené disky“ EFS fakturuje 3 500 Kč s DPH (2 892,56 bez DPH) za disk. V Renteonu hledat popisy „alloy wheel / rim / tire“ v modulu Poškození.
- „Vybráno“ = jen `TotalInsurance` (služba typ 7 CELKOVÁ OCHRANA, bez DPH) + služby 16 Poškození a 5 Zpracování poškození (s DPH → /1,21); nájemné a doplňky ne.
- CELKOVÁ OCHRANA = nulová spoluúčast na karoserii (kromě interiéru, motoru, mechanických částí, pneumatik) – klientovi s ní škodu na karoserii neúčtovat,
  i když Renteon ukazuje spoluúčast 165,29 €. **Disky (ráfky) se účtují vždy** – i s CELKOVOU OCHRANOU / TOTAL PROTECT / FDW,
  tím spíš u pojištění medium nebo RDW, a u dlouhodobých nájmů také (Erik 30. 11. 2026). Cena = faktura EFS (3 500 Kč s DPH / disk).
- Sklo (čelní sklo) se dlouhodobým nájemcům neúčtuje (Erik 30. 11. 2026).
- Web klient s naším pojištěním: Renteon ukazuje spoluúčast 165,29 € bez DPH (viz CELKOVÁ OCHRANA výše); broker (Booking, DCH, Expedia…) = plná spoluúčast 1 239,67 €, klient si ji nárokuje u brokera.
- U PU (krycí dopis Generali) platíme spoluúčast 5 % min. 5 000 / 5 215 Kč; porovnat s účtovanou škodou na smlouvě.
- Vozy 9H03xxx z Carnetto mohou být v SK Renteonu; „Dlouhodobka“ v Renteonu = nájemce ve Vyfakturuj.

## Výstup
Řádek v přehledu pro Erika (SendUserMessage). Jména klientů jen v přehledu, nikdy do repa. Nic nefakturovat ani neodesílat.
