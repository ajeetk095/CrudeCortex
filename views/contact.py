"""Contact — messages are delivered to the developer's Gmail via SMTP."""
from __future__ import annotations

import time
import urllib.parse
import uuid

import streamlit as st

from crudecortex.config import mail_settings
from crudecortex.services.mailer import CATEGORIES, LIMITS, ContactMessage, send_contact_email, validate
from ui.components import page_header

page_header("Contact", "Questions, feedback or opportunities — your message goes straight to the developer's inbox.",
            section="Resources", icon="✉️")

settings = mail_settings()
st.session_state.setdefault("sid", uuid.uuid4().hex)
st.session_state.setdefault("contact_opened", time.time())

left, right = st.columns([3, 2])
with right:
    with st.container(border=True):
        st.markdown("**Prefer another way?**")
        st.link_button("✉️ Open in your mail app", f"mailto:{settings.recipient}")
        st.link_button("🔗 LinkedIn", "https://www.linkedin.com/in/ajeek095/")
        st.link_button("🐙 GitHub", "https://github.com/ajeetk095")
        st.caption("Replies usually arrive within a few days.")

with left:
    if not settings.configured:
        st.warning("Direct e-mail delivery is not configured on this deployment, so the form is disabled. "
                   "Use the mail link on the right. *(Site owner: set `GMAIL_USER` and "
                   "`GMAIL_APP_PASSWORD` — see README → Contact form.)*", icon="📭")
    with st.form("contact_form", clear_on_submit=False):
        c1, c2 = st.columns(2)
        name = c1.text_input("Your name *", max_chars=LIMITS["name"])
        email = c2.text_input("Your e-mail *", max_chars=LIMITS["email"], placeholder="you@example.com")
        category = st.selectbox("Topic", CATEGORIES)
        subject = st.text_input("Subject *", max_chars=LIMITS["subject"])
        message = st.text_area("Message *", height=180, max_chars=LIMITS["message_max"],
                               placeholder="Tell me about the role, project or question…")
        consent = st.checkbox("I agree that my name, e-mail and message are sent to the developer by e-mail "
                              "so they can reply (see Terms & Privacy).")
        sent = st.form_submit_button("📨 Send message", type="primary", disabled=not settings.configured)

    if sent:
        msg = ContactMessage(name, email, category, subject, message)
        problems = validate(msg)
        if not consent:
            problems.append("Please tick the consent box.")
        if time.time() - st.session_state["contact_opened"] < 3:
            problems.append("That was very fast — please try again.")
        if problems:
            st.error("Please fix the following:\n\n" + "\n".join(f"- {p}" for p in problems))
        else:
            with st.spinner("Sending…"):
                res = send_contact_email(msg, settings, session_key=st.session_state["sid"])
            if res.ok:
                st.success(res.user_message)
                st.balloons()
            else:
                st.error(res.user_message)
                body = urllib.parse.quote(f"{message}\n\n— {name} <{email}>")
                st.link_button("✉️ Send with your own mail app instead",
                               f"mailto:{settings.recipient}?subject={urllib.parse.quote(subject)}&body={body}")
