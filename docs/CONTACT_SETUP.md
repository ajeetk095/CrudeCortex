# Contact form → Gmail: setup (5 minutes)

The Contact page sends mail through **Gmail SMTP (smtp.gmail.com:465, SSL)** using an *App password*.
Your real Google password is never used.

1. Sign in to the Gmail account that should send/receive the messages.
2. Enable **2-Step Verification** (Google Account → Security).
3. Open <https://myaccount.google.com/apppasswords>, create an app password named `CrudeCortex`,
   copy the 16 characters.
4. Provide the secrets — pick **one**:
   * **Local:** copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in.
   * **Streamlit Community Cloud:** App → ⋮ → Settings → **Secrets** → paste the same TOML.
   * **Docker / server:** `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `CONTACT_RECIPIENT` as environment variables.
5. Open **Settings & Status** in the app — the *Gmail contact form* row should read ✅ configured.
6. Send yourself a test message from the Contact page. Hit *Reply* in Gmail: it answers the visitor
   directly (the visitor's address is set as `Reply-To`).

## Behaviour & safeguards
* Delivery happens only after validation, consent and a rate-limit check (3 / 10 min per session,
  30 / hour per server process).
* Header-injection safe (CR/LF rejected, `EmailMessage` API), HTML-escaped alternative body.
* The password is never logged or shown; visitors only see generic errors.
* If Gmail is not configured the form is disabled and a `mailto:` link is offered — the app never
  pretends a message was sent.
* Visitor acknowledgement e-mails are **off** (`CONTACT_SEND_ACK=false`): enabling them lets anyone make
  your account e-mail an arbitrary third party.

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| "mail service couldn't sign in" in the UI, `authentication failed` in logs | App password wrong/revoked, or 2-Step Verification is off |
| Timeouts | Host blocks outbound port 465 — allow it, or use a host that does |
| Lands in spam | Normal for a first message; mark *Not spam*. Gmail rewrites `From` to the authenticated account |
