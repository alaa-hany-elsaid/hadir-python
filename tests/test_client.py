import hashlib
import hmac
import json
import time
import unittest

from hadirchat import Hadir, HadirError, construct_event, sign_webhook, verify_webhook


def hm(secret, msg):
    return "sha256=" + hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, headers, body))
        nxt = self.responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


class ClientTest(unittest.TestCase):
    def test_signs_the_exact_bytes_it_sends(self):
        t = FakeTransport([(201, {}, b'{"order":{"id":"A-1001","status":"confirmed"}}')])
        answer = Hadir("hdr_test_key", "test-secret", transport=t).commerce.put_order(
            "A-1001", {"status": "confirmed", "customer": {"name": "سارة", "phone": "+966555000111"}})
        method, url, headers, body = t.calls[0]
        ts = headers["X-Hadir-Timestamp"]
        self.assertEqual(url, "https://app.hadir.chat/api/v1/hadir/commerce/orders/A-1001")
        self.assertEqual(headers["X-Hadir-Signature"], hm("test-secret", f"{ts}.PUT./api/v1/hadir/commerce/orders/A-1001.{body.decode()}"))
        self.assertIn("سارة", body.decode())
        self.assertTrue(headers["Idempotency-Key"].startswith("sdk-python-"))
        self.assertEqual(answer["order"]["status"], "confirmed")

    def test_query_signed_and_reads_have_no_key(self):
        t = FakeTransport([(200, {}, b'{"events":[]}')])
        Hadir("k", "test-secret", transport=t).commerce.commerce_events(limit=10)
        _, url, headers, _ = t.calls[0]
        self.assertTrue(url.endswith("/api/v1/hadir/commerce/events?limit=10"))
        self.assertEqual(headers["X-Hadir-Signature"], hm("test-secret", f"{headers['X-Hadir-Timestamp']}.GET./api/v1/hadir/commerce/events?limit=10."))
        self.assertNotIn("Idempotency-Key", headers)

    def test_retries_keep_the_key_and_sign_again(self):
        clock = iter(range(1700000000, 1700000010))
        t = FakeTransport([ConnectionResetError("reset"), (503, {}, b"{}"), (429, {"Retry-After": "1"}, b"{}"), (200, {}, b"{}")])
        Hadir("k", "s", transport=t, sleep=lambda s: None, clock=lambda: next(clock)).commerce.put_order("A-1", {"status": "shipped"}, "order-A-1-v2")
        self.assertEqual(len(t.calls), 4)
        self.assertEqual({c[2]["Idempotency-Key"] for c in t.calls}, {"order-A-1-v2"})
        self.assertEqual(len({c[2]["X-Hadir-Signature"] for c in t.calls}), 4)

    def test_refusals_raise_without_retrying_4xx(self):
        t = FakeTransport([(422, {}, json.dumps({"error": {"code": "outside_window", "message": "x", "message_en": "The reply window has closed.", "details": {"conversation_id": 1842}}}).encode())])
        with self.assertRaises(HadirError) as ctx:
            Hadir("k", "s", transport=t).messaging.send_message({"conversation_id": 1842, "text": "مرحبا"})
        self.assertEqual(ctx.exception.code, "outside_window")
        self.assertEqual(ctx.exception.status, 422)
        self.assertEqual(ctx.exception.details, {"conversation_id": 1842})
        self.assertEqual(len(t.calls), 1)

    def test_webhook_verification(self):
        body = '{"event":"order.cod_confirmed","data":{"note":"تم"}}'
        ts = str(int(time.time()))
        sig = sign_webhook("cb", ts, body)
        self.assertTrue(verify_webhook(body, ts, sig, "cb"))
        self.assertTrue(verify_webhook(body.encode(), ts, sig, "cb"))
        self.assertFalse(verify_webhook(body + " ", ts, sig, "cb"))
        old = str(int(ts) - 600)
        self.assertFalse(verify_webhook(body, old, sign_webhook("cb", old, body), "cb"))
        self.assertEqual(construct_event(body, ts, sig, "cb")["event"], "order.cod_confirmed")
        with self.assertRaises(HadirError):
            construct_event(body, ts, "sha256=00", "cb")


if __name__ == "__main__":
    unittest.main()
