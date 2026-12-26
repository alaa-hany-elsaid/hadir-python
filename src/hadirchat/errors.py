from typing import Any, Dict, Optional


class HadirError(Exception):
    """A refusal from the Hadir API (or a network failure after the retries).

    Branch on ``code`` (e.g. ``validation_failed``, ``outside_window``), never on the message.
    """

    def __init__(self, code: str, status: int, message: str, message_ar: Optional[str] = None,
                 message_en: Optional[str] = None, details: Optional[Dict[str, Any]] = None,
                 retry_after: Optional[int] = None) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message
        self.message_ar = message_ar
        self.message_en = message_en
        self.details = details
        self.retry_after = retry_after
