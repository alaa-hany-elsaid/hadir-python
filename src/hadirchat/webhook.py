import hmac
import json
import time
from typing import Any, Dict, Optional, Union

from .errors import HadirError
from .signer import sign_webhook

TOLERANCE_SECONDS = 300


def verify_webhook(raw_body: Union[str, bytes], timestamp: Optional[str], signature: Optional[str], secret: str,
                   tolerance: int = TOLERANCE_SECONDS, now: Optional[int] = None) -> bool:
    """Verify a callback or event from Hadir. Use the raw body exactly as received."""
    if not timestamp or not signature or not timestamp.isdigit():
        return False
    if abs((now if now is not None else int(time.time())) - int(timestamp)) > tolerance:
        return False
    body = raw_body.decode("utf-8") if isinstance(raw_body, bytes) else raw_body
    return hmac.compare_digest(sign_webhook(secret, timestamp, body), signature)


def construct_event(raw_body: Union[str, bytes], timestamp: Optional[str], signature: Optional[str], secret: str,
                    tolerance: int = TOLERANCE_SECONDS) -> Dict[str, Any]:
    """Verify, then parse. Drop repeats by the ``X-Hadir-Delivery`` header."""
    if not verify_webhook(raw_body, timestamp, signature, secret, tolerance):
        raise HadirError("signature_invalid", 401, "The webhook signature does not match.")
    try:
        return json.loads(raw_body)
    except ValueError:
        raise HadirError("invalid_json", 400, "The webhook body is not valid JSON.") from None
