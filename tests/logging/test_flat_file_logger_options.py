import dataclasses
import logging
from pathlib import Path

import pytest

from nexora.errors import ConfigurationError
from nexora.logging import BaseLoggerOptions, FlatFileLoggerOptions


def test_the_defaults() -> None:
    options = FlatFileLoggerOptions()

    assert options.directory == "logs"
    assert options.file_name == "app.log"
    assert options.max_bytes == 10 * 1024 * 1024
    assert options.enabled is True
    assert options.min_severity == logging.INFO
    assert options.path == Path("logs") / "app.log"
    assert isinstance(options, BaseLoggerOptions)


def test_the_path_joins_the_directory_and_the_name(tmp_path: Path) -> None:
    options = FlatFileLoggerOptions(directory=tmp_path, file_name="x.txt")

    assert options.path == tmp_path / "x.txt"


def test_the_options_cannot_be_modified() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        FlatFileLoggerOptions().max_bytes = 1  # type: ignore[misc]


def test_an_empty_directory_is_rejected() -> None:
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(directory="")


@pytest.mark.parametrize("name", ["", ".", "..", "a/b.log", "a\\b.log", "a\0b.log"])
def test_an_invalid_file_name_is_rejected(name: str) -> None:
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(file_name=name)


@pytest.mark.parametrize("size", [0, -1, True, False])
def test_an_invalid_maximum_size_is_rejected(size: int) -> None:
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(max_bytes=size)


def test_the_common_validations_are_inherited() -> None:
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(min_severity="loud")
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(format="{unknown}")


def test_the_files_are_not_limited_by_default() -> None:
    assert FlatFileLoggerOptions().max_files is None


@pytest.mark.parametrize("count", [0, -1, True, False])
def test_an_invalid_maximum_number_of_files_is_rejected(count: int) -> None:
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(max_files=count)


def test_a_valid_maximum_number_of_files_is_kept() -> None:
    assert FlatFileLoggerOptions(max_files=3).max_files == 3


def test_the_writing_is_blocking_by_default() -> None:
    assert FlatFileLoggerOptions().non_blocking is False


@pytest.mark.parametrize("value", [1, "yes", None])
def test_a_non_boolean_non_blocking_option_is_rejected(value: object) -> None:
    with pytest.raises(ConfigurationError):
        FlatFileLoggerOptions(non_blocking=value)  # type: ignore[arg-type]
