import asyncio
import io
import logging
import os
import queue
import sys
import threading
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from nexora.diagnostics import Activity, ActivityContext
from nexora.errors import ConfigurationError
from nexora.logging import (
    BaseLogger,
    FlatFileLogger,
    FlatFileLoggerOptions,
)

CREATED = datetime(2026, 1, 2, 3, 4, 5, 123000, tzinfo=UTC).timestamp()
TIMESTAMP = "2026-01-02T03:04:05.123Z"
TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
SPAN_ID = "00f067aa0ba902b7"
type Factory = Callable[..., FlatFileLogger]

SHORT = "{message}"  # lines of the tests: the message and the line break


def record(
    message: str = "Order 7 created",
    level: int = logging.INFO,
    name: str = "app.orders",
    args: tuple[object, ...] = (),
) -> logging.LogRecord:
    result = logging.LogRecord(name, level, __file__, 1, message, args or None, None)
    result.created = CREATED
    result.msecs = 123.0
    return result


@pytest.fixture
def made() -> Iterator[list[FlatFileLogger]]:
    loggers: list[FlatFileLogger] = []
    yield loggers
    for logger in loggers:
        logger.close()


@pytest.fixture
def make(tmp_path: Path, made: list[FlatFileLogger]) -> Factory:
    def factory(**options: object) -> FlatFileLogger:
        options.setdefault("directory", tmp_path)
        logger = FlatFileLogger(FlatFileLoggerOptions(**options))  # type: ignore[arg-type]
        made.append(logger)
        return logger

    return factory


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def names(directory: Path) -> list[str]:
    return sorted(entry.name for entry in directory.iterdir())


def test_it_is_a_base_logger(make: Factory) -> None:
    assert isinstance(make(), BaseLogger)
    assert isinstance(make(), logging.Handler)


def test_it_creates_the_directory_and_the_file(tmp_path: Path, make: Factory) -> None:
    directory = tmp_path / "a" / "b"

    make(directory=directory)

    assert (directory / "app.log").is_file()


def test_it_keeps_the_existing_content(tmp_path: Path, make: Factory) -> None:
    (tmp_path / "app.log").write_text("old\n", encoding="utf-8")
    logger = make(format=SHORT)

    logger.emit(record("new"))

    assert text(tmp_path / "app.log") == "old\nnew\n"


def test_it_writes_the_default_format(tmp_path: Path, make: Factory) -> None:
    make().emit(record())

    assert text(tmp_path / "app.log") == (
        f"{TIMESTAMP} | INFO | app.orders | - | - | - | Order 7 created\n"
    )


def test_it_writes_a_custom_format_in_utf8(tmp_path: Path, make: Factory) -> None:
    make(format="{severity:<8}|{message}").emit(record("ñandú ✓"))

    assert text(tmp_path / "app.log") == "INFO    |ñandú ✓\n"


