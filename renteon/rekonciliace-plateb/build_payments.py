#!/usr/bin/env python3
"""Renteon 'Finance documents overview' XLSX -> payments JSON (Payments + Finance documents, join přes FinanceDocumentId).
Použití: python3 build_payments.py Finance-documents.xlsx data/payments_cz_merged.json
"""
import openpyxl, json, sys
FIELDS_P = ['FinanceDocumentId','FinanceDocumentNumber','FinanceDocumentTypeCode','FinanceDocumentSubTypeCode','FinanceDocumentPaymentId',
            'PaymentTypeCode','PaymentDate','CurrencyCode','Amount','AmountDomestic','CreditCardTypeCode','CreditCardAutorizationNumber',
            'PosCode','Pos','PosOwner','RetrievalReferenceNumber','PreauthorizationCode','CompanyAccountNumber','TransactionId','UserCharged','CreditCardNumber','OfficeCode']
FIELDS_F = ['FinanceDocumentId','BookingNumber','BookingSourceCode','BookingVoucherNumber','PartnerId','Partner','User','Client','ClientTypeName','Remark','CreationTime']
src, out_path = sys.argv[1], sys.argv[2]
wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
fr = list(wb['Finance documents'].iter_rows(values_only=True)); h = fr[6]; ix = {n: i for i, n in enumerate(h) if n in FIELDS_F}
fd = {row[ix['FinanceDocumentId']]: {k: row[i] for k, i in ix.items() if k != 'FinanceDocumentId'} for row in fr[7:] if row[ix['FinanceDocumentId']] is not None}
pr = list(wb['Payments'].iter_rows(values_only=True)); h = pr[6]; px = {n: i for i, n in enumerate(h) if n in FIELDS_P}
out = []
for row in pr[7:]:
    if row[px['FinanceDocumentId']] is None: continue
    e = {k: row[i] for k, i in px.items()}; e.update(fd.get(e['FinanceDocumentId'], {}))
    for k in ('PaymentDate', 'CreationTime'):
        if e.get(k) is not None and hasattr(e[k], 'isoformat'): e[k] = e[k].isoformat()
    cn = (e.get('CreditCardNumber') or '').replace(' ', '')
    e['CardLast4'] = cn[-4:] if cn[-4:].isdigit() else None
    out.append(e)
json.dump(out, open(out_path, 'w'), ensure_ascii=False, default=str)
print(len(out), 'plateb')
