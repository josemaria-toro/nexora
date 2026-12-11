import asyncio
import io
import logging
import threading
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest

from nexora.diagnostics import Activity, ActivityContext
from nexora.logging import ConsoleLogger, ConsoleLoggerOptions

CREATED = datetime(2026, 1, 2, 3, 4, 5, 123000, tzinfo=UTC).timestamp()
TIMESTAMP = "2026-01-02T03:04:05.123Z"
TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
SPAN_ID = "00f067aa0ba902b7"


class Streams:
    """The two in-memory streams of a logger."""

    def __init__(self) -> None:
        self.out = io.StringIO()
        self.err = io.StringIO()


@pytest.fixture
def streams() -> Streams:
    return Streams()


def make(streams: Streams, **options: object) -> ConsoleLogger:
    return ConsoleLogger(
        ConsoleLoggerOptions(stdout=streams.out, stderr=streams.err, **options)  # type: ignore[arg-type]
    )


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
def isolated_logger() -> Iterator[logging.Logger]:
    logger = logging.getLogger("tests.console_logger")
    logger.handlers.clear()
    logger.setLevel(logging.NOTSET)
    yield logger
    logger.handlers.clear()
    logger.setLevel(logging.NOTSET)


def test_it_is_a_logging_handler(streams: Streams) -> None:
    handler = make(streams)

    assert isinstance(handler, logging.Handler)
    assert handler.level == logging.INFO


def test_the_default_line_without_an_activity(streams: Streams) -> None:
    make(streams).handle(record())

    assert streams.out.getvalue() == (
        f"{TIMESTAMP} | INFO | app.orders | - | - | - | Order 7 created\n"
    )
    assert streams.err.getvalue() == ""


def test_the_arguments_of_the_message_are_applied(streams: Streams) -> None:
    make(streams).handle(record("Order %s of %d", args=("A", 7)))

    assert "Order A of 7" in streams.out.getvalue()


def test_a_custom_format(streams: Streams) -> None:
    make(streams, format="{severity}: {message}").handle(
        record("disk full", logging.WARNING)
    )

    assert streams.out.getvalue() == "WARNING: disk full\n"


def test_a_format_specification_is_applied(streams: Streams) -> None:
    make(streams, format="[{severity:<8}] {message}").handle(record("x"))

    assert streams.out.getvalue() == "[INFO    ] x\n"


@pytest.mark.parametrize("message", ["{message}", "{0}", "{", "}", "{unknown}"])
def test_braces_in_a_message_are_written_as_they_are(
    streams: Streams, message: str
) -> None:
    make(streams, format="{message}").handle(record(message.replace("%", "%%")))

    assert streams.out.getvalue() == message + "\n"


def test_records_below_the_minimum_severity_are_not_written(streams: Streams) -> None:
    handler = make(streams, min_severity="warning")

    handler.handle(record(level=logging.INFO))
    handler.handle(record(level=logging.WARNING))

    assert streams.out.getvalue().count("\n") == 1
    assert "WARNING" in streams.out.getvalue()


def test_a_disabled_logger_writes_nothing(streams: Streams) -> None:
    handler = make(streams, enabled=False)

    handler.handle(record(level=logging.CRITICAL))
    handler.handle(record(level=logging.INFO))

    assert streams.out.getvalue() == ""
    assert streams.err.getvalue() == ""


@pytest.mark.parametrize("level", [logging.ERROR, logging.CRITICAL])
def test_errors_and_critical_records_go_to_standard_error(
    streams: Streams, level: int
) -> None:
    make(streams).handle(record(level=level))

    assert streams.out.getvalue() == ""
    assert streams.err.getvalue().count("\n") == 1


@pytest.mark.parametrize("level", [logging.DEBUG, logging.INFO, logging.WARNING])
def test_the_other_records_go_to_standard_output(streams: Streams, level: int) -> None:
    make(streams, min_severity=logging.DEBUG).handle(record(level=level))

    assert streams.err.getvalue() == ""
    assert streams.out.getvalue().count("\n") == 1


def test_the_process_streams_are_used_by_default(
    capsys: pytest.CaptureFixture[str],
) -> None:
    handler = ConsoleLogger(ConsoleLoggerOptions())

    handler.handle(record("to out"))
    handler.handle(record("to err", logging.ERROR))

    captured = capsys.readouterr()
    assert "to out" in captured.out
    assert "to err" in captured.err
    assert "to err" not in captured.out


