import logging
import re
from dataclasses import dataclass
from typing import ClassVar, Self

from nexora.diagnostics.activity_trace_flags import ActivityTraceFlags
from nexora.errors import TraceContextError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ActivityContext:
    """The identity of a span, as defined by the W3C Trace Context standard.

    It is created from the values of the ``traceparent`` and ``tracestate`` HTTP
    headers with ``parse`` or ``try_parse``, and written back with
    ``to_traceparent``. The values are validated when it is created.

    Attributes:
        trace_id: The identifier of the trace, 32 lower-case hexadecimal characters
            that are not all zeros.
        span_id: The identifier of the span, 16 lower-case hexadecimal characters
            that are not all zeros.
        trace_flags: The trace flags.
        trace_state: The ``tracestate`` text, carried unchanged and never
            interpreted; ``None`` when there is none or it is not valid.

    Raises:
        TraceContextError: If an identifier is not valid.
    """

    MAX_TRACE_STATE_LENGTH: ClassVar[int] = 512
    _TRACE_ID: ClassVar[re.Pattern[str]] = re.compile(r"[0-9a-f]{32}")
    _SPAN_ID: ClassVar[re.Pattern[str]] = re.compile(r"[0-9a-f]{16}")
    MAX_TRACE_STATE_MEMBERS: ClassVar[int] = 32
    _TRACE_STATE_MEMBER: ClassVar[re.Pattern[str]] = re.compile(
        r"(?:[a-z][a-z0-9_*/-]{0,255}"
        r"|[a-z0-9][a-z0-9_*/-]{0,240}@[a-z][a-z0-9_*/-]{0,13})"
        r"=[\x20-\x2b\x2d-\x3c\x3e-\x7e]{0,255}[\x21-\x2b\x2d-\x3c\x3e-\x7e]"
    )
    _TRACEPARENT: ClassVar[re.Pattern[str]] = re.compile(
        r"(?P<version>[0-9a-f]{2})-(?P<trace_id>[0-9a-f]{32})"
        r"-(?P<span_id>[0-9a-f]{16})-(?P<flags>[0-9a-f]{2})(?P<rest>-.*)?"
    )

    trace_id: str
    span_id: str
    trace_flags: ActivityTraceFlags = ActivityTraceFlags.RECORDED
    trace_state: str | None = None

    def __post_init__(self) -> None:
        if not self._TRACE_ID.fullmatch(self.trace_id) or not self.trace_id.strip("0"):
            raise TraceContextError("The trace identifier is not valid")
        if not self._SPAN_ID.fullmatch(self.span_id) or not self.span_id.strip("0"):
            raise TraceContextError("The span identifier is not valid")

    @classmethod
    def parse(cls, traceparent: str, tracestate: str | None = None) -> Self:
        """Create a context from the values of the trace headers.

        Version ``00`` must have exactly four fields; a later version up to ``fe``
        is read from its first four fields, ignoring what follows; ``ff`` is not
        valid. Only the recorded bit of the flags is kept. A ``tracestate`` longer
        than 512 characters, or that does not follow the W3C grammar (printable
        ASCII ``key=value`` members, at most 32), is discarded.

        Args:
            traceparent: The value of the ``traceparent`` header.
            tracestate: The value of the ``tracestate`` header, if any.

        Returns:
            The context.

        Raises:
            TraceContextError: If ``traceparent`` is not valid. The message does
                not contain its text.
        """
        match = cls._TRACEPARENT.fullmatch(traceparent)
        if match is None:
            raise cls._invalid_header()
        version = match["version"]
        if version == "ff" or (version == "00" and match["rest"] is not None):
            raise cls._invalid_header()
        flags = ActivityTraceFlags(
            int(match["flags"], 16) & ActivityTraceFlags.RECORDED
        )
        state = cls._valid_trace_state(tracestate)
        try:
            context = cls(match["trace_id"], match["span_id"], flags, state)
        except TraceContextError:
            raise cls._invalid_header() from None
        logger.debug(
            "Parsed traceparent: trace_id=%s span_id=%s version=%s",
            context.trace_id,
            context.span_id,
            version,
        )
        return context

    def to_traceparent(self) -> str:
        """Write the context as the value of a ``traceparent`` header.

        Returns:
            The text, always of version ``00``.
        """
        return f"00-{self.trace_id}-{self.span_id}-{int(self.trace_flags):02x}"

    @classmethod
    def try_parse(cls, traceparent: str, tracestate: str | None = None) -> Self | None:
        """Create a context from the values of the trace headers, if they are valid.

        Args:
            traceparent: The value of the ``traceparent`` header.
            tracestate: The value of the ``tracestate`` header, if any.

        Returns:
            The context, or ``None`` when ``traceparent`` is not valid, so that the
            request starts a new trace.
        """
        try:
            return cls.parse(traceparent, tracestate)
        except TraceContextError:
            return None

    @staticmethod
    def _invalid_header() -> TraceContextError:
        logger.warning("The traceparent header is not valid")
        return TraceContextError("The traceparent header is not valid")

    @classmethod
    def _valid_trace_state(cls, tracestate: str | None) -> str | None:
        if not tracestate:
            return None
        if len(tracestate) <= cls.MAX_TRACE_STATE_LENGTH:
            members = tracestate.split(",")
            if len(members) <= cls.MAX_TRACE_STATE_MEMBERS and all(
                cls._TRACE_STATE_MEMBER.fullmatch(member.strip(" \t"))
                for member in members
            ):
                return tracestate
        logger.warning("The tracestate header is not valid and is discarded")
        return None
