import json
import logging
from pathlib import Path

import pytest

from nexora.configuration import BaseSource, JsonFileSource
from nexora.errors import ConfigurationError


def write(path: Path, content: str) -> str:
    path.write_text(content, encoding="utf-8")
    return str(path)


def test_it_honours_the_contract(tmp_path: Path) -> None:
    source = JsonFileSource(str(tmp_path / "a.json"))

    assert isinstance(source, BaseSource)
    assert str(tmp_path / "a.json") in source.name


async def test_nested_objects_are_flattened_and_types_kept(tmp_path: Path) -> None:
    document = {
        "session": {"idleTime": 30, "Enabled": True},
        "tags": ["a", "b"],
        "name": "x",
        "ratio": 1.5,
        "nothing": None,
    }
    source = JsonFileSource(write(tmp_path / "a.json", json.dumps(document)))

    entries = {e.key: e.value for e in await source.load()}

    assert entries == {
        "session:idleTime": 30,
        "session:enabled": True,
        "tags": ["a", "b"],
        "name": "x",
        "ratio": 1.5,
        "nothing": None,
    }


async def test_entries_are_not_encrypted_by_default(tmp_path: Path) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", '{"a": "1"}'))

    assert [e.is_encrypted for e in await source.load()] == [False]


async def test_a_secret_file_marks_its_entries_as_encrypted(tmp_path: Path) -> None:
    source = JsonFileSource(
        write(tmp_path / "a.json", '{"a": {"b": "x"}}'), is_secret=True
    )

    entries = await source.load()

    assert [e.is_encrypted for e in entries] == [True]
    assert entries[0].source == source.name


async def test_a_missing_optional_file_gives_no_entries(tmp_path: Path) -> None:
    assert (
        await JsonFileSource(str(tmp_path / "no.json"), is_optional=True).load() == []
    )


async def test_a_missing_required_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="was not found"):
        await JsonFileSource(str(tmp_path / "no.json")).load()


async def test_a_file_that_cannot_be_read_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="cannot be read"):
        await JsonFileSource(str(tmp_path)).load()


async def test_a_file_that_is_not_utf8_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "a.json"
    path.write_bytes(b"\xff\xfe\x00")

    with pytest.raises(ConfigurationError, match="cannot be read"):
        await JsonFileSource(str(path)).load()


async def test_invalid_json_does_not_expose_the_content(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", '{"p": recognisable-value'))

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await source.load()

    assert "not valid JSON" in str(caught.value)
    assert "recognisable-value" not in str(caught.value)
    assert "recognisable-value" not in caplog.text
    assert caught.value.__cause__ is None


async def test_a_root_that_is_not_an_object_is_an_error(tmp_path: Path) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", '["recognisable-value"]'))

    with pytest.raises(ConfigurationError, match="not an object") as caught:
        await source.load()

    assert "recognisable-value" not in str(caught.value)


async def test_a_key_that_cannot_be_normalised_is_an_error(tmp_path: Path) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", '{"___": "x"}'))

    with pytest.raises(ConfigurationError, match="no words"):
        await source.load()


async def test_loading_is_logged_without_values(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", '{"a": "recognisable-value"}'))

    with caplog.at_level(logging.DEBUG):
        await source.load()

    assert "1 entries" in caplog.text
    assert "recognisable-value" not in caplog.text


@pytest.mark.parametrize("value", ["987654", "true", "null", "[13579]"])
async def test_a_secret_file_rejects_values_that_are_not_text(
    tmp_path: Path, value: str, caplog: pytest.LogCaptureFixture
) -> None:
    source = JsonFileSource(
        write(tmp_path / "a.json", f'{{"pin": {value}}}'), is_secret=True
    )

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await source.load()

    assert "'pin'" in str(caught.value)
    assert value not in str(caught.value)
    assert value not in caplog.text


async def test_a_leading_byte_order_mark_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "a.json"
    path.write_bytes(b"\xef\xbb\xbf" + b'{"a": 1}')

    entries = await JsonFileSource(str(path)).load()

    assert [(e.key, e.value) for e in entries] == [("a", 1)]


@pytest.mark.parametrize(
    "content",
    ['{"a": "x", "a": "recognisable-value"}', '{"o": {"b": 1, "b": 2}}'],
)
async def test_duplicate_names_are_an_error(
    tmp_path: Path, content: str, caplog: pytest.LogCaptureFixture
) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", content))

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await source.load()

    assert "repeats a name" in str(caught.value)
    assert "recognisable-value" not in str(caught.value) + caplog.text


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
async def test_non_finite_numbers_are_an_error(tmp_path: Path, constant: str) -> None:
    source = JsonFileSource(write(tmp_path / "a.json", f'{{"timeout": {constant}}}'))

    with pytest.raises(ConfigurationError, match="NaN or Infinity"):
        await source.load()
