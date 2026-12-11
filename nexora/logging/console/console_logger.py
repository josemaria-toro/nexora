import logging
import sys
from typing import TextIO, override

from nexora.logging.base_logger import BaseLogger
from nexora.logging.console.console_logger_options import ConsoleLoggerOptions


class ConsoleLogger(BaseLogger[ConsoleLoggerOptions]):
    """Handler of ``logging`` that writes each record to the console.

    Records of severity ``ERROR`` and above go to standard error and the rest to
    standard output. The line, the attachment to ``logging`` and the handling of
    failures are those of ``BaseLogger``. Characters that the encoding of the stream
    cannot represent are written as backslash escapes instead of losing the record.

    Args:
        options: The options of the logger.
    """

    def _stream_for(self, record: logging.LogRecord) -> TextIO:
        if record.levelno >= logging.ERROR:
            return sys.stderr if self._options.stderr is None else self._options.stderr
        return sys.stdout if self._options.stdout is None else self._options.stdout

    @override
    def _write(self, record: logging.LogRecord, line: str) -> None:
        stream = self._stream_for(record)
        encoding = getattr(stream, "encoding", None)
        data = line + "\n"
        if encoding:
            data = data.encode(encoding, "backslashreplace").decode(encoding)
        stream.write(data)
        stream.flush()
