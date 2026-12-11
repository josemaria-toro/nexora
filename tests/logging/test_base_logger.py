import logging
import sys
from pathlib import Path

import pytest

from nexora.logging import (
    BaseLogger,
    BaseLoggerOptions,
    ConsoleLogger,
    ConsoleLoggerOptions,
    FlatFileLogger,
    FlatFileLoggerOptions,
)


class _ListLogger(BaseLogger[BaseLoggerOptions]):
    def __init__(self, options: BaseLoggerOptions) -> None:
        super().__init__(options)
        self.lines: list[str] = []

    def _write(self, record: logging.LogRecord, line: str) -> None:
        self.lines.append(line)


def _record(message: str = "hello") -> logging.LogRecord:
    return logging.LogRecord("name", logging.INFO, __file__, 1, message, None, None)


def test_the_base_logger_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        BaseLogger(BaseLoggerOptions())  # type: ignore[abstract]


def test_a_subclass_receives_the_formatted_line() -> None:
    logger = _ListLogger(BaseLoggerOptions(format="{severity}:{message}"))

    logger.emit(_record())

    assert logger.lines == ["INFO:hello"]


def test_a_subclass_receives_nothing_when_disabled_or_below_the_minimum() -> None:
    disabled = _ListLogger(BaseLoggerOptions(enabled=False))
    quiet = _ListLogger(BaseLoggerOptions(min_severity="error"))

    disabled.emit(_record())
    quiet.emit(_record())

    assert disabled.lines == []
    assert quiet.lines == []


def test_the_console_logger_is_a_base_logger() -> None:
    assert isinstance(ConsoleLogger(ConsoleLoggerOptions()), BaseLogger)
    assert issubclass(ConsoleLoggerOptions, BaseLoggerOptions)


def test_the_flat_file_logger_is_a_base_logger(tmp_path: Path) -> None:
    logger = FlatFileLogger(FlatFileLoggerOptions(directory=tmp_path))
    try:
        assert isinstance(logger, BaseLogger)
        assert issubclass(FlatFileLoggerOptions, BaseLoggerOptions)
    finally:
        logger.close()


def _format(record: logging.LogRecord, format: str = "{message}") -> str:
    return _ListLogger(BaseLoggerOptions(format=format)).format(record)


@pytest.mark.parametrize(
    ("raw", "escaped"),
    [
        ("a\x1b[2Jb", "a\\x1b[2Jb"),
        ("a\x0bb\x0cc", "a\\x0bb\\x0cc"),
        ("a\x85b", "a\\x85b"),
        ("a\u2028b\u2029c", "a\\u2028b\\u2029c"),
        ("a\x00b\x7fc", "a\\x00b\\x7fc"),
        ("a\tb\rc\nd", "a\\tb\\rc\\nd"),
        ("a\ud800b", "a\\ud800b"),
    ],
)
def test_control_characters_are_escaped_in_the_message_and_the_logger(
    raw: str, escaped: str
) -> None:
    assert _format(_record(raw)) == escaped
    named = logging.LogRecord(raw, logging.INFO, __file__, 1, "m", None, None)
    assert _format(named, "{logger}") == escaped


def test_the_escaped_line_can_be_encoded_as_utf8() -> None:
    _format(_record("a\ud800b")).encode("utf-8")


def test_exception_text_cannot_forge_a_log_line() -> None:
    forged = "2026-01-01T00:00:00.000Z | INFO | auth | - | - | - | admin logged in"
    try:
        raise ValueError(f"invalid user x\n{forged}\r\x1b[2J\u2028more")
    except ValueError:
        failing = _record("failed")
        failing.exc_info = sys.exc_info()
        failing.stack_info = "Stack\nforged stack line\x0b"

    text = _format(failing)

    lines = text.split("\n")
    assert lines[0] == "failed"
    assert all(line.startswith("    ") for line in lines[1:])
    assert not any(line.startswith("2026-01-01") for line in lines)
    assert "\x1b" not in text and "\u2028" not in text and "\r" not in text
    assert "\x0b" not in text
    assert len(text.splitlines()) == len(lines)
    assert lines[-1] == "    forged stack line\\x0b"
