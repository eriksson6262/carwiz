# Dovystaveni propadlych Travel Drive najmu 11/26 (Erik 7.12.2026) – dodatecne hromadky INV/26/80 (CZ) a INV/26/37 (SK)
import importlib.util,sys
src=open('build_split.py').read().split('DCH=[')[0]  # jen funkce
exec(src)
TD=['Travel Drive GmbH','Grafenauweg 8, 6300 Zug, Switzerland','CHE-132.261.137']
CZ=[["PRG/26/4532","D015716660-TPGS","26-PRG-3355","24.11.2026. 11:24","24.11.2026. 11:00","25.11.2026. 16:00",12.1,"EUR"],
    ["OSR/26/777","D015659648-AVTT","26-OSR-465","28.11.2026. 10:02","16.11.2026. 13:52","25.11.2026. 14:51",193.84,"EUR"]]
SK=[["001/26/1315","D015635574-MN6B","26-001-1275","20.11.2026. 17:18","17.11.2026. 14:56","20.11.2026. 15:00",43.54,"EUR"],
    ["001/26/1336","D015649841-2S3W","26-001-1289","26.11.2026. 14:43","16.11.2026. 10:00","25.11.2026. 10:00",84.13,"EUR"],
    ["001/26/1333","D015697209-ULLV","26-001-1327","26.11.2026. 14:03","21.11.2026. 22:00","26.11.2026. 14:03",27.68,"EUR"]]
print(build('orig_cz.xlsx','out/TD_CZ_INV-26-80-11-26.xlsx','Collective invoices INV 26 80','Issue date: 07.12.2026. (supplementary statement 11/26)',CZ,TD))
print(build('orig_sk.xlsx','out/TD_SK_INV-26-37-11-26.xlsx','Collective invoices INV 26 37','Issue date: 07.12.2026. (supplementary statement 11/26)',SK,TD))
