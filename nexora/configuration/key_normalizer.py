import logging
import re
from typing import ClassVar

from nexora.errors import ConfigurationError

logger = logging.getLogger(__name__)


class KeyNormalizer:
    """Normalise configuration keys to ``<section>:<key>`` in camelCase.

    It is stateless: every method is static.
    """

    SEPARATOR: ClassVar[str] = ":"
    _ALLOWED: ClassVar[re.Pattern[str]] = re.compile(r"[A-Za-z0-9_]+")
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
            ConfigurationError: If a segment of the key has no letters or digits or
                has a character other than ASCII letters, digits and ``_``.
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
            ConfigurationError: If there are no segments, a segment has no words or
                a segment has a character other than ASCII letters, digits
                and ``_``.
        """
        logger.debug("Normalising a configuration key: segments=%d", len(segments))
        if not segments:
            logger.warning("A configuration key cannot be empty")
            raise ConfigurationError("A configuration key cannot be empty")
        return KeyNormalizer.SEPARATOR.join(
            KeyNormalizer._normalize_segment(segment) for segment in segments
        )

    @staticmethod
    def _normalize_segment(segment: str) -> str:
        if not KeyNormalizer._ALLOWED.fullmatch(segment) and segment:
            logger.warning("A configuration key segment has invalid characters")
            raise ConfigurationError(
                f"Invalid configuration key segment {segment!r}: only ASCII letters, "
                "digits and '_' are allowed"
            )
        words: list[str] = KeyNormalizer._WORD.findall(segment)
        if not words:
            logger.warning("A configuration key segment has no words")
            raise ConfigurationError(
                f"Invalid configuration key segment {segment!r}: it has no words"
            )
        first, *rest = words
        return first.lower() + "".join(word.lower().capitalize() for word in rest)
