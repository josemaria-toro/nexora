import logging
import queue
import re
import threading
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import ClassVar, override

from nexora.diagnostics import Activity
from nexora.logging.base_logger_options import BaseLoggerOptions


class BaseLogger[O: BaseLoggerOptions](logging.Handler, ABC):
    """Handler of ``logging`` with the behaviour common to the writers.

    Each record is one line built from the format of the options; the trace, parent
    span and span identifiers are those of the current ``Activity`` when the record
    is written, or ``-``. Control characters (C0, DEL, C1, U+2028, U+2029) and lone
    surrogates in the message and the logger name are escaped as literal text. The
    traceback and the stack of the record follow the line with every physical line
    indented and escaped, so they can never look like a new record. A failure when
    writing never reaches the caller (``handleError``). Subclasses only decide where
    the line goes, in ``_write``.

    With ``non_blocking`` the line is built on the calling thread (so it carries
    its activity) and put on a bounded queue that one background thread writes in
    order; when the queue is full the record is dropped through ``handleError``.
    ``flush`` waits for the queue to drain and ``close`` drains it and stops the
    thread.

    Call ``attach`` to add it to ``logging``. It records no traces of its own,
    because they would re-enter it.

    Args:
        options: The options of the logger.
    """

    _NO_VALUE: ClassVar[str] = "-"
    _CONTINUATION: ClassVar[str] = "    "
    _UNSAFE: ClassVar[re.Pattern[str]] = re.compile(
        r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]"
    )
    _SHORT_ESCAPES: ClassVar[dict[str, str]] = {"\r": "\\r", "\n": "\\n", "\t": "\\t"}

    _QUEUE_SIZE: ClassVar[int] = 10_000

    def __init__(self, options: O) -> None:
        super().__init__(level=options.severity_level)
        self._options = options
        self._queue: queue.Queue[tuple[logging.LogRecord, str] | None] | None = None
        self._worker: threading.Thread | None = None
        if options.non_blocking:
            self._queue = queue.Queue(self._QUEUE_SIZE)
            self._worker = threading.Thread(
                target=self._drain,
                args=(self._queue,),
                name=type(self).__name__,
                daemon=True,
            )
            self._worker.start()

    def attach(self, logger: logging.Logger | None = None) -> None:
        """Add the handler to a logger, so its methods invoke it.

        It is added once. When the level of the logger is higher than the minimum
        severity, it is lowered to it; it is never raised.

        Args:
            logger: The logger; the root logger when it is ``None``.
        """
        target = logging.getLogger() if logger is None else logger
        if self not in target.handlers:
            target.addHandler(self)
        if target.getEffectiveLevel() > self.level:
            target.setLevel(self.level)

    def detach(self, logger: logging.Logger | None = None) -> None:
        """Remove the handler from a logger; it does nothing if it is not there.

        The level of the logger is not restored.

        Args:
            logger: The logger; the root logger when it is ``None``.
        """
        (logging.getLogger() if logger is None else logger).removeHandler(self)

    @override
    def emit(self, record: logging.LogRecord) -> None:
        """Write a record.

        Args:
            record: The record.
        """
        if not self._options.enabled or record.levelno < self.level:
            return
        try:
            line = self.format(record)
            if self._queue is None:
                self._write(record, line)
            else:
                self._queue.put_nowait((record, line))
        except Exception:  # logging reports it through handleError and never raises
            self.handleError(record)

    @override
    def flush(self) -> None:
        """Wait until every queued record has been written, if non-blocking."""
        if self._queue is not None and self._worker is not None:
            self._queue.join()

    @override
    def close(self) -> None:
        """Write the queued records, stop the thread and release the handler."""
        self._stop_worker()
        super().close()

    def _stop_worker(self) -> None:
        worker, self._worker = self._worker, None
        if worker is not None and self._queue is not None:
            self._queue.put(None)
            worker.join()

    def _drain(self, work: queue.Queue[tuple[logging.LogRecord, str] | None]) -> None:
        while (item := work.get()) is not None:
            record, line = item
            try:
                self._write(record, line)
            except Exception:  # never reaches the caller
                self.handleError(record)
            finally:
                work.task_done()
        work.task_done()

    @override
    def format(self, record: logging.LogRecord) -> str:
        """Build the line of a record from the format of the options.

        Args:
            record: The record.

        Returns:
            The line, followed by the indented traceback of the exception and the
            stack of the record if there are any.
        """
        activity = Activity.current()
        parent_span_id = None if activity is None else activity.parent_span_id
        fields = {
            "timestamp": datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "severity": record.levelname,
            "logger": self._escape(record.name),
            "trace_id": self._NO_VALUE if activity is None else activity.trace_id,
            "parent_span_id": parent_span_id or self._NO_VALUE,
            "span_id": self._NO_VALUE if activity is None else activity.span_id,
            "message": self._escape(record.getMessage()),
        }
        text = self._options.format.format(**fields)
        formatter = logging.Formatter()
        if record.exc_info and record.exc_info[0] is not None:
            text += self._continuation(formatter.formatException(record.exc_info))
        if record.stack_info:
            text += self._continuation(formatter.formatStack(record.stack_info))
        return text

    @staticmethod
    def _replacement(match: re.Match[str]) -> str:
        character = match.group()
        short = BaseLogger._SHORT_ESCAPES.get(character)
        if short is not None:
            return short
        code = ord(character)
        return f"\\x{code:02x}" if code <= 0xFF else f"\\u{code:04x}"

    @staticmethod
    def _escape(value: str) -> str:
        return BaseLogger._UNSAFE.sub(BaseLogger._replacement, value)

    @staticmethod
    def _continuation(value: str) -> str:
        lines = (BaseLogger._escape(line) for line in value.rstrip("\n").split("\n"))
        return "".join("\n" + BaseLogger._CONTINUATION + line for line in lines)

    @abstractmethod
    def _write(self, record: logging.LogRecord, line: str) -> None:
        """Send a line to its destination; any exception goes to ``handleError``."""
