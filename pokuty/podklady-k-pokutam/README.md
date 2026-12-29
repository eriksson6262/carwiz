# Podklady k neuhrazeným pokutám (Renteon → Google Drive)

Zadání (Erik 29. 12. 2026): stáhnout neuhrazené pokuty za posledních 7 dní na Google Drive,
každou do složky pojmenované **číslem smlouvy** (= číslo rezervace, např. `26-PRG-2710`),
s kompletními podklady: originál pokuty, pas / OP, řidičák, adresa řidiče, podepsaná nájemní smlouva.

Výstup: Drive `RX Auto Claude/pokuty/Pokuty neuhrazené <od>–<do>/<číslo smlouvy>/`.
Osobní údaje (doklady, smlouvy) patří jen na Drive, nikdy do repa.

## Postup
1. **Renteon ve vestavěném prohlížeči** (`https://rxauto.s3.renteon.com`). Claude in Chrome na Renteonu
   nepustí `javascript_tool` („saved password may have been filled") – nepoužívat.
   API přes `$http` z Angular injectoru; mimo Angular je nutné po každém volání `$rootScope.$applyAsync()`,
   jinak promise při skrytém panelu nedoběhne.
2. **Výběr pokut:** `api/trafficFine` (vrací všechny, ~60 s – spustit neblokovaně a dotazovat se).
   Neuhrazené = `IsCharged=false && IsWrittenOff=false`, okno podle `DateCreated`.
   Pokuty naúčtované v okně (`IsCharged=true`, změna v `Modification`) ověřit přes
   `api/financeDocument/getSimpleList?BookingNumberExact=` → `IsPaid`.
3. **Podklady ke každé pokutě:**
   - originál pokuty: `api/trafficFine/{id}` → `Document`, `Document2`, `Image`, `Image2` `.URL`
   - řidiči: `api/booking/OpenFromClose/?bookingId=` → `Booking_Drivers[].AddressBookId`
     (pořadí `SortOrder`; stahovat všechny řidiče na smlouvě)
   - adresa a doklady: `api/addressBook/{id}` → `AddressBookAddresses`, `PersonIdentifications[]`
     (`PersonIdentificationTypeId`: 1 = OP, 2 = pas, 3 = řidičský průkaz; sken v `DocumentFrontImage.URL`, může chybět)
   - podepsaná smlouva = **vždy poslední podepsaná verze** (Erik 29. 12. 2026; starší verze jsou irelevantní, nepřikládat):
     `/api/booking/getSimpleSearchList?Number=<číslo smlouvy>&sortDirection=DESC&sortProperty=Id` → první verze
     s `IsSigned=true` (nejvyšší `Version`) → její `Id` do `api/document/getPdf` (`documentType:'booking'`, `languageId:2`,
     `franchiseId:3`, `printSignatures:true`, `responseType:'arraybuffer'`).
     Nebrat BookingId z finančního dokladu: když se při převzetí mění nájemce/řidič, vznikne víc verzí
     a doklad ukazuje na starší (chyba z 29. 12. u smlouvy s 5 verzemi – podepsané v2 a v4, správně v4).
     Uzavřená verze (po vrácení) má `IsSigned=false`.
   - kontrola podpisu: `pdfimages -list` (podpisy = obrázky 800×200 se smask, 1 = jen pracovník, 2+ = i zákazník)
     a vizuálně `pdftoppm` strana 2.
4. **Přenos do cloudu:** stahování z panelu prohlížeče vyvolá dialog „Uložit" → nepoužívat.
   Soubory spojit do jednoho bufferu + manifest `{bn,name,len}`, base64 a vypsat přes `javascript_tool`
   po kusech **max. 900 000 znaků** (`'D|<offset>|<data>|END|'`); výstup nad ~940 tis. znaků se ořízne na 262 tis.
   Výstupy se ukládají do `/tmp/claude-tool-results/<id>/…txt`; složit `slozit_soubory.py`
   (kontrola SHA-256 proti hodnotě spočítané v prohlížeči).
5. **Souhrn** `udaje_ridice_a_pokuty_<smlouva>.txt` do každé složky (pokuta, pronájem, řidiči, adresy, čísla dokladů,
   co v Renteonu chybí).
6. **Upload** konektorem Google Drive (`create_file`, `sha256:<hash>:<cesta>`, `disableConversionToGoogleType:true`).
7. **Kontrola před předáním (QA):** ve smlouvě sedí číslo, SPZ, řidiči a `Date created` = vytvoření poslední podepsané verze;
   datum přestupku leží v období pronájmu; originál pokuty (OCR `tesseract`) obsahuje SPZ, č. j., datum a částku z Renteonu;
   skeny dokladů odpovídají jménu a typu (pas/OP/ŘP); na Drive je v každé složce právě jedna smlouva.
8. **SK Renteon** (`cwslovakia.s6.renteon.com`) kontrolovat stejně; když je odhlášený, nahlásit Erikovi.

## Názvy souborů
`pokuta_<původní název>.pdf`, `najemni_smlouva_podepsana_<smlouva>.pdf`, `ridic1_pas.jpg`,
`ridic1_ridicsky_prukaz.jpg`, `ridic1_obcansky_prukaz.jpg`, `ridic2_…`, `udaje_ridice_a_pokuty_<smlouva>.txt`.
