import pytest

from nexora.configuration import KeyNormalizer
from nexora.errors import ConfigurationError


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Session:IDLE_TIME", "session:idleTime"),
        ("maxRetries", "maxRetries"),
        ("MaxRetries", "maxRetries"),
        ("HTTPServer", "httpServer"),
        ("retry2Count", "retry2Count"),
        ("a_b_c", "aBC"),
        ("Database:Pool:MAX_SIZE", "database:pool:maxSize"),
        ("PORT", "port"),
    ],
)
def test_keys_are_normalised_to_camel_case_sections(raw: str, expected: str) -> None:
    assert KeyNormalizer.normalize(raw) == expected


def test_segments_are_joined_with_the_separator() -> None:
    assert KeyNormalizer.normalize_segments(["APP", "IDLE_TIME"]) == "app:idleTime"
    assert KeyNormalizer.SEPARATOR == ":"


def test_no_segments_is_an_error() -> None:
    with pytest.raises(ConfigurationError, match="cannot be empty"):
        KeyNormalizer.normalize_segments([])


@pytest.mark.parametrize("raw", ["a::b", "___", "", "a:-:b"])
def test_a_segment_without_words_is_an_error(raw: str) -> None:
    with pytest.raises(ConfigurationError, match="no words"):
        KeyNormalizer.normalize(raw)
