# Hadir Chat Python SDK

Official Python SDK for the [Hadir Chat API v1](https://hadir.chat/en/developers): commerce (your own store or system)
and messaging (automation). It signs every request, retries writes safely with the same `Idempotency-Key`, and verifies
the callbacks and events Hadir sends you. Standard library only (Python 3.10+); typed with `TypedDict` models.

- Docs: <https://hadir.chat/en/developers> (Arabic: <https://hadir.chat/ar/developers>)
- Contract: `spec/hadir-v1.openapi.yaml` (the frozen `api-v1` contract; methods and models are generated from it)

## Install

```bash
pip install hadirchat
```

## Use

```python
import os
from hadirchat import Hadir

hadir = Hadir(os.environ["HADIR_KEY"], os.environ["HADIR_SECRET"])

hadir.commerce.commerce_ping()

hadir.commerce.put_order("A-1001", {
    "status": "processing",
    "payment": {"method": "cod", "status": "unpaid"},
    "customer": {"name": "سارة العتيبي", "phone": "+966555000111"},
    "items": [{"name": "عطر عود ملكي 100 مل", "quantity": 1, "price": "100.00"}],
}, idempotency_key="order-A-1001-v1")

hadir.messaging.send_message({"conversation_id": 1842, "text": "أهلًا سارة، طلبك خرج للتوصيل اليوم."})
```

## Accounting

Read invoices, balances and payments from the accounting systems connected to Hadir (Odoo, ERPNext, Daftra, Qoyod, Zoho Books) with an **accounting** key, and record a payment on an invoice with a write key. **Writes work for Odoo and ERPNext only, for now.**

```python
connections = hadir.accounting.list_accounting_connections()["connections"]
odoo = next(c for c in connections if c["system"] == "odoo")
customer = hadir.accounting.find_accounting_customers(odoo["id"], phone="+966555000111")["customers"][0]
balance = hadir.accounting.get_accounting_balance(odoo["id"], customer["id"])["balance"]

# Always pass your own idempotency key for a payment, and reuse it on a retry:
# a 503 system_unavailable means it may have been written.
hadir.accounting.record_accounting_payment(odoo["id"], "INV/2026/00013",
    {"amount_minor": 35000, "currency": "SAR", "reference": "FT2612300001"}, "bank-FT2612300001")
```

Docs: <https://hadir.chat/en/developers/accounting>

## Errors

Refusals raise `HadirError`. Branch on `e.code` (`validation_failed`, `outside_window`, `template_daily_cap`, …);
`e.details`, `e.message_ar`, `e.message_en` and `e.retry_after` carry the rest. Every code:
<https://hadir.chat/en/developers/errors>.

## Retries

Writes always carry an `Idempotency-Key` (yours, or one per call). Network errors, `409`, `429` and `5xx` are retried up
to 3 times (`max_retries`), with growing waits and `Retry-After`, signed again each time with the same key.

## Webhooks

```python
from hadirchat import construct_event

event = construct_event(request.get_data(), request.headers.get("X-Hadir-Timestamp"),
                        request.headers.get("X-Hadir-Signature"), os.environ["HADIR_WEBHOOK_SECRET"])
# Drop repeats by request.headers["X-Hadir-Delivery"].
```

## بالعربية

مكتبة رسمية لواجهة حاضر البرمجية (الإصدار الأول): التجارة (متجرك أو نظامك الخاص) والمراسلة (الأتمتة) والمحاسبة (الفواتير والأرصدة والدفعات؛ الكتابة حاليًا في Odoo وERPNext فقط). توقّع كل استدعاء،
وتعيد محاولة عمليات الكتابة بأمان بقيمة `Idempotency-Key` نفسها، وتتحقق من الإشعارات الراجعة والأحداث التي يرسلها حاضر.

- التوثيق بالعربية: <https://hadir.chat/ar/developers>
- كل رموز الأخطاء وطريقة حلها: <https://hadir.chat/ar/developers/errors>

## License

MIT
