import tomllib
from pathlib import Path

import assistant


def test_package_has_docstring():
    assert assistant.__doc__


def test_package_version_matches_pyproject():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with pyproject.open("rb") as file:
        assert assistant.__version__ == tomllib.load(file)["project"]["version"]
