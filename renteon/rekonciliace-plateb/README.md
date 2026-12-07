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
