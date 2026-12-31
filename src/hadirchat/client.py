import json
import random
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Optional, Tuple

from .errors import HadirError
from .signer import sign_request

VERSION = "0.2.0"
BASE_URL = "https://app.hadir.chat"

# transport(method, url, headers, body_bytes, timeout) -> (status, headers, body_bytes)
Transport = Callable[[str, str, Dict[str, str], Optional[bytes], float], Tuple[int, Dict[str, str], bytes]]


def _urllib_transport(method: str, url: str, headers: Dict[str, str], body: Optional[bytes], timeout: float):
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, dict(res.headers.items()), res.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read()


class Hadir:
    """The Hadir API v1 client.

    With a signing secret every call is signed; with an automation key («مفتاح الأتمتة», bearer
    only) pass no secret and nothing is signed::

        Hadir("hdr_live_…", "hsk_…")   # a signed key
        Hadir("hdr_live_…")            # an automation key

    Every write carries an Idempotency-Key and is retried on network errors, 409, 429 and 5xx
    with the SAME key, so a retry never runs twice.
    """

    def __init__(self, key: str, secret: Optional[str] = None, base_url: str = BASE_URL, max_retries: int = 3, timeout: float = 30.0,
                 transport: Optional[Transport] = None, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], int] = lambda: int(time.time())) -> None:
        from .commerce import Commerce
        from .messaging import Messaging
        from .accounting import Accounting

        self._key, self._secret = key, (secret or None)
        self._base_url = base_url.rstrip("/")
        self._max_retries, self._timeout = max_retries, timeout
        self._transport = transport or _urllib_transport
        self._sleep, self._clock = sleep, clock
        self.commerce = Commerce(self)
        self.messaging = Messaging(self)
        #: Invoices, balances and payments from the connected accounting systems; writes work for Odoo and ERPNext only.
        self.accounting = Accounting(self)

    def request(self, method: str, path: str, body: Any = None, query: Optional[Dict[str, Any]] = None,
                idempotency_key: Optional[str] = None) -> Dict[str, Any]:
        """One call (signed when the client has a secret). ``path`` is relative to /api/v1/hadir, e.g. "/commerce/orders/A-1001"."""
        method = method.upper()
        q = {k: v for k, v in (query or {}).items() if v is not None}
        full = "/api/v1/hadir" + path + ("?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote) if q else "")
        raw = "" if body is None else json.dumps(body, ensure_ascii=False, separators=(",", ":"))
        write = method in ("POST", "PUT", "PATCH")
        key = idempotency_key or ("sdk-python-" + secrets.token_hex(12) if write else None)
        attempts = max(1, self._max_retries + 1)
        attempt = 0
        while True:
            attempt += 1
            ts = str(self._clock())
            headers = {
                "Authorization": f"Bearer {self._key}", "Content-Type": "application/json", "Accept": "application/json",
                "User-Agent": f"hadir-python/{VERSION}",
            }
            # An automation key is bearer only; every other key signs each attempt.
            if self._secret:
                headers["X-Hadir-Timestamp"] = ts
                headers["X-Hadir-Signature"] = sign_request(self._secret, ts, method, full, raw)
            if key:
                headers["Idempotency-Key"] = key
            try:
                status, res_headers, res_body = self._transport(method, self._base_url + full, headers,
                                                                raw.encode("utf-8") if raw else None, self._timeout)
            except OSError as e:
                if attempt >= attempts:
                    raise HadirError("network", 0, f"Could not reach the Hadir API: {e}") from e
                self._sleep(self._backoff(attempt, None))
                continue
            if status < 400:
                return json.loads(res_body) if res_body else {}
            ra = {k.lower(): v for k, v in res_headers.items()}.get("retry-after", "")
            retry_after = int(ra) if str(ra).isdigit() else None
            if attempt < attempts and (status in (409, 429) or status >= 500):
                self._sleep(self._backoff(attempt, retry_after))
                continue
            try:
                err = (json.loads(res_body) or {}).get("error") or {}
            except ValueError:
                err = {}
            raise HadirError(str(err.get("code") or f"http_{status}"), status,
                             str(err.get("message") or err.get("message_en") or f"HTTP {status}"),
                             err.get("message_ar"), err.get("message_en"), err.get("details"), retry_after)

    @staticmethod
    def _backoff(attempt: int, retry_after: Optional[int]) -> float:
        if retry_after is not None:
            return float(min(retry_after, 60))
        return min(2 ** (attempt - 1), 30) + random.random() / 4
