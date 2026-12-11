from dataclasses import dataclass
from pathlib import Path

from nexora.errors import ConfigurationError
from nexora.logging.base_logger_options import BaseLoggerOptions


@dataclass(frozen=True)
class FlatFileLoggerOptions(BaseLoggerOptions):
    """Options of the flat file logger.

    It adds the location and the size limit of the file to the options common to
    the writers, which are validated when they are created (see
    ``BaseLoggerOptions``).

    Attributes:
        directory: The directory of the files; it is created if it does not exist.
        file_name: The name of the active file, without a path.
        max_bytes: The maximum size of the active file, in bytes, before it is
            rotated.
        max_files: The maximum number of rotated files kept, not counting the
            active one; after each rotation the ones with the lowest numbers
            beyond it are deleted. ``None`` keeps all of them.

    Raises:
        ConfigurationError: If the directory or the file name is empty, the file
            name is ``.``, ``..`` or contains a path separator or a null
            character, the maximum size is not an integer of at least 1, or the
            maximum number of files is neither ``None`` nor an integer of at least 1.
    """

    directory: str | Path = "logs"
    file_name: str = "app.log"
    max_bytes: int = 10 * 1024 * 1024
    max_files: int | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if not str(self.directory):
            raise ConfigurationError("The directory cannot be empty")
        if not self.file_name:
            raise ConfigurationError("The file name cannot be empty")
        if self.file_name in (".", "..") or any(
            character in self.file_name for character in ("/", "\\", "\0")
        ):
            raise ConfigurationError("The file name is not valid")
        if isinstance(self.max_bytes, bool) or self.max_bytes < 1:
            raise ConfigurationError("The maximum size must be at least 1 byte")

        if self.max_files is not None and (
            isinstance(self.max_files, bool) or self.max_files < 1
        ):
            raise ConfigurationError("The maximum number of files must be at least 1")

    @property
    def path(self) -> Path:
        """The path of the active file."""
        return Path(self.directory) / self.file_name