def test_it_writes_only_the_records_at_or_above_the_minimum(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(min_severity="warning", format=SHORT)

    logger.emit(record("a", logging.INFO))
    logger.emit(record("b", logging.WARNING))

    assert text(tmp_path / "app.log") == "b\n"


def test_it_writes_nothing_when_disabled(tmp_path: Path, make: Factory) -> None:
    make(enabled=False).emit(record())

    assert text(tmp_path / "app.log") == ""


def test_it_escapes_the_line_breaks(tmp_path: Path, make: Factory) -> None:
    make(format="{logger}|{message}").emit(record("a\r\nb", name="x\ny"))

    assert text(tmp_path / "app.log") == "x\\ny|a\\r\\nb\n"


def test_it_appends_the_traceback(tmp_path: Path, make: Factory) -> None:
    logger = make(format=SHORT)
    try:
        raise ValueError("boom")
    except ValueError:
        failing = record("failed")
        failing.exc_info = sys.exc_info()
    logger.emit(failing)

    content = text(tmp_path / "app.log")
    assert content.startswith("failed\n    Traceback")
    assert "ValueError: boom" in content


def test_it_writes_the_fields_of_the_current_activity(
    tmp_path: Path, make: Factory
) -> None:
    parent = ActivityContext(trace_id=TRACE_ID, span_id=SPAN_ID)
    logger = make(format="{trace_id}|{parent_span_id}|{span_id}")

    with Activity("op", parent=parent) as activity:
        logger.emit(record())

    assert text(tmp_path / "app.log") == (f"{TRACE_ID}|{SPAN_ID}|{activity.span_id}\n")


def test_it_works_attached_to_logging(tmp_path: Path, make: Factory) -> None:
    logger = make(format=SHORT)
    target = logging.getLogger("tests.flat_file_logger")
    target.handlers.clear()
    logger.attach(target)
    try:
        target.warning("through %s", "logging")
    finally:
        logger.detach(target)
        target.setLevel(logging.NOTSET)

    assert text(tmp_path / "app.log") == "through logging\n"


def test_the_activity_of_each_task_is_its_own(tmp_path: Path, make: Factory) -> None:
    logger = make(format="{span_id}")

    async def run() -> str:
        with Activity("op") as activity:
            await asyncio.sleep(0)
            logger.emit(record())
            return activity.span_id

    async def main() -> list[str]:
        return list(await asyncio.gather(run(), run()))

    spans = asyncio.run(main())

    assert sorted(text(tmp_path / "app.log").split()) == sorted(spans)


def test_a_path_that_cannot_be_used_is_a_configuration_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")

    with pytest.raises(ConfigurationError) as error:
        FlatFileLogger(FlatFileLoggerOptions(directory=blocker / "sub"))

    assert str(blocker) in str(error.value)


def test_a_directory_as_the_file_is_a_configuration_error(tmp_path: Path) -> None:
    (tmp_path / "app.log").mkdir()

    with pytest.raises(ConfigurationError):
        FlatFileLogger(FlatFileLoggerOptions(directory=tmp_path))


def test_a_failing_write_does_not_reach_the_caller(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make()
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)
    logger._stream = io.StringIO()
    logger._stream.close()

    logger.emit(record())

    assert len(reported) == 1


def test_close_releases_the_file(tmp_path: Path, make: Factory) -> None:
    logger = make()
    stream = logger._stream

    logger.close()

    assert stream is not None and stream.closed


def test_a_surrogate_in_the_format_is_written_as_an_escape(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format="\udcff {message}")

    logger.emit(record("bad \udc80 name"))

    assert text(tmp_path / "app.log") == "\\udcff bad \\udc80 name\n"


def test_the_size_counts_the_escaped_surrogates(tmp_path: Path, make: Factory) -> None:
    logger = make(format="\udcff{message}", max_bytes=100)

    logger.emit(record("a"))

    assert logger._size == (tmp_path / "app.log").stat().st_size


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_the_directory_and_the_file_are_private(tmp_path: Path) -> None:
    directory = tmp_path / "logs"
    logger = FlatFileLogger(FlatFileLoggerOptions(directory=directory))
    try:
        assert (directory.stat().st_mode & 0o777) & 0o077 == 0
        assert (directory / "app.log").stat().st_mode & 0o777 == 0o600
    finally:
        logger.close()


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="needs O_NOFOLLOW")
def test_a_symbolic_link_as_the_file_is_not_followed(tmp_path: Path) -> None:
    target = tmp_path / "target.txt"
    target.write_text("secret")
    directory = tmp_path / "logs"
    directory.mkdir()
    (directory / "app.log").symlink_to(target)

    with pytest.raises(ConfigurationError):
        FlatFileLogger(FlatFileLoggerOptions(directory=directory))

    assert target.read_text() == "secret"


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_a_failing_listing_at_start_is_a_configuration_error_and_closes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[object] = []
    real = FlatFileLogger._open

    def spy(self: FlatFileLogger) -> object:
        stream = real(self)
        opened.append(stream)
        return stream

    def fail(self: FlatFileLogger) -> int:
        raise PermissionError("denied")

    monkeypatch.setattr(FlatFileLogger, "_open", spy)
    monkeypatch.setattr(FlatFileLogger, "_highest_number", fail)

    with pytest.raises(ConfigurationError):
        FlatFileLogger(FlatFileLoggerOptions(directory=tmp_path))

    assert len(opened) == 1
    assert opened[0].closed  # type: ignore[attr-defined]


def test_a_failing_listing_during_rotation_keeps_the_stream_open(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, max_bytes=10)
    logger.emit(record(LINE))
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)

    def fail() -> int:
        raise PermissionError("denied")

    monkeypatch.setattr(logger, "_highest_number", fail)

    logger.emit(record(LINE))

    assert len(reported) == 1
    assert logger._stream is not None and not logger._stream.closed
    assert text(tmp_path / "app.log") == (LINE + "\n") * 2


# --- rotation -------------------------------------------------------------

LINE = "x" * 9  # 9 characters + line break = 10 bytes


def lines(count: int) -> list[logging.LogRecord]:
    return [record(LINE) for _ in range(count)]


def test_the_file_is_rotated_when_the_next_record_does_not_fit(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=25)

    for item in lines(5):
        logger.emit(item)

    assert names(tmp_path) == ["app.1.log", "app.2.log", "app.log"]
    assert text(tmp_path / "app.1.log") == (LINE + "\n") * 2
    assert text(tmp_path / "app.2.log") == (LINE + "\n") * 2
    assert text(tmp_path / "app.log") == LINE + "\n"


