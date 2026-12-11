import logging
import secrets
from collections.abc import Callable
from contextvars import ContextVar, Token
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Self

from nexora.diagnostics.activity_context import ActivityContext
from nexora.diagnostics.activity_trace_flags import ActivityTraceFlags

logger = logging.getLogger(__name__)

_current: ContextVar["Activity | None"] = ContextVar(
    "nexora_current_activity", default=None
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Activity:
    """An operation of a trace, with the identity defined by W3C Trace Context.

    A root activity starts a new trace; a child keeps the trace identifier of its
    parent, gets a new span identifier and records the span identifier of its
    parent. The parent is the given context (for example parsed from a request
    header) or, by default, the current activity. The identifiers are available as
    soon as the activity is created.

    The activity is started and stopped with a ``with`` block, also inside
    asynchronous code. While it runs it is the current activity of its execution
    context: every asyncio task and every thread has its own, a task sees the
    activity of the task that created it, and a new thread starts with none (use
    ``contextvars.copy_context().run`` to continue an activity in a thread).

    Args:
        operation_name: The name of the operation.
        parent: The context of the parent, for example from request headers; the
            current activity when it is ``None``.
        clock: Function that returns the current time as a timezone-aware UTC
            ``datetime``; ``datetime.now(UTC)`` by default.
    """

    def __init__(
        self,
        operation_name: str,
        parent: ActivityContext | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._operation_name = operation_name
        self._clock = clock or _utc_now
        self._parent: Activity | None = None
        parent_context = parent
        if parent_context is None:
            self._parent = _current.get()
            parent_context = None if self._parent is None else self._parent.context
        self._parent_span_id = (
            None if parent_context is None else parent_context.span_id
        )
        trace_id = (
            self._new_id(16) if parent_context is None else parent_context.trace_id
        )
        trace_flags = (
            ActivityTraceFlags.RECORDED
            if parent_context is None
            else parent_context.trace_flags
        )
        trace_state = None if parent_context is None else parent_context.trace_state
        self._context = ActivityContext(
            trace_id, self._new_id(8), trace_flags, trace_state
        )
        self._start_time: datetime | None = None
        self._end_time: datetime | None = None
        self._duration = timedelta(0)
        self._token: Token[Activity | None] | None = None

    def __enter__(self) -> Self:
        if self._start_time is not None:
            raise RuntimeError("The activity has already been started")
        self._start_time = self._clock()
        self._token = _current.set(self)
        logger.debug(
            "Started the activity %r: trace_id=%s span_id=%s",
            self._operation_name,
            self.trace_id,
            self.span_id,
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._start_time is None or self._token is None:
            raise RuntimeError("The activity has not been started")
        self._end_time = self._clock()
        self._duration = self._end_time - self._start_time
        _current.reset(self._token)
        logger.debug(
            "Stopped the activity %r: trace_id=%s span_id=%s",
            self._operation_name,
            self.trace_id,
            self.span_id,
        )

    @property
    def context(self) -> ActivityContext:
        """The identity of the activity, ready to be written in an outgoing header."""
        return self._context

    @property
    def duration(self) -> timedelta:
        """The time the activity ran; zero until it ends."""
        return self._duration

    @property
    def end_time(self) -> datetime | None:
        """The UTC time the activity ended; ``None`` until it ends."""
        return self._end_time

    @property
    def operation_name(self) -> str:
        """The name of the operation."""
        return self._operation_name

    @property
    def parent(self) -> "Activity | None":
        """The parent activity; ``None`` for a root or for a remote parent."""
        return self._parent

    @property
    def parent_span_id(self) -> str | None:
        """The span identifier of the parent; ``None`` for a root."""
        return self._parent_span_id

    @property
    def span_id(self) -> str:
        """The identifier of the span."""
        return self._context.span_id

    @property
    def start_time(self) -> datetime | None:
        """The UTC time the activity started; ``None`` until it starts."""
        return self._start_time

    @property
    def trace_flags(self) -> ActivityTraceFlags:
        """The trace flags."""
        return self._context.trace_flags

    @property
    def trace_id(self) -> str:
        """The identifier of the trace."""
        return self._context.trace_id

    @property
    def trace_state(self) -> str | None:
        """The ``tracestate`` text of the parent context, unchanged."""
        return self._context.trace_state

    @staticmethod
    def current() -> "Activity | None":
        """Return the activity that is running in the current execution context.

        Returns:
            The current activity, or ``None`` when there is none.
        """
        return _current.get()

    @staticmethod
    def _new_id(byte_count: int) -> str:
        while True:
            value = secrets.token_hex(byte_count)
            if value.strip("0"):
                return value
