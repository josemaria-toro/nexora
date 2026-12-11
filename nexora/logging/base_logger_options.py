import logging
import string
from dataclasses import dataclass
from typing import ClassVar

from nexora.errors import ConfigurationError


@dataclass(frozen=True)
class BaseLoggerOptions:
    """Options common to the writers of the logging component.

    The options are validated when they are created, so an invalid set of options
    cannot exist.

    The format is a template with the named placeholders ``{timestamp}``,
    ``{severity}``, ``{logger}``, ``{trace_id}``, ``{parent_span_id}``,
    ``{span_id}`` and ``{message}``, which may use format specifications such as
    ``{severity:<8}``.

    Attributes:
        enabled: Whether the logger writes; when it is ``False`` nothing is written.
        min_severity: The minimum severity written: a level of ``logging`` or its
            name in any case.
        format: The template of each record.
        non_blocking: Whether the writing is done by a background thread, so the
            caller never waits for the I/O; records still queued are written when
            the logger is flushed or closed.

    Raises:
        ConfigurationError: If the severity is unknown or negative, or the format is
            empty, has an unknown placeholder or cannot be applied, or
            ``non_blocking`` is not a boolean.
    """

    DEFAULT_FORMAT: ClassVar[str] = (
        "{timestamp} | {severity} | {logger} | {trace_id} | {parent_span_id} | "
        "{span_id} | {message}"
    )
    PLACEHOLDERS: ClassVar[frozenset[str]] = frozenset(
        {
            "timestamp",
            "severity",
            "logger",
            "trace_id",
            "parent_span_id",
            "span_id",
            "message",
        }
    )

    enabled: bool = True
    min_severity: int | str = logging.INFO
    format: str = DEFAULT_FORMAT
    non_blocking: bool = False

    def __post_init__(self) -> None:
        self._resolve_severity()
        self._check_format()
        if not isinstance(self.non_blocking, bool):
            raise ConfigurationError("The non-blocking option must be a boolean")

    @property
    def severity_level(self) -> int:
        """The minimum severity as a level of ``logging``."""
        return self._resolve_severity()

    def _check_format(self) -> None:
        if not self.format:
            raise ConfigurationError("The format cannot be empty")
        try:
            names = [name for _, name, _, _ in string.Formatter().parse(self.format)]
            if any(
                name is not None and name not in self.PLACEHOLDERS for name in names
            ):
                raise ConfigurationError("The format has an unknown placeholder")
            self.format.format(**dict.fromkeys(self.PLACEHOLDERS, "x"))
        except (ValueError, KeyError, IndexError, TypeError):
            raise ConfigurationError("The format is not valid") from None

    def _resolve_severity(self) -> int:
        value = self.min_severity
        if isinstance(value, bool):
            raise ConfigurationError("The minimum severity is not valid")
        if isinstance(value, int):
            if value < 0:
                raise ConfigurationError("The minimum severity cannot be negative")
            return value
        level = logging.getLevelNamesMapping().get(value.strip().upper())
        if level is None:
            raise ConfigurationError("The minimum severity is unknown")
        return level
