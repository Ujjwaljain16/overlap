import dataclasses
import json

import httpx

from app.config import load_settings
from app.mailer import build_message, deliver


def settings(**overrides):
    base = {"mail_transport": "brevo", "brevo_api_key": "test-key", "smtp_from": "Overlap <tests@example.com>"}
    return dataclasses.replace(load_settings(), **{**base, **overrides})


def message(s):
    return build_message(s, "Hello", "Body text", intended_for="founder@realcompany.com", to="me@example.com")


def brevo(status, body=None, raises=None):
    seen = []

    def handler(request):
        seen.append(request)
        if raises:
            raise raises
        return httpx.Response(status, json=body if body is not None else {})

    return httpx.MockTransport(handler), seen


def test_brevo_sends_only_to_the_test_recipient():
    s = settings()
    mock, seen = brevo(201, {"messageId": "<abc@relay>"})
    assert deliver(s, message(s), http=mock) == ("delivered", None)
    req = seen[0]
    assert str(req.url) == "https://api.brevo.com/v3/smtp/email" and req.headers["api-key"] == "test-key"
    sent = json.loads(req.content)
    assert sent["to"] == [{"email": "me@example.com"}]
    assert sent["sender"] == {"email": "tests@example.com", "name": "Overlap"}
    assert sent["subject"] == "[TEST] Hello"
    assert "Body text" in sent["textContent"] and "founder@realcompany.com" in sent["textContent"]
    assert sent["headers"] == {"X-Overlap-Intended-For": "founder@realcompany.com"}
    assert "founder@realcompany.com" not in json.dumps(sent["to"])


def test_brevo_refusal_is_a_clear_failure():
    s = settings()
    mock, _ = brevo(400, {"code": "unauthorized", "message": "Key not found"})
    status, error = deliver(s, message(s), http=mock)
    assert status == "failed" and "400" in error and "Key not found" in error


def test_brevo_unreachable_is_failed_but_a_lost_reply_is_unknown():
    s = settings()
    mock, _ = brevo(0, raises=httpx.ConnectError("no route"))
    assert deliver(s, message(s), http=mock)[0] == "failed"
    mock, _ = brevo(0, raises=httpx.ConnectTimeout("slow to connect"))
    assert deliver(s, message(s), http=mock)[0] == "failed"
    mock, _ = brevo(0, raises=httpx.ReadTimeout("slow"))
    assert deliver(s, message(s), http=mock)[0] == "unknown"


def test_brevo_needs_a_key_and_a_sender():
    s = settings(brevo_api_key="")
    assert deliver(s, message(s))[1] == "BREVO_API_KEY and MAIL_FROM must be set for the brevo transport"
    s = settings(smtp_from="")
    assert deliver(s, message(s))[0] == "failed"


def test_capture_never_calls_brevo():
    s = settings()
    mock, seen = brevo(201)
    assert deliver(s, message(s), "capture", http=mock) == ("captured", None)
    assert seen == []
