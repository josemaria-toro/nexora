import logging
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
