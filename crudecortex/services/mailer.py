"""Contact-form delivery through Gmail SMTP.

Setup (one-off, done by the site owner)
---------------------------------------
1. Turn on 2-Step Verification for the Gmail account.
2. Create an *App password*: https://myaccount.google.com/apppasswords
3. Provide ``GMAIL_USER`` and ``GMAIL_APP_PASSWORD`` (and optionally
   ``CONTACT_RECIPIENT``) as environment variables or Streamlit secrets.

Security controls implemented here
----------------------------------
* strict validation + length limits; CR/LF rejected in every header field
  (header-injection protection)
* messages are built with ``email.message.EmailMessage`` (never string-glued)
* TLS-verified SMTP over SSL (port 465), 20-second timeout
* per-session and process-wide rate limiting
* the SMTP password is never logged or shown; users only see generic errors
* auto-acknowledgement e-mails are OFF by default (they could be abused to
  spam third parties with a victim's address)
"""
from __future__ import annotations

import html
import logging
import re
import smtplib
import ssl
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formataddr

from crudecortex.config import APP_NAME, MailSettings, VERSION

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
CATEGORIES = ["Job opportunity / hiring", "Collaboration / project", "Feedback on the platform",
              "Bug report", "Data or methodology question", "Other"]
LIMITS = {"name": 80, "email": 254, "subject": 120, "message_min": 20, "message_max": 4000}


@dataclass
class ContactMessage:
    name: str
    email: str
    category: str
    subject: str
    message: str


@dataclass
class SendResult:
    ok: bool
    code: str                    # ok | invalid | not_configured | rate_limited | auth | network | error
    user_message: str
    errors: list = field(default_factory=list)


def _clean(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text or "").strip()


def validate(msg: ContactMessage) -> list[str]:
    errs: list[str] = []
    name, email, subject, body = (_clean(msg.name), _clean(msg.email),
                                  _clean(msg.subject), _clean(msg.message))
    if not name:
        errs.append("Please enter your name.")
    elif len(name) > LIMITS["name"]:
        errs.append(f"Name must be at most {LIMITS['name']} characters.")
    if not email or len(email) > LIMITS["email"] or not EMAIL_RE.match(email):
        errs.append("Please enter a valid e-mail address.")
    if not subject:
        errs.append("Please enter a subject.")
    elif len(subject) > LIMITS["subject"]:
        errs.append(f"Subject must be at most {LIMITS['subject']} characters.")
    if len(body) < LIMITS["message_min"]:
        errs.append(f"Message must be at least {LIMITS['message_min']} characters.")
    elif len(body) > LIMITS["message_max"]:
        errs.append(f"Message must be at most {LIMITS['message_max']} characters.")
    for label, val in (("name", msg.name), ("e-mail", msg.email), ("subject", msg.subject)):
        if "\r" in (val or "") or "\n" in (val or ""):
            errs.append(f"The {label} field cannot contain line breaks.")
    return errs


# ------------------------------------------------------------------ rate limit
class RateLimiter:
    """Sliding-window limiter, thread-safe, keyed by an arbitrary string."""

    def __init__(self, max_events: int, window_s: float):
        self.max_events, self.window_s = max_events, window_s
        self._events: dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._events.setdefault(key, deque())
            while q and now - q[0] > self.window_s:
                q.popleft()
            if len(q) >= self.max_events:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


SESSION_LIMIT = RateLimiter(max_events=3, window_s=600)      # 3 messages / 10 min / session
GLOBAL_LIMIT = RateLimiter(max_events=30, window_s=3600)     # 30 messages / hour / process


# ------------------------------------------------------------------ building
def build_owner_email(msg: ContactMessage, settings: MailSettings) -> EmailMessage:
    name, email = _clean(msg.name), _clean(msg.email)
    subject = _clean(msg.subject)
    body = _clean(msg.message)
    m = EmailMessage()
    m["From"] = formataddr((f"{APP_NAME} contact form", settings.user or ""))
    m["To"] = settings.recipient
    m["Reply-To"] = formataddr((name, email))
    m["Subject"] = f"[{APP_NAME}] {msg.category}: {subject}"[:200]
    m.set_content(
        f"New message via the {APP_NAME} contact form (v{VERSION})\n"
        f"{'-' * 56}\nName:     {name}\nE-mail:   {email}\nCategory: {msg.category}\n"
        f"Subject:  {subject}\n{'-' * 56}\n\n{body}\n")
    m.add_alternative(
        "<html><body style='font-family:Arial,sans-serif;color:#1A2733'>"
        f"<h3 style='color:#C2571B'>New message via the {html.escape(APP_NAME)} contact form</h3>"
        f"<table cellpadding='4'><tr><td><b>Name</b></td><td>{html.escape(name)}</td></tr>"
        f"<tr><td><b>E-mail</b></td><td>{html.escape(email)}</td></tr>"
        f"<tr><td><b>Category</b></td><td>{html.escape(msg.category)}</td></tr>"
        f"<tr><td><b>Subject</b></td><td>{html.escape(subject)}</td></tr></table>"
        f"<hr><div style='white-space:pre-wrap'>{html.escape(body)}</div>"
        "<hr><small>Hit <b>Reply</b> to answer the sender directly.</small></body></html>",
        subtype="html")
    return m


def build_ack_email(msg: ContactMessage, settings: MailSettings) -> EmailMessage:
    m = EmailMessage()
    m["From"] = formataddr((APP_NAME, settings.user or ""))
    m["To"] = _clean(msg.email)
    m["Subject"] = f"We received your message — {APP_NAME}"
    m.set_content(f"Hi {_clean(msg.name)},\n\nThanks for getting in touch. Your message "
                  f"(\"{_clean(msg.subject)}\") reached us and you'll get a reply soon.\n\n— {APP_NAME}\n")
    return m


# ------------------------------------------------------------------ sending
def _smtp_send(settings: MailSettings, messages: list[EmailMessage]) -> None:
    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL(settings.host, settings.ssl_port, context=ctx, timeout=20) as server:
        server.login(settings.user, settings.app_password)
        for m in messages:
            server.send_message(m)


def send_contact_email(msg: ContactMessage, settings: MailSettings,
                       session_key: str = "anon") -> SendResult:
    errs = validate(msg)
    if errs:
        return SendResult(False, "invalid", "Please fix the highlighted problems.", errs)
    if not settings.configured:
        return SendResult(False, "not_configured",
                          "E-mail delivery isn't configured on this deployment yet.")
    if not SESSION_LIMIT.allow(session_key) or not GLOBAL_LIMIT.allow("global"):
        return SendResult(False, "rate_limited",
                          "Too many messages in a short time — please try again in a few minutes.")
    try:
        batch = [build_owner_email(msg, settings)]
        if settings.send_ack:
            batch.append(build_ack_email(msg, settings))
        _smtp_send(settings, batch)
        log.info("contact message delivered (category=%s)", msg.category)
        return SendResult(True, "ok", "Message sent — thank you! You'll hear back soon.")
    except smtplib.SMTPAuthenticationError:
        log.error("Gmail SMTP authentication failed — check GMAIL_USER / app password")
        return SendResult(False, "auth", "The mail service couldn't sign in. The site owner has "
                                         "been notified in the logs; please use the e-mail link below.")
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        log.error("Gmail SMTP delivery failed: %s", type(exc).__name__)
        return SendResult(False, "network", "The message could not be delivered right now. "
                                            "Please try again shortly or use the e-mail link below.")
    except Exception as exc:                                  # noqa: BLE001
        log.exception("unexpected mail error: %s", type(exc).__name__)
        return SendResult(False, "error", "Something went wrong sending your message.")
