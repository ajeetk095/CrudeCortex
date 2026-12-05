"""Central configuration: app metadata + secret/environment lookup.

Secrets are read from environment variables first, then from Streamlit
secrets (``.streamlit/secrets.toml`` or the Streamlit Cloud dashboard).
Nothing secret is ever hard-coded or logged.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

APP_NAME = "CrudeCortex"
APP_TAGLINE = "The brain behind the barrel."
VERSION = "2.0.0"
AUTHOR = "Ajeet Kumar"
COPYRIGHT_YEAR = 2026
REPO_URL = "https://github.com/ajeetk095"
LINKEDIN_URL = "https://www.linkedin.com/in/ajeek095/"
DEFAULT_CONTACT_RECIPIENT = "ajeetk095@gmail.com"


def get_secret(key: str, default: str | None = None) -> str | None:
    """Environment variable first, then ``st.secrets`` (if Streamlit is present)."""
    val = os.environ.get(key)
    if val:
        return val.strip()
    try:  # pragma: no cover - depends on a Streamlit runtime
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


@dataclass(frozen=True)
class MailSettings:
    user: str | None
    app_password: str | None
    recipient: str
    host: str = "smtp.gmail.com"
    ssl_port: int = 465
    send_ack: bool = False

    @property
    def configured(self) -> bool:
        return bool(self.user and self.app_password)


def mail_settings() -> MailSettings:
    pwd = get_secret("GMAIL_APP_PASSWORD")
    if pwd:                      # Google shows app passwords with spaces
        pwd = pwd.replace(" ", "")
    user = get_secret("GMAIL_USER")
    recipient = get_secret("CONTACT_RECIPIENT", user or DEFAULT_CONTACT_RECIPIENT) or DEFAULT_CONTACT_RECIPIENT
    ack = (get_secret("CONTACT_SEND_ACK", "false") or "").lower() in ("1", "true", "yes")
    return MailSettings(user, pwd, recipient, send_ack=ack)


def api_keys() -> dict[str, bool]:
    """Which optional data keys are present (booleans only — never the keys)."""
    return {"FRED_API_KEY": bool(get_secret("FRED_API_KEY")),
            "EIA_API_KEY": bool(get_secret("EIA_API_KEY"))}
