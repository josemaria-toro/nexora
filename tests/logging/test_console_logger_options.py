import dataclasses
import io
import logging

import pytest

from nexora.errors import ConfigurationError
from nexora.logging import ConsoleLoggerOptions


def test_the_defaults() -> None:
    options = ConsoleLoggerOptions()

    assert options.enabled is True
    assert options.min_severity == logging.INFO
    assert options.severity_level == logging.INFO
    assert options.format == ConsoleLoggerOptions.DEFAULT_FORMAT
    assert options.stdout is None
    assert options.stderr is None


def test_the_default_format_is_the_one_of_the_team() -> None:
    assert ConsoleLoggerOptions.DEFAULT_FORMAT == (
        "{timestamp} | {severity} | {logger} | {trace_id} | {parent_span_id} | "
        "{span_id} | {message}"
    )


def test_the_options_cannot_be_modified() -> None:
    options = ConsoleLoggerOptions()

    with pytest.raises(dataclasses.FrozenInstanceError):
        options.enabled = False  # type: ignore[misc]


@pytest.mark.parametrize(
    ("severity", "level"),
    [
        (logging.DEBUG, 10),
        (logging.CRITICAL, 50),
        (0, 0),
        (35, 35),
        ("warning", logging.WARNING),
        ("WARNING", logging.WARNING),
        (" Error ", logging.ERROR),
        ("critical", logging.CRITICAL),
        ("notset", 0),
    ],
)
def test_the_severity_is_a_level_or_a_name(severity: int | str, level: int) -> None:
    assert ConsoleLoggerOptions(min_severity=severity).severity_level == level


@pytest.mark.parametrize("severity", ["loud", "", "12", -1, True, False])
def test_an_invalid_severity_is_rejected(severity: int | str) -> None:
    with pytest.raises(ConfigurationError):
        ConsoleLoggerOptions(min_severity=severity)


@pytest.mark.parametrize(
    "template",
    [
        "{severity}: {message}",
        "{severity:<8} {message}",
        "{message}",
        "plain text {{literal}} {logger}",
        "no placeholders at all",
    ],
)
def test_valid_formats_are_accepted(template: str) -> None:
    assert ConsoleLoggerOptions(format=template).format == template


@pytest.mark.parametrize(
    "template",
    [
        "",
        "{unknown}",
        "{}",
        "{0}",
        "{message.__class__}",
        "{message[0]}",
        "{severity:d}",
        "{message",
        "message}",
        "{severity:{nope}}",
    ],
)
def test_invalid_formats_are_rejected(template: str) -> None:
    with pytest.raises(ConfigurationError):
        ConsoleLoggerOptions(format=template)


def test_the_streams_are_kept() -> None:
    out, err = io.StringIO(), io.StringIO()

    options = ConsoleLoggerOptions(stdout=out, stderr=err)

    assert options.stdout is out
    assert options.stderr is err
