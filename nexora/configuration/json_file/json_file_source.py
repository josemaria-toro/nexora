import asyncio
import json
import logging
from pathlib import Path
from typing import override

from nexora.configuration.base_source import BaseSource
from nexora.configuration.entry import Entry
from nexora.configuration.key_normalizer import KeyNormalizer
from nexora.errors import ConfigurationError

logger = logging.getLogger(__name__)


class JsonFileSource(BaseSource):
    """Load a UTF-8 JSON file (a leading BOM is ignored) whose root is an object.

    Nested objects are flattened joining their names with ``:``. Arrays are stored
    under their parent key as lists, with no index. Scalars keep their JSON type.
    The content of the file is never logged nor included in errors.

    Args:
        file_name: The full name of the file.
        is_optional: Whether a missing file contributes no keys instead of failing.
        is_secret: Whether the values of the file are encrypted.
    """

    def __init__(
        self, file_name: str, is_optional: bool = False, is_secret: bool = False
    ) -> None:
        self._path = Path(file_name)
        self._is_optional = is_optional
        self._is_secret = is_secret

    @property
    @override
    def name(self) -> str:
        """Human-readable name of the source."""
        return f"JSON file {str(self._path)!r}"

    @override
    async def load(self) -> list[Entry]:
        """Read and flatten the file.

        Returns:
            The entries of the file, or none if it is optional and missing.

        Raises:
            ConfigurationError: If the file is required and missing, cannot be
                read, is not valid JSON, repeats a name within an object,
                contains NaN or Infinity, its root is not an object, or it is
                secret and holds a value that is not text.
        """
        try:
            text = await asyncio.to_thread(self._path.read_text, encoding="utf-8-sig")
        except FileNotFoundError:
            if self._is_optional:
                logger.debug("The optional %s does not exist", self.name)
                return []
            raise self._error(
                f"The configuration file {self.name} was not found"
            ) from None
        except (OSError, UnicodeDecodeError):
            raise self._error(
                f"The configuration file {self.name} cannot be read"
            ) from None
        reasons: list[str] = []

        def reject_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
            result: dict[str, object] = {}
            for name, value in pairs:
                if name in result:
                    reasons.append("repeats a name within an object")
                    raise ValueError("duplicate name")
                result[name] = value
            return result

        def reject_constant(_: str) -> object:
            reasons.append("contains NaN or Infinity")
            raise ValueError("non-finite number")

        try:
            document = json.loads(
                text, object_pairs_hook=reject_pairs, parse_constant=reject_constant
            )
        except (ValueError, RecursionError):
            reason = reasons[0] if reasons else "is not valid JSON"
            raise self._error(f"The configuration file {self.name} {reason}") from None
        if not isinstance(document, dict):
            raise self._error(
                f"The root of the configuration file {self.name} is not an object"
            )
        entries: list[Entry] = []
        self._flatten(document, "", entries)
        logger.debug("Loaded %d entries from the %s", len(entries), self.name)
        return entries

    def _error(self, message: str) -> ConfigurationError:
        logger.warning(message)
        return ConfigurationError(message)

    def _flatten(
        self, node: dict[str, object], prefix: str, entries: list[Entry]
    ) -> None:
        for name, value in node.items():
            raw_key = f"{prefix}{name}"
            if isinstance(value, dict):
                self._flatten(value, f"{raw_key}:", entries)
            else:
                key = KeyNormalizer.normalize(raw_key)
                if self._is_secret and not isinstance(value, str):
                    raise self._error(
                        f"The secret {key!r} in the {self.name} is not text"
                    )
                entries.append(Entry(key, value, self._is_secret, self.name))
