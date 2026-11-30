import json
import re
import subprocess
import sys

import pytest


@pytest.mark.parametrize("fmt", ["text", "json"])
def test_logging_formats_and_filters_records(fmt: str):
    script = r"""
import logging
import sys
from assistant.logs import setup_logging

setup_logging("INFO", sys.argv[1])
logger = logging.getLogger("assistant.example")
logger.debug("filtered")
logger.info("camera %s", "ready")
logger.warning("first\nsecond")
"""
    result = subprocess.run([sys.executable, "-c", script, fmt], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    timestamp = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}"
    lines = result.stderr.splitlines()
    if fmt == "text":
        assert len(lines) == 3
        assert re.fullmatch(f"{timestamp} INFO assistant.example camera ready", lines[0])
    else:
        first, second = (json.loads(line) for line in lines)
        assert re.fullmatch(timestamp, first["timestamp"])
        assert first["level"] == "INFO"
        assert first["module"] == "assistant.example"
        assert first["message"] == "camera ready"
        assert second["message"] == "first\nsecond"
