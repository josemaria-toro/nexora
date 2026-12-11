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


@pytest.mark.parametrize("raw", ["a::b", "___", ""])
def test_a_segment_without_words_is_an_error(raw: str) -> None:
    with pytest.raises(ConfigurationError, match="no words"):
        KeyNormalizer.normalize(raw)


@pytest.mark.parametrize(
    "raw",
    ["client-secret", "client.secret", "client secret", "Über", "naïve", "a:-:b"],
)
def test_a_segment_with_an_unsupported_character_is_an_error(raw: str) -> None:
    with pytest.raises(ConfigurationError, match="only ASCII letters"):
        KeyNormalizer.normalize(raw)


def test_a_trailing_newline_is_an_unsupported_character() -> None:
    with pytest.raises(ConfigurationError, match="only ASCII letters"):
        KeyNormalizer.normalize("secret\n")


def test_normalising_is_traced_and_a_rejected_key_is_not_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError):
        KeyNormalizer.normalize("Session:bad key")

    levels = [record.levelno for record in caplog.records]
    assert levels == [logging.DEBUG, logging.WARNING]
    assert "bad key" not in caplog.text
