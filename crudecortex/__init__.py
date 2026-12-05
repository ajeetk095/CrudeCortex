"""CrudeCortex — crude-oil research, live simulation and risk analytics.

Streamlit-free business logic lives in this package so it can be reused from
the web app, the notebooks, the CLI scripts and the test-suite alike.
"""
from crudecortex.config import APP_NAME, APP_TAGLINE, VERSION

__all__ = ["APP_NAME", "APP_TAGLINE", "VERSION"]
