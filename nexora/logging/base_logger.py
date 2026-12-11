import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import ClassVar, override

from nexora.diagnostics import Activity
from nexora.logging.base_logger_options import BaseLoggerOptions


class BaseLogger[O: BaseLoggerOptions](logging.Handler, ABC):
    """Handler of ``logging`` with the behaviour common to the writers.

    Each record is one line built from the format of the options; the trace, parent
    span and span identifiers are those of the current ``Activity`` when the record
    is written, or ``-``. Line breaks of the message and of the logger name are
    escaped, and the traceback of an exception follows the line. A failure when
    writing never reaches the caller (``handleError``). Subclasses only decide where
    the line goes, in ``_write``.

    Call ``attach`` to add it to ``logging``. It records no traces of its own,
    because they would re-enter it.

    Args:
        options: The options of the logger.
    """

    _NO_VALUE: ClassVar[str] = "-"

    def __init__(self, options: O) -> None:
        super().__init__(level=options.severity_level)
        self._options = options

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
            self._write(record, self.format(record))
        except Exception:  # logging reports it through handleError and never raises
            self.handleError(record)

    @override
    def format(self, record: logging.LogRecord) -> str:
        """Build the line of a record from the format of the options.

        Args:
            record: The record.

        Returns:
            The line, followed by the traceback of the exception if there is one.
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
            text += "\n" + formatter.formatException(record.exc_info)
        if record.stack_info:
            text += "\n" + formatter.formatStack(record.stack_info)
        return text

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("\r", "\\r").replace("\n", "\\n")

    @abstractmethod
    def _write(self, record: logging.LogRecord, line: str) -> None:
        """Send a line to its destination; any exception goes to ``handleError``."""
