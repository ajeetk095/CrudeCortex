"""Gmail contact-form delivery — SMTP is always mocked."""
import smtplib
import sys
from types import SimpleNamespace
from unittest import mock

import pytest

from crudecortex.config import MailSettings
from crudecortex.services import mailer as M

SET = MailSettings("sender@gmail.com", "abcdabcdabcdabcd", "owner@gmail.com")
GOOD = M.ContactMessage("Ann", "ann@corp.com", "Other", "Quant role", "Hello, we would love to chat about a role.")


@pytest.fixture(autouse=True)
def _reset():
    M.SESSION_LIMIT.reset(); M.GLOBAL_LIMIT.reset()


def test_validation():
    assert M.validate(GOOD) == []
    bad = M.ContactMessage("A\nBcc: x@y.com", "nope", "Other", "Hi\r\nBcc: z@y.com", "short")
    assert len(M.validate(bad)) >= 4


def test_successful_send_sets_reply_to_and_logs_in():
    with mock.patch("smtplib.SMTP_SSL") as smtp:
        res = M.send_contact_email(GOOD, SET, "s1")
        srv = smtp.return_value.__enter__.return_value
    assert res.ok and srv.login.call_args[0] == ("sender@gmail.com", "abcdabcdabcdabcd")
    sent = srv.send_message.call_args[0][0]
    assert sent["To"] == "owner@gmail.com" and "ann@corp.com" in sent["Reply-To"]
    assert srv.send_message.call_count == 1          # no auto-ack by default


def test_html_is_escaped():
    msg = M.ContactMessage("<b>x</b>", "a@b.co", "Other", "s", "<script>alert(1)</script> padding text")
    m = M.build_owner_email(msg, SET)
    html = m.get_body(("html",)).get_content()
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_not_configured_and_auth_failure_and_rate_limit():
    assert M.send_contact_email(GOOD, MailSettings(None, None, "o@x.com"), "s").code == "not_configured"
    with mock.patch("smtplib.SMTP_SSL") as smtp:
        smtp.return_value.__enter__.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b"x")
        assert M.send_contact_email(GOOD, SET, "s2").code == "auth"
    M.SESSION_LIMIT.reset()
    with mock.patch("smtplib.SMTP_SSL"):
        codes = [M.send_contact_email(GOOD, SET, "s3").code for _ in range(5)]
    assert codes == ["ok", "ok", "ok", "rate_limited", "rate_limited"]


def test_password_with_spaces_is_normalised(monkeypatch):
    monkeypatch.setenv("GMAIL_USER", "u@gmail.com"); monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")
    from crudecortex.config import mail_settings
    assert mail_settings().app_password == "abcdefghijklmnop" and mail_settings().configured


@pytest.mark.parametrize(("secrets", "expected_user", "expected_password", "expected_recipient"), [
    ({"smtp": {"host": "smtp.gmail.com", "port": 465, "user": "smtp@gmail.com", "password": "abcd efgh ijkl mnop"}},
     "smtp@gmail.com", "abcdefghijklmnop", "smtp@gmail.com"),
    ({"email": {"smtp_host": "smtp.gmail.com", "smtp_port": 465, "username": "email@gmail.com",
                "password": "abcdefghijklmnop", "to_address": "inbox@gmail.com"}},
     "email@gmail.com", "abcdefghijklmnop", "inbox@gmail.com"),
])
def test_nested_streamlit_mail_secrets_are_supported(monkeypatch, secrets, expected_user, expected_password, expected_recipient):
    # Remove flat environment overrides to verify Streamlit's nested TOML path.
    monkeypatch.delenv("GMAIL_USER", raising=False)
    monkeypatch.delenv("GMAIL_APP_PASSWORD", raising=False)
    monkeypatch.delenv("CONTACT_RECIPIENT", raising=False)
    monkeypatch.setitem(sys.modules, "streamlit", SimpleNamespace(secrets=secrets))

    from crudecortex.config import mail_settings
    settings = mail_settings()
    assert settings.configured
    assert settings.user == expected_user
    assert settings.app_password == expected_password
    assert settings.recipient == expected_recipient
