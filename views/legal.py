"""Terms of use, privacy and disclaimers."""
import streamlit as st

from crudecortex.config import APP_NAME
from ui.components import page_header

page_header("Terms & Privacy", "Plain-language terms, privacy notice and disclaimers.", section="Resources", icon="⚖️")
st.markdown(f"""
## Terms of use
- {APP_NAME} is an **educational and research** tool released under the MIT licence.
- **Not investment advice.** Simulations, forecasts and signals are statistical extrapolations under
  stated assumptions. They cannot anticipate wars, OPEC decisions, recessions or supply shocks. Trading
  futures involves substantial risk of loss. Consult a licensed advisor before investing.
- Market data comes from third parties (Yahoo Finance, FRED, EIA), is delayed, may be wrong or
  unavailable, and remains subject to the providers' terms.
- The software is provided "as is", without warranty of any kind.

## Privacy
- **No accounts, no tracking.** The app does not use analytics cookies; Streamlit usage telemetry is off.
- **Session data.** Simulation inputs/results live only in your browser session's server memory and
  disappear when the session ends.
- **Contact form.** If you submit it, your name, e-mail address and message are sent by e-mail (Gmail SMTP)
  to the developer so they can reply. The app does **not** store them. They then sit in the developer's
  mailbox and are handled under that mailbox's provider terms. Ask the developer to delete them any time.
- Optional acknowledgement e-mails are disabled by default.

## Contact
Questions about these terms: use the Contact page.
""")
st.page_link("views/contact.py", label="Contact the developer →")
