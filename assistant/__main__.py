"""Command-line entry point for the camera assistant."""

import argparse
import sys
from typing import get_args
from urllib.parse import urlsplit

from pydantic import SecretStr, ValidationError

from assistant.config import LogLevel, Settings, get_settings
from assistant.logs import setup_logging
from assistant.probe import add_probe_arguments, run_probe


def _probe_command(args: argparse.Namespace, settings: Settings) -> None:
    run_probe(args.url, args.seconds)


def _config_command(args: argparse.Namespace, settings: Settings) -> None:
    for name, value in settings:
        if value is None or isinstance(value, SecretStr):
            value = "(set)" if value else "(not set)"
        elif (
            name in {"cam_rtsp", "go2rtc_url", "self_url"} and urlsplit(value).username is not None
        ):
            value = "(set)"
        print(f"{name.upper()}={value}")


def register_commands(parser: argparse.ArgumentParser) -> None:
    """Register the available subcommands and their handlers."""
    commands = parser.add_subparsers(dest="command", required=True)
    probe = commands.add_parser("probe", help="Capture a sample of camera audio and video.")
    add_probe_arguments(probe)
    probe.set_defaults(handler=_probe_command)
    config = commands.add_parser("config", help="Show the effective configuration.")
    config.set_defaults(handler=_config_command)


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, load settings and run the selected subcommand."""
    parser = argparse.ArgumentParser(
        prog="python -m assistant", description="Voice and vision assistant for Reolink cameras."
    )
    parser.add_argument("--log-level", type=str.upper, choices=get_args(LogLevel))
    register_commands(parser)
    args = parser.parse_args(argv)

    try:
        settings = get_settings(log_level=args.log_level)
    except ValidationError as exc:
        for error in exc.errors(include_input=False, include_url=False):
            name = ".".join(str(part).upper() for part in error["loc"])
            print(f"{name}: {error['msg']}", file=sys.stderr)
        return 1

    setup_logging(settings.log_level, settings.log_format)
    args.handler(args, settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