def test_a_record_that_exactly_fills_the_file_does_not_rotate(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=20)

    for item in lines(2):
        logger.emit(item)

    assert names(tmp_path) == ["app.log"]


def test_the_numbering_continues_after_a_restart(tmp_path: Path, make: Factory) -> None:
    (tmp_path / "app.1.log").write_text("a")
    (tmp_path / "app.4.log").write_text("b")
    (tmp_path / "app.x.log").write_text("ignored")
    (tmp_path / "other.9.log").write_text("ignored")
    (tmp_path / "app.log").write_text(LINE + "\n")
    logger = make(format=SHORT, max_bytes=15)

    logger.emit(record(LINE))

    assert names(tmp_path) == [
        "app.1.log",
        "app.4.log",
        "app.5.log",
        "app.log",
        "app.x.log",
        "other.9.log",
    ]
    assert text(tmp_path / "app.5.log") == LINE + "\n"
    assert text(tmp_path / "app.log") == LINE + "\n"


def test_a_name_without_extension_gets_the_suffix_at_the_end(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(file_name="app", format=SHORT, max_bytes=10)

    for item in lines(2):
        logger.emit(item)

    assert names(tmp_path) == ["app", "app.1"]


def test_a_record_larger_than_the_maximum_goes_whole_and_alone(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=5)

    logger.emit(record("a"))
    logger.emit(record("b" * 20))
    logger.emit(record("c"))

    assert names(tmp_path) == ["app.1.log", "app.2.log", "app.log"]
    assert text(tmp_path / "app.1.log") == "a\n"
    assert text(tmp_path / "app.2.log") == "b" * 20 + "\n"
    assert text(tmp_path / "app.log") == "c\n"


def test_the_first_record_larger_than_the_maximum_is_written_in_the_empty_file(
    tmp_path: Path, make: Factory
) -> None:
    make(format=SHORT, max_bytes=5).emit(record("b" * 20))

    assert names(tmp_path) == ["app.log"]
    assert text(tmp_path / "app.log") == "b" * 20 + "\n"


def test_a_file_already_full_at_start_is_rotated_by_the_first_record(
    tmp_path: Path, make: Factory
) -> None:
    (tmp_path / "app.log").write_text("y" * 30)
    logger = make(format=SHORT, max_bytes=25)

    logger.emit(record("z"))

    assert text(tmp_path / "app.1.log") == "y" * 30
    assert text(tmp_path / "app.log") == "z\n"


def test_the_size_is_counted_in_bytes_not_characters(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=8)

    logger.emit(record("ñññ"))  # 6 bytes + line break = 7
    logger.emit(record("ñ"))  # 3 bytes: does not fit

    assert names(tmp_path) == ["app.1.log", "app.log"]


def test_a_failed_rotation_keeps_writing_to_the_current_file(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, max_bytes=15)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)
    logger.emit(record(LINE))

    def failing(self: Path, target: object) -> Path:
        raise OSError("denied")

    monkeypatch.setattr(Path, "rename", failing)
    logger.emit(record(LINE))

    assert len(reported) == 1
    assert names(tmp_path) == ["app.log"]
    assert text(tmp_path / "app.log") == (LINE + "\n") * 2


def test_a_failed_rename_restarts_the_size_count(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, max_bytes=25)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)
    logger.emit(record(LINE))
    logger.emit(record(LINE))
    calls: list[object] = []

    def failing(self: Path, target: object) -> Path:
        calls.append(target)
        raise OSError("denied")

    monkeypatch.setattr(Path, "rename", failing)
    logger.emit(record(LINE))
    logger.emit(record(LINE))

    assert len(calls) == 1
    assert len(reported) == 1
    assert text(tmp_path / "app.log") == (LINE + "\n") * 4


def test_a_failed_reopen_is_reported_and_the_next_record_reopens_the_file(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, max_bytes=10)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)
    logger.emit(record(LINE))
    real = logger._open
    attempts: list[int] = []

    def failing() -> object:
        attempts.append(1)
        raise PermissionError("denied")

    monkeypatch.setattr(logger, "_open", failing)
    logger.emit(record(LINE))
    logger.emit(record(LINE))

    assert len(reported) == 2
    assert len(attempts) == 2
    assert logger._stream is None

    monkeypatch.setattr(logger, "_open", real)
    logger.emit(record(LINE))

    assert len(reported) == 2
    assert text(tmp_path / "app.log") == LINE + "\n"
    assert text(tmp_path / "app.1.log") == LINE + "\n"
    logger.emit(record(LINE))
    assert text(tmp_path / "app.log") == LINE + "\n"
    assert names(tmp_path) == ["app.1.log", "app.2.log", "app.log"]


