"""Hadir API v1 signatures."""
import hashlib
import hmac


def sign_request(secret: str, timestamp: str, method: str, path_with_query: str, body: str) -> str:
    """sha256=hex(HMAC-SHA256(signing_secret, "{timestamp}.{METHOD}.{path?query}.{raw body}"))"""
    msg = f"{timestamp}.{method.upper()}.{path_with_query}.{body}".encode("utf-8")
    return "sha256=" + hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def sign_webhook(secret: str, timestamp: str, body: str) -> str:
    """sha256=hex(HMAC-SHA256(webhook_secret, "{timestamp}.{raw body}"))"""
    return "sha256=" + hmac.new(secret.encode("utf-8"), f"{timestamp}.{body}".encode("utf-8"), hashlib.sha256).hexdigest()
