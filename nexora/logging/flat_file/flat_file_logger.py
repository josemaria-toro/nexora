import logging
import os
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
    ``handleError`` and writing continues in the current file; after a failed
    rename the size count restarts, so the rotation is tried again only after
    another ``max_bytes`` have been written. If the file cannot be reopened after
    a rotation, the error goes to ``handleError``, the record is lost and the
    file is reopened on the next record, until it succeeds. When ``max_files``
    is set, after each rotation the rotated files with the lowest numbers beyond
    that count are deleted (never the active file or files with other names); a
    failure deleting goes to ``handleError``.

    The directory is created with mode ``0o700`` and the file with mode ``0o600``
    (both subject to the umask), and a file that is a symbolic link is never
    opened. Characters that cannot be encoded as UTF-8, such as lone surrogates,
    are written as backslash escapes instead of losing the record.

    The line, the attachment to ``logging`` and the handling of failures are those
    of ``BaseLogger``. Several processes must not write the same file. Call
    ``close`` to release the file.

    Args:
        options: The options of the logger.

    Raises:
        ConfigurationError: If the directory cannot be created or the file cannot
            be opened.
    """

    _DIRECTORY_MODE = 0o700
    _FILE_MODE = 0o600
    _ENCODING = "utf-8"
    _ERRORS = "backslashreplace"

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
            self._path.parent.mkdir(
                mode=self._DIRECTORY_MODE, parents=True, exist_ok=True
            )
            stream = self._open()
            self._stream: IO[str] | None = stream
            try:
                self._size = os.fstat(stream.fileno()).st_size
                self._last_number = self._highest_number()
            except OSError:
                stream.close()
                raise
        except OSError:
            raise ConfigurationError(
                f"The log file cannot be opened: {self._path}"
            ) from None

    @override
    def close(self) -> None:
        """Close the file and release the handler."""
        self._stop_worker()
        self.acquire()
        try:
            if self._stream is not None:
                self._stream.close()
        finally:
            self.release()
        super().close()

    def _highest_number(self) -> int:
        return max(self._numbered(), default=0)

    def _numbered(self) -> dict[int, Path]:
        return {
            int(match.group(1)): entry
            for entry in self._path.parent.iterdir()
            if (match := self._pattern.fullmatch(entry.name))
        }

    def _open(self) -> IO[str]:
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(self._path, flags, self._FILE_MODE)
        try:
            return os.fdopen(
                descriptor,
                "a",
                encoding=self._ENCODING,
                errors=self._ERRORS,
                newline="\n",
            )
        except BaseException:
            os.close(descriptor)
            raise

    def _prune(self, record: logging.LogRecord) -> None:
        keep = self._options.max_files
        if keep is None:
            return
        try:
            numbered = self._numbered()
            for number in sorted(numbered)[: max(len(numbered) - keep, 0)]:
                numbered[number].unlink()
        except OSError:
            self.handleError(record)

    def _reopen(self, record: logging.LogRecord) -> IO[str] | None:
        try:
            stream = self._open()
            try:
                self._size = os.fstat(stream.fileno()).st_size
            except OSError:
                stream.close()
                raise
        except OSError:
            self._stream = None
            self.handleError(record)
            return None
        self._stream = stream
        return stream

    def _rotate(self, record: logging.LogRecord, stream: IO[str]) -> None:
        try:
            number = max(self._last_number, self._highest_number()) + 1
        except OSError:
            self.handleError(record)
            return
        stream.close()
        self._stream = None
        self._last_number = number
        target = self._path.with_name(f"{self._stem}.{number}{self._suffix}")
        try:
            self._path.rename(target)
        except OSError:
            self.handleError(record)
        if self._reopen(record) is not None:
            self._size = 0
            self._prune(record)

    @override
    def _write(self, record: logging.LogRecord, line: str) -> None:
        data = line + "\n"
        size = len(data.encode(self._ENCODING, self._ERRORS))
        stream = self._stream or self._reopen(record)
        if stream is None:
            return
        if self._size > 0 and self._size + size > self._options.max_bytes:
            self._rotate(record, stream)
            stream = self._stream
            if stream is None:
                return
        stream.write(data)
        stream.flush()
        self._size += size
