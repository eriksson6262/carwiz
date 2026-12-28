# Kontrola škod účtovaných HAVEXem při vrácení vozu (dle metodiky DEKRA)

Zdroj limitů: DEKRA „Katalog norem opotřebení“ (PDF od Erika, 12/2026). Katalog řeší jen akceptovatelnost, ne ceny.

## Limity – co je AKCEPTOVATELNÉ (nemá se účtovat)
| Díl | Limit |
|---|---|
| Lak – škrábanec na základovou vrstvu | do 25 mm, ne na základní materiál, max 5 / díl |
| Lak – škrábanec v krycím laku | do 85 mm, zcela odstranitelný leštěním |
| Lak – odletující kamení | dent do 5 mm, max 5 na kruh Ø 25 mm |
| Lak – hrany dílů | poškození na základovou vrstvu bez koroze a bez deformace hrany |
| Panely – deformace | do Ø 25 mm, BEZ poškození laku, max 2 / díl |
| Nelakovaný plast (nárazník, zrcátko, lišty) | škrábanec do 85 mm bez ztenčení/deformace; vryp do 25 mm jen na spodku nárazníku a ochranných lištách; bez prasklin |
| Čelní sklo | žádný štěp; abraze max 10 dentů na Ø 25 mm |
| Světlomety | škrábance bez vlivu na funkci a vzhled, bez prasklin |
| Pneu | letní min. 1,6 mm, zimní min. 4,0 mm; bok bez poškození a boulí |
| Al i ocelové disky | škrábanec do 25 mm, žádná stopa po obrubníku ani deformace |
| Kryty kol | škrábance v jakémkoli rozsahu; ne praskliny, deformace, chybějící |
| Sedadla | bez fleků, prasklin, propálení; povrchové stopy na předních vnějších opěradlech OK |
| Interiér – znečištění | jen to, co jde odstranit nasucho (vysátí, prach); tepování a psí chlupy ne |
| Zavazadlový prostor | jen povrchové škrábance na zadním čele |
| Karoserie | vůz musí být vrácen umytý |
| Servis | přejetí intervalu max 2 000 km |

## Postup
1. Najdi v mailu od Beyra 3 dokumenty: Protokol o vrácení (ceny), ProtokolKontroly_<VIN> (CarBack, fotky s měřidlem), Doklad 5/RRRR/xxxx (faktura).
2. Fotky poškození: `pdfimages -j`, zvětšit a měřit podle STUPNICE na měřidle (25 / 50 / 100 mm), ne podle otvoru – ten je větší než 25 mm.
3. Každou položku porovnej s limity. Varovné signály ve prospěch RX Auto:
   - způsob opravy jen „Vyrovnání“ (bez retuše) = lak není poškozený → do 25 mm akceptovatelné,
   - způsob opravy „rozleštění“ = jde vyleštit → do 85 mm akceptovatelné,
   - na fotce není měřidlo = rozměr není doložený.
4. Porovnej fakturu s protokolem a s tím, co Beyr slíbil v mailu (ceny „až po vyčíslení servisu“ → chtít kalkulaci/fakturu servisu).
5. Zkontroluj, jestli už RX Auto protokol nepodepsalo – podpis bez výhrady pozici oslabuje. Kontrolovat PŘED podpisem.

Pozn.: měřidlo na fotkách CarBack má pro škrábance hodnoty 50 a 100 mm, katalog uvádí 25 a 85 mm → existuje novější, mírnější verze; ptát se, která platí.

## Hromadná kontrola (`hromadna-kontrola/`)
Použito 23. 12. 2026 na 73 vozidel. Výstup: artefakt „Kontrola vratek HAVEX“ + xlsx na Drive `vystupy/Kontrola vratek HAVEX 2026-12-23.xlsx`.
1. PDF z mailů ulož jako `pdf/<RZ>_P.pdf` (protokol o vrácení) a `pdf/<RZ>_K.pdf` (ProtokolKontroly). ID příloh ber jen z výpisu `thread`, nikdy je neodhaduj.
2. `photos.py` vytáhne fotky škod. Fotka patří k popisku POD ní; text má nezlomitelné mezery.
3. Verdikty zapiš do `verdikty.py` (není v repu, záloha na Drive `vystupy/`): N neúčtovat, S sporné, O oprávněné, X neposouzeno; opora M měřidlo, F odhad, P pravidlo, C chybí fotka.
4. `build.py` spojí verdikty s cenami a ohlásí každý nesoulad součtu s dokladem. `match.py` přiřadí fotky k položkám.
5. `export_web.py` + `sablona.html` = stránka (čísla v textu šablony jsou napevno, při novém období přepsat), `export_xlsx.py` = tabulka.

Další pravidla katalogu: v motorovém prostoru není přípustné žádné poškození dílu; odřené hrany dílů bez koroze a deformace jsou v pořádku.
Lhůta na námitky: 5 pracovních dnů od zaslání protokolu, před podpisem.
Do výstupu, který může jít HAVEXu, nepatří nic o přefakturaci zákazníkům RX Auto.

## Smlouva a druhé kolo (28. 12. 2026)
- Rámcová smlouva č. 01/2020 ze 7. 5. 2020 (CAR CLUB s.r.o. = dnes HAVEX Mobility, stejné IČO; mail 17. 9. 2026) má v **příloze č. 4** vlastní limity: poškození < 24 mm, škrábanec < 100 mm vyleštitelný, nárazník < 85 × 55 mm. Počet podle stáří a km: do 12 měsíců a 60 000 km jen 1 na díl a 2 na vůz.
- Příloha č. 4 je v něčem přísnější než DEKRA: počet poškození a čištění (nutné vyčištění platí uživatel). U „vysátí“ se proto opírat o katalog DEKRA, ne o smlouvu.
- VOP čl. VI odst. 2: při neshodě o stavu vozu rozhoduje nezávislý znalec, platí strana, která neměla pravdu. Rámcovou smlouvu může uživatel vypovědět až po ukončení všech smluv na jednotlivá vozidla.
- Srovnání s konkurencí: Jičín 33 vozů (do 5. 11. 2026) 54 938 Kč = 1 665 Kč/vůz, zdroj `acjc-skody/zpracovane.csv`; HAVEX 73 vozů 9 686 Kč/vůz bez km.
- Nepoužívat proti HAVEXu: průvodce UniCredit (přísnější), Arval (přísnější u vozů do 12 měsíců a 30 000 km), průměr VWFS na zákazníka (vyšší než HAVEX).
- `priloha_havex.py` = tabulka pro HAVEX (jen položky N a S, bez zákazníků) a koláž fotek; vstup `out4.json` je v záloze na Drive.
