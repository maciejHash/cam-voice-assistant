from unittest.mock import Mock

import pytest

from assistant import __main__ as cli
from assistant import probe

pytestmark = pytest.mark.usefixtures("clean_settings_environment")


@pytest.fixture
def setup_logging(monkeypatch: pytest.MonkeyPatch) -> Mock:
    setup = Mock()
    monkeypatch.setattr(cli, "setup_logging", setup)
    return setup


def test_config_masks_secrets(monkeypatch, capsys, setup_logging):
    monkeypatch.setenv("GOOGLE_API_KEY", "example-key")
    monkeypatch.setenv("GO2RTC_URL", "http://example-user:example-pass@127.0.0.1:1984")

    assert cli.main(["config"]) == 0

    captured = capsys.readouterr()
    assert "GOOGLE_API_KEY=(set)" in captured.out
    assert "GO2RTC_URL=(set)" in captured.out
    assert "TALK_CODEC=pcmu" in captured.out
    assert "example-" not in captured.out
    assert captured.err == ""
    setup_logging.assert_called_once_with("INFO", "text")


@pytest.mark.parametrize("key", [None, ""])
def test_config_displays_missing_secret(key, monkeypatch, capsys, setup_logging):
    if key is not None:
        monkeypatch.setenv("GOOGLE_API_KEY", key)

    assert cli.main(["config"]) == 0
    assert "GOOGLE_API_KEY=(not set)" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("TALK_CODEC", "opus", "pcmu"),
        ("HTTP_PORT", "65536", "65535"),
        ("GO2RTC_URL", "ftp://example-user:example-pass@127.0.0.1", "http or https"),
    ],
)
def test_config_errors_name_variable_without_echoing_input(
    name, value, expected, monkeypatch, capsys, setup_logging
):
    monkeypatch.setenv(name, value)

    assert cli.main(["config"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"{name}:" in captured.err
    assert expected in captured.err
    assert value not in captured.err
    setup_logging.assert_not_called()


def test_global_log_level_takes_precedence(monkeypatch, capsys, setup_logging):
    monkeypatch.setenv("LOG_LEVEL", "invalid")
    monkeypatch.setenv("LOG_FORMAT", "json")

    assert cli.main(["--log-level", "debug", "config"]) == 0

    assert "LOG_LEVEL=DEBUG" in capsys.readouterr().out
    setup_logging.assert_called_once_with("DEBUG", "json")


@pytest.mark.parametrize("options", [[], ["--seconds", "1.25"]])
def test_probe_arguments_are_forwarded(options, monkeypatch, capsys, setup_logging):
    async def capture(url, seconds):
        assert url == "rtsp://127.0.0.1:8554/pokoj"
        assert seconds == (1.25 if options else 5.0)
        return seconds, 42

    monkeypatch.setattr(probe, "probe", capture)

    assert cli.main(["probe", "rtsp://127.0.0.1:8554/pokoj", *options]) == 0
    assert "probe.jpg: 42 B" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("args", "expected"),
    [(["--help"], ("--log-level", "probe", "config")), (["probe", "--help"], ("url", "--seconds"))],
)
def test_help_is_available_with_invalid_settings(
    args, expected, monkeypatch, capsys, setup_logging
):
    monkeypatch.setenv("TALK_CODEC", "opus")

    with pytest.raises(SystemExit) as result:
        cli.main(args)

    assert result.value.code == 0
    help_text = capsys.readouterr().out
    assert all(text in help_text for text in expected)
    setup_logging.assert_not_called()


@pytest.mark.parametrize("args", [[], ["missing"], ["probe"], ["--log-level", "verbose", "config"]])
def test_parser_rejects_invalid_arguments(args, setup_logging):
    with pytest.raises(SystemExit) as result:
        cli.main(args)

    assert result.value.code == 2
    setup_logging.assert_not_called()
