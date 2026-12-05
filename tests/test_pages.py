"""Every page must execute end-to-end inside the real app (Streamlit's AppTest harness).

Views are run *through* app.py (st.navigation) so cross-page links resolve exactly as in production.
Run:  python -m pytest tests/test_pages.py -v
"""
import os

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app.py")
VIEWS = sorted(f for f in os.listdir(os.path.join(ROOT, "views")) if f.endswith(".py") and f != "__init__.py")


def test_main_app_executes():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception


@pytest.mark.parametrize("view", VIEWS)
def test_view_executes_without_exception(view):
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.switch_page(f"views/{view}")
    at.run()
    assert not at.exception, f"{view} raised: {at.exception}"
