from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from assistant.config import Settings, get_settings

pytestmark = pytest.mark.usefixtures("clean_settings_environment")


def test_default_settings():
    assert Settings().model_dump() == {
        "cam_rtsp": "rtsp://127.0.0.1:8554/pokoj",
        "google_api_key": None,
        "log_level": "INFO",
        "log_format": "text",
        "go2rtc_url": "http://127.0.0.1:1984",
        "talk_stream": "pokoj_glosnik",
        "talk_codec": "pcmu",
        "speaker_backend": "go2rtc",
        "http_host": "127.0.0.1",
        "http_port": 8080,
        "self_url": "http://127.0.0.1:8080",
        "neolink_sink": "assistant",
        "paplay_bin": "paplay",
    }


def test_settings_read_environment_and_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    dotenv = tmp_path / "settings-example.env"
    dotenv.write_text(
        "TALK_CODEC=pcma\nHTTP_PORT=8081\nCAM_HOST=example.invalid\n", encoding="utf-8"
    )
    monkeypatch.setenv("HTTP_PORT", "8082")
    monkeypatch.setenv("GOOGLE_API_KEY", "example-key")
    monkeypatch.setenv("LOG_LEVEL", "debug")

    settings = Settings(_env_file=dotenv)

    assert settings.talk_codec == "pcma"
    assert settings.http_port == 8082
    assert isinstance(settings.google_api_key, SecretStr)
    assert settings.google_api_key.get_secret_value() == "example-key"
    assert settings.log_level == "DEBUG"


def test_invalid_talk_codec(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TALK_CODEC", "opus")
    with pytest.raises(ValidationError, match="talk_codec") as error:
        get_settings()

    assert "pcmu" in str(error.value)
    assert "pcma" in str(error.value)