def test_the_process_streams_are_read_when_writing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = ConsoleLogger(ConsoleLoggerOptions())
    replaced = io.StringIO()
    monkeypatch.setattr("sys.stdout", replaced)

    handler.handle(record("late"))

    assert "late" in replaced.getvalue()


def test_line_breaks_are_escaped_in_the_message_and_the_logger_name(
    streams: Streams,
) -> None:
    forged = f"{TIMESTAMP} | CRITICAL | root | - | - | - | forged"

    make(streams).handle(record(f"first\r\n{forged}", name="app\n.evil"))

    output = streams.out.getvalue()
    assert output.count("\n") == 1
    assert "first\\r\\n" in output
    assert "app\\n.evil" in output


def test_the_traceback_follows_the_line(streams: Streams) -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        failing = record("failed", logging.ERROR)
        failing.exc_info = sys.exc_info()

    make(streams).handle(failing)

    lines = streams.err.getvalue().splitlines()
    assert lines[0].endswith("| failed")
    assert lines[1].startswith("    Traceback")
    assert lines[-1] == "    ValueError: boom"


def test_an_empty_exception_info_adds_nothing(streams: Streams) -> None:
    plain = record("fine")
    plain.exc_info = (None, None, None)

    make(streams).handle(plain)

    assert streams.out.getvalue().count("\n") == 1


def test_the_stack_is_written_after_the_line(streams: Streams) -> None:
    stacked = record("with stack")
    stacked.stack_info = "Stack (most recent call last):\n  File x"

    make(streams).handle(stacked)

    lines = streams.out.getvalue().splitlines()
    assert lines[0].endswith("| with stack")
    assert lines[1].startswith("    Stack (most recent call last)")


class FailingStream(io.StringIO):
    """Stream that fails when written to."""

    def write(self, text: str) -> int:
        raise OSError("closed")


