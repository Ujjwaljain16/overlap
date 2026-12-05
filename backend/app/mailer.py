"""Test-only delivery. The recipient is the user's own address, decided on the server (auth.recipient_for):
TEST_INBOX locally, the signed-in user's confirmed email when hosted. A founder's address is never a recipient."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

import httpx

from app.config import Settings


def build_message(settings: Settings, subject: str, body: str, intended_for: str, to: str) -> EmailMessage:
    msg = EmailMessage()
    msg["To"] = to
    msg["From"] = settings.smtp_from or to
    msg["Subject"] = f"[TEST] {subject}"
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="overlap.local")
    msg["X-Overlap-Intended-For"] = intended_for
    msg.set_content(f"[TEST: intended for {intended_for}. Overlap only ever delivers to your own test inbox.]\n\n"
                    f"{body}\n")
    return msg


# Errors that mean the server definitely did not accept the message.
REFUSED = (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused,
           smtplib.SMTPDataError, smtplib.SMTPHeloError, smtplib.SMTPNotSupportedError)


BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def deliver(settings: Settings, msg: EmailMessage, transport: str | None = None,
            http: httpx.BaseTransport | None = None) -> tuple[str, str | None]:
    """Return (status, error). status: captured | delivered | failed | unknown (never retried automatically)."""
    transport = transport or settings.mail_transport
    if transport == "capture":
        return "captured", None
    if transport == "brevo":
        return _brevo(settings, msg, http)
    if not settings.smtp_user or not settings.smtp_password:
        return "failed", "SMTP_USER and SMTP_PASSWORD must be set in .env for the smtp transport"
    stage = "connect"
    try:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            stage = "login"
            smtp.login(settings.smtp_user, settings.smtp_password)
            stage = "send"
            smtp.send_message(msg)
        return "delivered", None
    except REFUSED as exc:
        return "failed", f"{stage}: {exc.__class__.__name__}: {exc}"
    except (TimeoutError, OSError, smtplib.SMTPException) as exc:
        # Before the send step nothing was handed over; during it we can't tell, so say so.
        return ("failed" if stage != "send" else "unknown"), f"{stage}: {exc.__class__.__name__}: {exc}"


def _brevo(settings: Settings, msg: EmailMessage, http: httpx.BaseTransport | None) -> tuple[str, str | None]:
    """Brevo's HTTPS API, for hosts that block outbound SMTP. The recipient is the one build_message was given."""
    name, sender = parseaddr(settings.smtp_from)
    if not settings.brevo_api_key or not sender:
        return "failed", "BREVO_API_KEY and MAIL_FROM must be set for the brevo transport"
    payload = {
        "sender": {"email": sender, "name": name or "Overlap"},
        "to": [{"email": parseaddr(msg["To"])[1]}],
        "subject": msg["Subject"],
        "textContent": msg.get_content(),
        "headers": {"X-Overlap-Intended-For": msg["X-Overlap-Intended-For"]},
    }
    try:
        with httpx.Client(transport=http, timeout=20) as client:
            r = client.post(BREVO_URL, json=payload, headers={"api-key": settings.brevo_api_key})
    except httpx.ConnectTimeout as exc:
        return "failed", f"brevo: {exc.__class__.__name__}: {exc}"
    except httpx.TimeoutException as exc:
        # The request may have reached Brevo before the reply was lost: can't tell, so say so.
        return "unknown", f"brevo: {exc.__class__.__name__}: {exc}"
    except httpx.HTTPError as exc:
        return "failed", f"brevo: {exc.__class__.__name__}: {exc}"
    if r.status_code in (201, 202):
        return "delivered", None
    try:
        detail = r.json().get("message") or r.text
    except ValueError:
        detail = r.text
    return ("unknown" if r.status_code >= 500 else "failed"), f"brevo {r.status_code}: {detail[:300]}"
