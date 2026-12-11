import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FOCUSPEN_DOCS", tempfile.mkdtemp(prefix="focuspen-docs-"))
os.environ.setdefault("FOCUSPEN_DATA", tempfile.mkdtemp(prefix="focuspen-data-"))

import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _load_fonts(qapp):
    from focuspen.ui.fonts import BOOK

    BOOK.load()
    yield
