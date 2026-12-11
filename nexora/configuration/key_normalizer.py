import re
from typing import ClassVar

from nexora.errors import ConfigurationError


class KeyNormalizer:
    """Normalise configuration keys to ``<section>:<key>`` in camelCase.

    It is stateless: every method is static.
    """

    SEPARATOR: ClassVar[str] = ":"
    _WORD: ClassVar[re.Pattern[str]] = re.compile(
        r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+"
    )

    @staticmethod
    def normalize(key: str) -> str:
        """Normalise a key whose sections are separated by ``:``.

        Args:
            key: The raw key, for example ``Session:IDLE_TIME``.

        Returns:
            The normalised key, for example ``session:idleTime``.

        Raises:
            ConfigurationError: If a segment of the key has no letters or digits.
        """
        return KeyNormalizer.normalize_segments(key.split(KeyNormalizer.SEPARATOR))

    @staticmethod
    def normalize_segments(segments: list[str]) -> str:
        """Normalise the segments of a key and join them with ``:``.

        Args:
            segments: The raw sections and key names.

        Returns:
            The normalised key.

        Raises:
            ConfigurationError: If there are no segments or a segment has no words.
        """
        if not segments:
            raise ConfigurationError("A configuration key cannot be empty")
        return KeyNormalizer.SEPARATOR.join(
            KeyNormalizer._normalize_segment(segment) for segment in segments
        )

    @staticmethod
    def _normalize_segment(segment: str) -> str:
        words: list[str] = KeyNormalizer._WORD.findall(segment)
        if not words:
            raise ConfigurationError(
                f"Invalid configuration key segment {segment!r}: it has no words"
            )
        first, *rest = words
        return first.lower() + "".join(word.lower().capitalize() for word in rest)
