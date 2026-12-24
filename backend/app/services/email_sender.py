"""Pluggable Email Delivery Adapter (`console` or `smtp`) for v0.2 notifications (FR-09).

In plain words:
- In `console` mode (default for local dev/testing), emails are logged cleanly and stored
  in an in-memory ring buffer so automated tests can verify delivery with zero external setup.
- In `smtp` mode, emails are sent over SMTP/TLS using the credentials in `backend/.env`.
- Network/SMTP hiccups never crash core API requests: errors are logged and return `False`.
"""

import logging
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("lokapp.email")


@dataclass(frozen=True)
class SentEmailRecord:
    to_email: str
    subject: str
    body: str
    provider: str


RECENT_CONSOLE_EMAILS: list[SentEmailRecord] = []
_MAX_CONSOLE_BUFFER = 200


def clear_console_emails() -> None:
    """Clear the in-memory console email buffer (used by automated tests)."""
    RECENT_CONSOLE_EMAILS.clear()


class BaseEmailAdapter(ABC):
    @abstractmethod
    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        """Send an email notification and return True if accepted by the provider."""


class ConsoleEmailAdapter(BaseEmailAdapter):
    """Logs outgoing emails locally instead of requiring an external SMTP server."""

    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        RECENT_CONSOLE_EMAILS.append(
            SentEmailRecord(
                to_email=to_email,
                subject=subject,
                body=body,
                provider="console",
            )
        )
        if len(RECENT_CONSOLE_EMAILS) > _MAX_CONSOLE_BUFFER:
            del RECENT_CONSOLE_EMAILS[:-_MAX_CONSOLE_BUFFER]
        logger.info("[EMAIL:console] to=%s subject=%r", to_email, subject)
        return True


class SmtpEmailAdapter(BaseEmailAdapter):
    """Delivers UTF-8 emails over SMTP (with optional STARTTLS & auth)."""

    def send_email(self, to_email: str, subject: str, body: str) -> bool:
        if not settings.SMTP_HOST:
            logger.warning("EMAIL_PROVIDER is 'smtp' but SMTP_HOST is empty; skipping email.")
            return False

        msg = EmailMessage()
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as client:
                if settings.SMTP_USE_TLS:
                    client.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    client.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                client.send_message(msg)
            logger.info("[EMAIL:smtp] to=%s subject=%r", to_email, subject)
            return True
        except Exception as exc:
            logger.exception("Failed to send SMTP email to %s: %s", to_email, exc)
            return False


def get_email_adapter() -> BaseEmailAdapter:
    if settings.EMAIL_PROVIDER == "smtp":
        return SmtpEmailAdapter()
    return ConsoleEmailAdapter()