def test_a_failed_reopen_does_not_break_the_non_blocking_writer(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, max_bytes=10, non_blocking=True)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)
    logger.emit(record(LINE))
    logger.flush()
    real = logger._open

    def failing() -> object:
        raise PermissionError("denied")

    monkeypatch.setattr(logger, "_open", failing)
    logger.emit(record(LINE))
    logger.flush()
    monkeypatch.setattr(logger, "_open", real)
    logger.emit(record(LINE))
    logger.flush()

    assert len(reported) == 1
    assert text(tmp_path / "app.log") == LINE + "\n"


def test_the_rotation_does_not_overwrite_existing_files(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=10)
    (tmp_path / "app.1.log").write_text("keep")

    logger.emit(record(LINE))
    logger.emit(record(LINE))

    assert text(tmp_path / "app.1.log") == "keep"
    assert text(tmp_path / "app.2.log") == LINE + "\n"
    assert os.path.exists(tmp_path / "app.log")


def test_the_oldest_rotated_files_are_deleted_beyond_the_limit(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=25, max_files=2)

    for item in lines(8):
        logger.emit(item)

    assert names(tmp_path) == ["app.2.log", "app.3.log", "app.log"]


def test_every_rotated_file_is_kept_without_a_limit(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, max_bytes=25)

    for item in lines(8):
        logger.emit(item)

    assert names(tmp_path) == ["app.1.log", "app.2.log", "app.3.log", "app.log"]


def test_the_files_with_other_names_are_not_deleted(
    tmp_path: Path, make: Factory
) -> None:
    (tmp_path / "other.1.log").write_text("keep")
    (tmp_path / "app.txt").write_text("keep")
    logger = make(format=SHORT, max_bytes=25, max_files=1)

    for item in lines(8):
        logger.emit(item)

    assert names(tmp_path) == ["app.3.log", "app.log", "app.txt", "other.1.log"]


def test_a_failed_deletion_keeps_writing(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, max_bytes=25, max_files=1)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)

    def failing(self: Path, missing_ok: bool = False) -> None:
        raise OSError("denied")

    monkeypatch.setattr(Path, "unlink", failing)
    for item in lines(5):
        logger.emit(item)

    assert len(reported) == 1
    assert names(tmp_path) == ["app.1.log", "app.2.log", "app.log"]
    assert text(tmp_path / "app.log") == LINE + "\n"


def test_the_records_are_written_by_another_thread_when_non_blocking(
    tmp_path: Path, make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, non_blocking=True)
    threads: list[int] = []
    original = FlatFileLogger._write

    def spy(self: FlatFileLogger, item: logging.LogRecord, line: str) -> None:
        threads.append(threading.get_ident())
        original(self, item, line)

    monkeypatch.setattr(FlatFileLogger, "_write", spy)
    logger.emit(record("a"))
    logger.flush()

    assert text(tmp_path / "app.log") == "a\n"
    assert threads and threads[0] != threading.get_ident()


def test_the_close_writes_the_queued_records_in_order(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format=SHORT, non_blocking=True)

    for number in range(50):
        logger.emit(record(str(number)))
    logger.close()

    expected = "".join(f"{number}\n" for number in range(50))
    assert text(tmp_path / "app.log") == expected


def test_the_activity_of_the_caller_is_kept_when_non_blocking(
    tmp_path: Path, make: Factory
) -> None:
    logger = make(format="{trace_id}", non_blocking=True)

    with Activity("op", parent=ActivityContext(trace_id=TRACE_ID, span_id=SPAN_ID)):
        logger.emit(record())
    logger.flush()

    assert text(tmp_path / "app.log") == TRACE_ID + "\n"


def test_a_full_queue_drops_the_record_without_blocking(
    make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, non_blocking=True)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)

    def full(item: object) -> None:
        raise queue.Full

    monkeypatch.setattr(logger._queue, "put_nowait", full)
    logger.emit(record())

    assert len(reported) == 1


def test_a_failing_write_in_the_thread_goes_to_handle_error(
    make: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = make(format=SHORT, non_blocking=True)
    reported: list[logging.LogRecord] = []
    monkeypatch.setattr(logger, "handleError", reported.append)

    def failing(item: logging.LogRecord, line: str) -> None:
        raise OSError("disk")

    monkeypatch.setattr(logger, "_write", failing)
    logger.emit(record())
    logger.flush()

    assert len(reported) == 1
