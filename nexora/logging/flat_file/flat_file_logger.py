import logging
import re
from pathlib import Path
from typing import IO, override

from nexora.errors import ConfigurationError
from nexora.logging.base_logger import BaseLogger
from nexora.logging.flat_file.flat_file_logger_options import FlatFileLoggerOptions


class FlatFileLogger(BaseLogger[FlatFileLoggerOptions]):
    """Handler of ``logging`` that writes each record to a plain text file.

    The file is created, with its directory, when the logger is created. When the
    next record would make the file exceed the maximum size, the file is renamed
    with an autonumeric suffix before the extension (``app.1.log``, ``app.2.log``…,
    the highest number in the directory plus one) and a new file with the
    configured name is started. A record larger than the maximum is written whole,
    alone, in a fresh file. If the rotation fails, the error goes to
    ``handleError`` and writing continues in the current file.

    The line, the attachment to ``logging`` and the handling of failures are those
    of ``BaseLogger``. Several processes must not write the same file. Call
    ``close`` to release the file.

    Args:
        options: The options of the logger.

    Raises:
        ConfigurationError: If the directory cannot be created or the file cannot
            be opened.
    """

    def __init__(self, options: FlatFileLoggerOptions) -> None:
        super().__init__(options)
        self._path = options.path
        stem = Path(options.file_name).stem
        self._suffix = Path(options.file_name).suffix
        self._stem = stem
        self._pattern = re.compile(
            rf"{re.escape(stem)}\.(\d+){re.escape(self._suffix)}"
        )
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._stream = self._open()
            self._size = self._path.stat().st_size
        except OSError:
            raise ConfigurationError(
                f"The log file cannot be opened: {self._path}"
            ) from None
        self._last_number = self._highest_number()

    @override
    def close(self) -> None:
        """Close the file and release the handler."""
        self.acquire()
        try:
            self._stream.close()
        finally:
            self.release()
        super().close()

    def _highest_number(self) -> int:
        numbers = [
            int(match.group(1))
            for entry in self._path.parent.iterdir()
            if (match := self._pattern.fullmatch(entry.name))
        ]
        return max(numbers, default=0)

    def _open(self) -> IO[str]:
        return self._path.open("a", encoding="utf-8", newline="\n")

    def _rotate(self, record: logging.LogRecord) -> None:
        self._stream.close()
        self._last_number = max(self._last_number, self._highest_number()) + 1
        target = self._path.with_name(f"{self._stem}.{self._last_number}{self._suffix}")
        try:
            self._path.rename(target)
            self._size = 0
        except OSError:
            self.handleError(record)
        self._stream = self._open()

    @override
    def _write(self, record: logging.LogRecord, line: str) -> None:
        data = line + "\n"
        size = len(data.encode("utf-8"))
        if self._size > 0 and self._size + size > self._options.max_bytes:
            self._rotate(record)
        self._stream.write(data)
        self._stream.flush()
        self._size += size
