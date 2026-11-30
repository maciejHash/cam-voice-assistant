import os
from pathlib import Path

import pytest

from assistant.config import Settings


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip live tests by default, even when pytest is run without a marker filter."""
    if os.environ.get("RUN_LIVE_TESTS") == "1":
        return
    skip_live = pytest.mark.skip(reason="Set RUN_LIVE_TESTS=1 to run live tests")
    for item in items:
        if item.get_closest_marker("live"):
            item.add_marker(skip_live)


@pytest.fixture
def clean_settings_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate settings tests from the maintainer's dotenv file and environment."""
    monkeypatch.chdir(tmp_path)
    for name in list(os.environ):
        if name.lower() in Settings.model_fields:
            monkeypatch.delenv(name)
