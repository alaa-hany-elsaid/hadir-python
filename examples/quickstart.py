# python3 examples/quickstart.py   (HADIR_KEY and HADIR_SECRET in the environment)
import os

from hadirchat import BASE_URL, Hadir, HadirError

hadir = Hadir(os.environ.get("HADIR_KEY", ""), os.environ.get("HADIR_SECRET", ""), base_url=os.environ.get("HADIR_BASE_URL", BASE_URL))
try:
    print(hadir.commerce.commerce_ping())
    print(hadir.commerce.put_order("A-1001", {
        "number": "A-1001", "status": "processing", "currency": "SAR", "totals": {"total": "120.00"},
        "payment": {"method": "cod", "status": "unpaid"},
        "customer": {"id": "c-9", "name": "سارة العتيبي", "phone": "+966555000111"},
        "items": [{"id": "l1", "name": "عطر عود ملكي 100 مل", "quantity": 1, "price": "100.00"}],
    }, idempotency_key="order-A-1001-v1"))
except HadirError as e:
    raise SystemExit(f"{e.status} {e.code}: {e.message}")
