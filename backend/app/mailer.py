"""Test-only delivery. The recipient is always the configured test inbox; there is no way to pass another one."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from app.config import Settings


def build_message(settings: Settings, subject: str, body: str, intended_for: str) -> EmailMessage:
    msg = EmailMessage()
    msg["To"] = settings.test_inbox
    msg["From"] = settings.smtp_from or settings.test_inbox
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


def deliver(settings: Settings, msg: EmailMessage) -> tuple[str, str | None]:
    """Return (status, error). status: captured | delivered | failed | unknown (never retried automatically)."""
    if settings.mail_transport == "capture":
        return "captured", None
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
