"""Shared settings loaded from environment variables and a local dotenv file."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat = Literal["text", "json"]


class Settings(BaseSettings):
    """Application settings with defaults for a single host."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    cam_rtsp: str = "rtsp://127.0.0.1:8554/pokoj"
    google_api_key: SecretStr | None = None
    log_level: LogLevel = "INFO"
    log_format: LogFormat = "text"
    go2rtc_url: str = "http://127.0.0.1:1984"
    talk_stream: str = "pokoj_glosnik"
    talk_codec: Literal["pcmu", "pcma"] = "pcmu"
    speaker_backend: Literal["go2rtc", "neolink"] = "go2rtc"
    http_host: str = "127.0.0.1"
    http_port: int = Field(default=8080, ge=1, le=65535)
    self_url: str = "http://127.0.0.1:8080"
    neolink_sink: str = "assistant"
    paplay_bin: str = "paplay"

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("google_api_key", mode="before")
    @classmethod
    def _empty_api_key_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("cam_rtsp", "go2rtc_url", "self_url")
    @classmethod
    def _validate_url(cls, value: str, info: ValidationInfo) -> str:
        schemes = ("rtsp", "rtsps") if info.field_name == "cam_rtsp" else ("http", "https")
        try:
            url = urlsplit(value)
            port = url.port
        except ValueError:
            raise ValueError("Invalid URL host or port") from None
        if port == 0:
            raise ValueError("URL port must be greater than zero")
        if url.scheme not in schemes or not url.hostname:
            raise ValueError(f"Expected a URL with a host and scheme {' or '.join(schemes)}")
        return value


def get_settings(*, log_level: LogLevel | None = None) -> Settings:
    """Load settings, applying the CLI log level override when provided."""
    return Settings() if log_level is None else Settings(log_level=log_level)
