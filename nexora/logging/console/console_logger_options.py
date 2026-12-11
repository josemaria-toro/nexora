from dataclasses import dataclass
from typing import TextIO

from nexora.logging.base_logger_options import BaseLoggerOptions


@dataclass(frozen=True)
class ConsoleLoggerOptions(BaseLoggerOptions):
    """Options of the console logger.

    It adds the streams to the options common to the writers, which are validated
    when they are created (see ``BaseLoggerOptions``).

    Attributes:
        stdout: The stream of the records below ``ERROR``; the standard output of
            the process, read when writing, when it is ``None``.
        stderr: The stream of the records ``ERROR`` and above; the standard error
            of the process, read when writing, when it is ``None``.
    """

    stdout: TextIO | None = None
    stderr: TextIO | None = None
