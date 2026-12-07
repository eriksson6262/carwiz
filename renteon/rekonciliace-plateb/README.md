# Rekonciliace plateb (Renteon × Global Payments × banka × Stripe)

Roční kontrola, jestli platby zapsané v Renteonu odpovídají penězům, které reálně přišly. Poprvé provedeno 07.12.2026 za 01–11/2026 (CZ + SK).
Data (exporty, výpisy, výsledky) se **necommitují** – leží na Drive `RX Auto Claude/rekonciliace-2026/`.

## Vstupy
| Zdroj | Jak získat | Skript |
|---|---|---|
| Renteon CZ/SK – report *Finance documents overview* (listy Payments + Finance documents) | Renteon → Reports, filtr Date created za období, export XLSX (CZ: rxauto.s3, SK: cwslovakia.s6) | `build_payments.py` |
| Global Payments – měsíční PDF výpisy (OMS_STATEMENTS), všechny merchanty | portál GP, uložit do `global-payments/` | `parse_gp.py` |
| Fio CZ CZK 2501438835, Fio CZ EUR 2801438837, Fio SK 2702688339 – CSV | internetbanking Fio, export CSV po měsících | `parse_fio.py` |
| ČS 6534456309 (sem chodí výplaty GP v CZK) – PDF | George | `parse_cs.py` |
| Stripe CZ – charges + payouts | Stripe MCP (`GetCharges`, `GetPayouts`) | (ručně → `data/stripe_cz_2026.json`, `data/stripe_payouts_cz.json`) |

## Spuštění
```
python3 build_payments.py Finance-documents.xlsx data/payments_cz_merged.json
python3 build_payments.py Finance-documents_SK.xlsx data/payments_sk_merged.json
python3 parse_gp.py <složka global-payments> data/gp_all_2026.json data/gp_checks.json
python3 parse_fio.py <složka s CSV> data/fio_all_2026.json
python3 parse_cs.py <složka s PDF ČS> data/cs_all_2026.json
python3 recon.py            # -> results.json (cesty v hlavičce skriptu)
python3 build_xlsx.py out.xlsx
```

## Pravidla a poučení (důležité)
- **Kontrola parseru GP**: každý PDF ověřit proti souhrnné tabulce po typech karet (`gp_checks.json`). Maestro má 19místné číslo karty slepené se značkou jednou mezerou; nové výpisy mají datum i čas na jednom řádku; SK výpisy jsou slovensky (Pohľadávky, prehľad…); řádky v sekci Pohledávky jsou duplicity – nečíst.
- **Typy GP řádků**: R = vratka, D = úhrada dlužné částky, N = servisní poplatek; ADM řádky = poplatky a chargebacky (CHB in Enh. Mode, Chargeback Final).
- **Terminály vs. pobočky**: 617587 je u GP pod merchantem Ostrava, ale stojí v Praze; 570590 opačně. Pobočku určovat podle terminálu / Renteonu.
- **Renteon APPR = dobropis** (chorv. *odobrenje*), záporná částka. Před párováním vyrušit dvojice účet + dobropis se stejnou částkou v téže rezervaci – jinak to vypadá jako chybějící platby.
- Párování karet: nejdřív posl. 4 číslice + částka (±3 dny), pak částka + čas ≤ 30 min (Apple/Google Pay má jiné posl. 4 číslice), pak širší okna.
- Výplaty GP SK chodí na 2 převody („Global Payments s.r." + „Global Payments Euro").
- Brokeři platí hromadně → srovnávat měsíční součty, ne jednotlivé rezervace. Názvy v bance: eTrawler = CarTrawler, Voyage Reduc = BSP Auto (předpoklad).
- Comgate (od 25.08.2026) nemá v Renteonu typ platby; souvislost s „chybějícími" kartami testovat přísně a s kontrolním vzorkem (posunutá data), volné subset-sum testy dávají falešné shody.
- SK Stripe je samostatný účet (výplaty na Fio SK) – pro detailní kontrolu je potřeba připojit ho do Stripe MCP.

## Aktualizace 12/2026
- **Comgate** (terminály NEXG0434 = OSR, NEXG0433 = PRG): transakce z exportů Comgate ve Sparku → `data/comgate_tx.json`
  (paid, term, idk = „ID od klienta", cur, amt – vratky záporně, refund). Párování v `recon.py` po GP:
  1) ID od klienta = číslo dokladu (OSR/26/n, PRG/26/n bez prefixu „26") nebo rezervace + shodná částka,
  2) částka + pobočka ±2 dny, 3) ID sedí, částka ne. Platba + vratka stejné částky = bez dopadu.
