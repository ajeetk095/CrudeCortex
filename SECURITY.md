# Security Policy — CrudeCortex

No application can honestly be guaranteed hack-proof. The objective is to minimise risk, test implemented
controls and document residual weaknesses.

## Implemented controls

| Control | Implementation |
|---|---|
| Input protection | Widget-constrained parameters, hard bounds on paths/horizon/contracts, strict validation in `validate_config` / `validate_position`; pandas/NumPy only (no SQL/shell/eval) |
| Contact form | Validation + length limits, CR/LF rejected (header injection), `EmailMessage` API, HTML-escaped body, consent + timing check, rate limits (3/10 min per session, 30/h global), TLS-verified SMTP (465), generic user-facing errors |
| Secret management | Env vars / `st.secrets` only; Settings page shows presence booleans, never values; password never logged; `.env` and `secrets.toml` git-ignored |
| Auto-reply abuse | Visitor acknowledgement e-mails **off by default** (would let anyone make the account mail a third party) |
| File protection | Downloads served from the whitelisted `documents/` folder with real-path prefix check; no uploads; no pickle |
| Network | HTTPS by host; XSRF protection on; telemetry off; external calls limited to Yahoo Finance / FRED with 5–10 s timeouts |
| Errors & logging | Generic messages to users; provider errors reduced to exception class names |
| Dependency hygiene | `pip-audit`, `bandit`, `ruff` in CI |
| Container | Non-root user, single port, healthcheck, `.dockerignore` excludes secrets |

## Threat model (summary)

| Threat | Vector | Mitigation | Status |
|---|---|---|---|
| Credential leak | committed keys | env/secrets only + `.gitignore` + repo scan test | ✅ tested |
| Header / HTML injection | contact form | CR/LF rejection, `EmailMessage`, `html.escape` | ✅ tested |
| Spam / mail-bombing | public form | per-session + global rate limits, no auto-reply | ✅ tested (per-process) |
| Path traversal | document downloads | whitelist + realpath prefix check | ✅ by design |
| Provider outage / bad data | market feeds | explicit OFFLINE state, no fabrication | ✅ tested |
| Distributed abuse | public app | in-memory limits reset on restart and are per-process | ⚠️ residual — front with a WAF/CDN for scale |
| Mailbox compromise | app password | revocable app password; rotate periodically | ⚠️ operational |

## Reporting
Private disclosure via the repository's Security tab or the developer e-mail.