def test_a_failing_stream_does_not_raise(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(logging, "raiseExceptions", False)
    handler = ConsoleLogger(ConsoleLoggerOptions(stdout=FailingStream()))

    handler.handle(record())

    assert capsys.readouterr().err == ""


def test_a_failing_stream_is_reported_through_handle_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handled: list[logging.LogRecord] = []
    handler = ConsoleLogger(ConsoleLoggerOptions(stdout=FailingStream()))
    monkeypatch.setattr(handler, "handleError", handled.append)
    original = record()

    handler.handle(original)

    assert handled == [original]


def test_a_message_that_cannot_be_formatted_does_not_raise(
    monkeypatch: pytest.MonkeyPatch, streams: Streams
) -> None:
    monkeypatch.setattr(logging, "raiseExceptions", False)
    bad = record("%d", args=("not a number",))

    make(streams).handle(bad)

    assert streams.out.getvalue() == ""


def test_the_fields_of_the_current_activity_are_written(streams: Streams) -> None:
    remote = ActivityContext(TRACE_ID, SPAN_ID)
    handler = make(streams, format="{trace_id}|{parent_span_id}|{span_id}")

    with Activity("request", remote) as activity:
        handler.handle(record())

    assert streams.out.getvalue() == f"{TRACE_ID}|{SPAN_ID}|{activity.span_id}\n"


def test_a_root_activity_has_no_parent_span(streams: Streams) -> None:
    handler = make(streams, format="{trace_id}|{parent_span_id}|{span_id}")

    with Activity("root") as activity:
        handler.handle(record())

    assert streams.out.getvalue() == f"{activity.trace_id}|-|{activity.span_id}\n"


def test_without_an_activity_the_fields_are_dashes(streams: Streams) -> None:
    make(streams, format="{trace_id}|{parent_span_id}|{span_id}").handle(record())

    assert streams.out.getvalue() == "-|-|-\n"


async def test_concurrent_tasks_write_their_own_identifiers(streams: Streams) -> None:
    handler = make(streams, format="{message}|{trace_id}|{span_id}")
    gate = asyncio.Event()
    expected: dict[str, tuple[str, str]] = {}

    async def request(name: str) -> None:
        with Activity(name) as activity:
            expected[name] = (activity.trace_id, activity.span_id)
            await gate.wait()
            handler.handle(record(name))

    tasks = [asyncio.create_task(request(f"task-{i}")) for i in range(4)]
    await asyncio.sleep(0)
    gate.set()
    await asyncio.gather(*tasks)

    written = [line.split("|") for line in streams.out.getvalue().splitlines()]
    assert len(written) == 4
    for name, trace_id, span_id in written:
        assert expected[name] == (trace_id, span_id)


def test_attached_to_a_logger_it_is_invoked_by_its_methods(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    make(streams).attach(isolated_logger)

    isolated_logger.info("through logging")

    assert "through logging" in streams.out.getvalue()
    assert "tests.console_logger" in streams.out.getvalue()


def test_a_logger_below_the_one_attached_invokes_it(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    make(streams).attach(isolated_logger)

    logging.getLogger("tests.console_logger.child").warning("from the child")

    assert "from the child" in streams.out.getvalue()


def test_attaching_twice_writes_once(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    handler = make(streams)
    handler.attach(isolated_logger)
    handler.attach(isolated_logger)

    isolated_logger.info("once")

    assert streams.out.getvalue().count("once") == 1
    assert isolated_logger.handlers == [handler]


def test_attach_lowers_a_higher_level(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    isolated_logger.setLevel(logging.WARNING)

    make(streams, min_severity="info").attach(isolated_logger)
    isolated_logger.info("now visible")

    assert isolated_logger.level == logging.INFO
    assert "now visible" in streams.out.getvalue()


def test_attach_does_not_raise_a_lower_level(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    isolated_logger.setLevel(logging.DEBUG)

    make(streams, min_severity="info").attach(isolated_logger)

    assert isolated_logger.level == logging.DEBUG


def test_detach_stops_the_output(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    handler = make(streams)
    handler.attach(isolated_logger)
    handler.detach(isolated_logger)

    isolated_logger.info("nobody listens")

    assert streams.out.getvalue() == ""
    assert isolated_logger.handlers == []


def test_detach_when_it_is_not_attached_has_no_effect(
    streams: Streams, isolated_logger: logging.Logger
) -> None:
    make(streams).detach(isolated_logger)

    assert isolated_logger.handlers == []


def test_the_root_logger_is_used_by_default(streams: Streams) -> None:
    root = logging.getLogger()
    saved_level = root.level
    saved_handlers = list(root.handlers)
    handler = make(streams)
    try:
        handler.attach()
        assert handler in root.handlers
        logging.getLogger("tests.console_logger.other").info("to the root")
        assert "to the root" in streams.out.getvalue()
        handler.detach()
        assert handler not in root.handlers
    finally:
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)


def test_characters_the_stream_cannot_encode_are_escaped(streams: Streams) -> None:
    raw = io.BytesIO()
    ascii_stream = io.TextIOWrapper(raw, encoding="ascii", errors="strict")
    logger = ConsoleLogger(
        ConsoleLoggerOptions(
            stdout=ascii_stream, stderr=streams.err, format="{message}"
        )
    )

    logger.emit(record("caf\u00e9 \udc80"))
    ascii_stream.flush()

    assert raw.getvalue() == b"caf\\xe9 \\udc80\n"


def test_the_console_is_written_by_another_thread_when_non_blocking(
    streams: Streams, monkeypatch: pytest.MonkeyPatch
) -> None:
    handler = make(streams, format="{message}", non_blocking=True)
    threads: list[int] = []
    original = ConsoleLogger._write

    def spy(self: ConsoleLogger, item: logging.LogRecord, line: str) -> None:
        threads.append(threading.get_ident())
        original(self, item, line)

    monkeypatch.setattr(ConsoleLogger, "_write", spy)
    handler.handle(record("a"))
    handler.handle(record("b", logging.ERROR))
    handler.flush()
    handler.close()

    assert streams.out.getvalue() == "a\n"
    assert streams.err.getvalue() == "b\n"
    assert threads and set(threads) != {threading.get_ident()}


def test_the_console_is_blocking_by_default(streams: Streams) -> None:
    make(streams, format="{message}").handle(record("a"))

    assert streams.out.getvalue() == "a\n"