- **Carwiz International**: doklady doložené kompenzací jsou v `CWI_ZAPOCET` (recon.py), ostatní = ZÁPOČET NEDOLOŽEN.
- **Brokeři položkově** – `build_brokers.py`: Booking SPS (`brokers/booking_sps_rcN.xlsx`, příloha e-mailů spsautomailtherobot@booking.com),
  CarTrawler Kefron remittance (CSV v e-mailech no-reply@kefronpaperless.com, zatím ručně přepsané do skriptu), drobní brokeři doklad × banka.
- Pořadí: `python3 recon.py && python3 -I build_brokers.py && python3 build_xlsx.py out.xlsx && recalc.py out.xlsx`

## Aktualizace 12/2026 (2)
- **GP vratky (R) a chargebacky (C)** mají v GP často datum původní platby; patří do období výpisu. Řádky **D** = GP započetl vratku proti dalším příjmům (snížil výplatu) → jen rozpad R/C, ne nový pohyb. Párování Renteon vratek přes období výpisu (krok PR), list „GP vratky a zapocty".
- **Brokeři = hromadné faktury**: `build_collective.py` – součet jednotlivých faktur (BT/TA/PD) po měsících × platby přiřazené k měsíci (NO.RC u Bookingu, ruční OVR podle remittance). Rozhoduje kumulativní rozdíl.
- **Booking po rezervaci za celý rok** (SPS RC 12/25–10/26, `brokers/booking_sps_rc0..11.xlsx`, `booking_vouchers.json`) – opravný účet po dobropisu Booking vede jako duplicitu, ale původní zaplatí.
- **Carwiz International**: platíme jim (HR79 2360 0001 1026 5546 9) po odečtení našich pohledávek → list „Carwiz International"; úplný zápočet potřebuje jejich faktury VVP1 (e-maily accounting@carwiz.rent).

## Carwiz International (12/2026)
- Faktury Carwiz → RX: PDF v e-mailech accounting@carwiz.rent („<měsíc> Invoice 2026"), čísla N/VVP1/10001 (CZ i SK zvlášť); parsování `pdftotext -layout` → `brokers/cwi_invoices.json`.
- Kompenzace posílá Carwiz e-mailem (Anđa Hincak / Bruno Gajski): 04/2026, 05/2026, 08/2026, 10/2026 – seznam našich dokladů (Expedia/Carnect/Rentcars/Yolcu/BookingAgora) → `CWI_ZAPOCET` v recon.py, `build_cwi.py` páruje faktury × kompenzace × platby (účet Carwiz HR79 2360 0001 1026 5546 9).
- Booking RC 12_24 je chyba Bookingu – ignorovat.
- ČS EUR 2211702263 (PDF výpisy) → `parse_cs_eur.py` → `data/cs_eur_2026.json`; odtud platba Carwizu 21.4. (OTP HR96…), jinak jen platby EUR zákazníků.
- Terminály (GP i Comgate) se NEROZLIŠUJÍ podle pobočky – popis terminálu neodpovídá pobočce; párování v rámci entity CZ / SK.
- Comgate krok D: stejný čas ±20 min, jiná částka → „COMGATE – ROZDÍL ČÁSTKY". Platba + vratka téže částky v rezervaci bez GP → „Zrušeno v Renteonu".
- Booking REB25 = rabat za předchozí rok (smluvní srážka), ne dluh.
- Výstup „Chybejici platby smlouvy" (list + samostatné XLSX) – po zaměstnancích a smlouvách.

## Ověření „chybějících" karetních plateb podle ústřižků (`ustrizky/`)
1. V Chrome (Renteon CZ `/cs/api`, SK `/en/api`, přes Angular `$http`): `financeDocument/{id}` → BookingId → `booking/GetAttachedDocuments` → stáhnout fotky ústřižků (JSON s base64) do ~/Downloads.
2. `prep.py` + tesseract (psm 6/4/11) → `ocr/`, `parse_slips.py` → pole (terminál, karta, čas, částka).
3. `rematch.py` – 2. kolo párování: karta + částka s tolerancí překlepu, jiné datum, rozdělené platby, platby 30.11. (GP výpis končí 29.11.).
4. `slipconfirm.py` – potvrzení podle OCR ústřižku (karta/čas/terminál), `sheet.py` – náhledy ústřižků po dokladech pro ruční kontrolu.
5. `final_status.py` – ruční závěry z prohlídky ústřižků + finální stav → `brokers/missing_verified.json`; `build_xlsx.py` ho promítne do všech listů, `build_missing.py` udělá samostatný výpis po smlouvách.
Typické chyby v Renteonu: zapsaná karta z předautorizace místo karty, kterou se platilo; datum zápisu ≠ datum platby; překlep v číslicích; předautorizace zapsaná jako platba a nikdy nedokončená.

**Pozor (zjištěno 7. 12.):** přílohy v Renteonu jsou u jednotlivých *verzí* rezervace – stahovat ze všech verzí (`booking/getSimpleList` s `SearchText`=číslo rezervace → každé `Id` → `GetAttachedDocuments`). Fotky bývají i HEIC/DNG (pillow-heif, z DNG vytáhnout vložený JPEG).
Předautorizace se často dokončuje (PREAUTH COMPLETION) až při vrácení vozu, o dny až týdny později – párovat stejnou kartou do 60 dní před zápisem v Renteonu.
Převody (TA/BT) nedohledané v bance ověřit i proti GP: často jde o platbu kartou zapsanou jako převod, nebo o druhý zápis téže karetní platby.

## Stripe SK a platební odkazy (12/2026)
- SK Stripe (acct_1SHtVcLAUnOfAXsG) není v konektoru – platby se opíšou z dashboardu (Chrome, přepínač účtu → RX AUTO SK) do `data/stripe_sk_2026_manual.json` `[datum, částka, karta, rezervace, klient, stav]`; build_xlsx je páruje na Renteon STRIPE podle rezervace + částky (list „SK Stripe“).
- Stripe platby z Renteonu nesou metadata `BookingId`, `BookingNumber`, `TenantId` – Renteon pak doklad založí sám.
- Doplatky (chargebacky po dobropisu) posílat **odkazem z Renteonu**: rezervace → Odkazy → „Odkaz na online platbu“ (`online-checkin…/payment?Id=…`), částka = TotalLeftForPayment. Po zaplacení Renteon vystaví doklad automaticky. Ruční Stripe Payment Links doklad v Renteonu nezaloží.

## Brokeři – nevyfakturované a nezaplacené (`brokeri/`)
Data (do `data/`, mimo repo) stažená přes Angular `$http` v Renteonu a uložená přes Chrome download → `~/Downloads` → stage:
- `rnt_contracts_{cz,sk}_2026.json` – `booking/getSimpleSearchList` (BookingTypeIds=1, IsCancelled=false, DateTimeOutFrom/To ve formátu `dd.MM.yyyy.`, pageSize 500): Total, TotalPaid, AgencyName, IsClosed.
- `rnt_collective_{cz,sk}.json` – hromadné faktury `financeDocumentCollectiveInvoice/getSimpleList` + detail `/{id}` (položky = `FinanceDocumentId` zahrnutých faktur; ostatní pole položek jsou prázdná).
- `rnt_unbilled_{cz,sk}.json` – pro uzavřené smlouvy s Total > TotalPaid: `booking/{id}` (Services/ServicePrices) + `financeDocument/{id}` položky.
- `rnt_bookingdocs_{cz,sk}.json` – `financeDocument/getSimpleList?BookingNumber=` (filtr funguje, vrací i nezaplacené doklady).

Skripty: `build_collective2.py` (hromadné × platby; Booking podle RC měsíce + REB25, CarTrawler FIFO, Ofran zaokrouhlení), `build_notincoll.py` (faktury brokerům mimo hromadnou; otevřené smlouvy a vrácení po konci poslední hromadné = čeká), `build_unbilled.py` (nevyfakturované položky smluv – pokuty/škody/palivo…), `build_broker_report.py` → `Brokeri_nevyfakturovano_nezaplaceno_2026.xlsx`.
Poznámka: dlouhodobé smlouvy mají fakturu brokerovi už při výdeji, do hromadné jdou až po uzavření – nepočítat jako chybějící.

### Discover Cars × Travel Drive (od 1. 11. 2026)
Dvě samostatné firmy (ne přejmenování). Rezervace vytvořené od 1. 11. 2026 fakturovat Travel Drive GmbH (CHE-132.261.137, Grafenauweg 8, 6300 Zug; Renteon client CZ 429287, SK 184141), starší Discover Car Hire JSC (LV40103690968; CZ 1285, SK 4594). Discover posílá report s rozdělením (sloupec PartnerAgreement DCH/TD). `brokeri/split_discover_traveldrive.py` rozdělí odeslaný statement z Renteonu na dva.

**Pravidlo období:** hromadka za měsíc M = nájmy uzavřené do posledního dne M. Co propadlo (uzavřeno v M, ale není v hromadce M), jde do dalšího období (automatický úkol „Fakturace brokerů – 1. v měsíci“), nikdy zpětně do odeslané hromadky.

**Oprava faktury Discover → Travel Drive v Renteonu:** dokument → Akce → „Schválení (Celkový)“ → Potvrdit (vznikne APPR storno), pak `$state.go('finance.finance-document.edit',{financeDocumentId:0,bookingId:<poslední verze>,bookingItemPriceTypeId:1,financeDocumentTypeId:2,financeDocumentSubTypeId:<CZ 10 / SK 9>,currencyId:2})` → Potvrdit ×2 → Klient „Travel Drive GmbH | Zug | CHE-132.261.137 MWST“ → Uložit. Hromadka: getNew → getInvoices (filtr podle data vystavení, dateTo = dnešek) → IsSelected → POST save.

**11/26 provedeno 7. 12. 2026:** CZ PRG/26/4368, 4421, 4449 → storno 4676/4678/4680, nové 4677/4679/4681 → hromadka **INV/26/79** (440,54 €). SK 001/26/1272, 1284, 1355 → storno 1389/1391/1393, nové 1390/1392/1394 → hromadka **INV/26/36** (145,61 €). Discover dostal opravené výpisy INV/26/74 (832,42 €) a INV/26/34 (457,52 €); hromadky 74/34 v Renteonu nelze upravit, obsahují stornované faktury. Propadlé Travel Drive nájmy (uzavřené v 11, faktury vystavené rovnou na klienta Travel Drive, a protože TD neměl hromadku v 10, automatický úkol ho přeskočil) Erik nechal dovystavit hned: CZ **INV/26/80** (OSR/26/777, PRG/26/4532 – 205,94 €), SK **INV/26/37** (001/26/1315, 1333, 1336 – 155,35 €), odesláno Discover/TD 7. 12. (`brokeri/td_dovystaveni_11_26.py`). Travel Drive za 11/26 celkem CZ 646,48 €, SK 300,96 €.
Storna původních Discover faktur (CZ PRG/26/4676, 4678, 4680; SK 001/26/1389, 1391, 1393) jsou interně v hromadkách **CZ INV/26/81** a **SK INV/26/38** (záporné, Discoveru se neposílají) – vyrovnávají INV/26/74 a INV/26/34 na odeslané částky a nevyskočí v příští hromadce.
26-PRG-3072 (Booking): chybné datum vrácení opraveno Erikem 7. 12. (16. 10. 2026) – smlouva 210 €, broker PRG/26/4081 63,73 € v hromadce, zbývá jen pokuta 70,77 € (fakturuje se po úhradě klientem).
Otevřená TD smlouva 26-PRG-3282 (PRG/26/4509, 29,43 €, plán. vrácení 26. 11.) není uzavřená – nefakturováno, uzavřít v Renteonu.

**Kontrola brokerů 7. 12. 2026:** getInvoices pro všechny klienty hromadek CZ+SK (2025–11/2026) – kromě TD nic nefakturovaného s vrácením do 30. 11. (jen staré dobropisy CarTrawler 26-PRG-1048/448, Ofran 26-PRG-868). Agentury v rezervacích 2026 – žádný nový broker (CZ: Booking, Discover, Expedia, Enjoy, CarTrawler, Ofran, Rentcars BV, Carnect, BSP, Aurum, Zest, AE, TD; SK: MicronNexus, Discover, Aurum, BSP, CarTrawler, AE, TD). Rezervace bez agentury jsou POA (WEB, CJWL, CWPOA, ECRCUG, WLK, SFCUG – zaplaceno na místě).
