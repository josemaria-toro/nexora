import base64
import logging
import os
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from nexora.configuration import (
    BaseConfigurationProvider,
    ConfigurationBuilder,
    ConfigurationProvider,
    SettingModel,
    SettingsRepository,
)
from nexora.cryptography import (
    Aes256GcmCipher,
    Aes256GcmCipherOptions,
    BaseCipher,
)
from nexora.errors import ConfigurationError, NotFoundError
from tests.fakes.failing_source import FailingSource

SECRET = "recognisable-secret"
KEY = base64.b64encode(os.urandom(32)).decode("ascii")


def cipher_for(key: str) -> BaseCipher:
    return Aes256GcmCipher(Aes256GcmCipherOptions(master_key=key))


def write(path: Path, content: str) -> str:
    path.write_text(content, encoding="utf-8")
    return str(path)


async def test_it_returns_a_provider_that_combines_the_sources(tmp_path: Path) -> None:
    builder = (
        ConfigurationBuilder({"APP__A": "1"})
        .add_environment_variables("APP__")
        .add_json_file(write(tmp_path / "a.json", '{"b": {"c": 2}}'))
    )

    provider = await builder.build()

    assert isinstance(provider, BaseConfigurationProvider)
    assert isinstance(provider, ConfigurationProvider)
    assert provider.get_value("a", int) == 1
    assert provider.get_value("b:c", int) == 2


async def test_json_overrides_the_environment_whatever_the_call_order(
    tmp_path: Path,
) -> None:
    path = write(tmp_path / "a.json", '{"idleTime": "json"}')
    builder = (
        ConfigurationBuilder({"APP__IDLE_TIME": "env"})
        .add_json_file(path)
        .add_environment_variables("APP__")
    )

    assert (await builder.build()).get_value("idleTime") == "json"


async def test_the_last_source_of_a_kind_prevails(tmp_path: Path) -> None:
    first = write(tmp_path / "1.json", '{"a": "first", "only1": "x"}')
    second = write(tmp_path / "2.json", '{"a": "second"}')
    builder = ConfigurationBuilder({}).add_json_file(first).add_json_file(second)

    provider = await builder.build()

    assert provider.get_value("a") == "second"
    assert provider.get_value("only1") == "x"


async def test_the_last_environment_source_prevails() -> None:
    environ = {"ONE__A": "one", "TWO__A": "two"}
    builder = (
        ConfigurationBuilder(environ)
        .add_environment_variables("ONE__")
        .add_environment_variables("TWO__")
    )

    assert (await builder.build()).get_value("a") == "two"


async def test_the_methods_are_chainable() -> None:
    builder = ConfigurationBuilder({})

    assert builder.add_environment_variables("X") is builder
    assert builder.add_json_file("a.json", is_optional=True) is builder


def test_an_empty_prefix_is_an_error() -> None:
    with pytest.raises(ConfigurationError):
        ConfigurationBuilder({}).add_environment_variables("")


async def test_a_duplicated_key_in_a_source_is_an_error(tmp_path: Path) -> None:
    path = write(tmp_path / "a.json", '{"a_b": "1", "aB": "2"}')

    with pytest.raises(ConfigurationError, match="more than once") as caught:
        await ConfigurationBuilder({}).add_json_file(path).build()

    assert "aB" in str(caught.value)
    assert path in str(caught.value)


async def test_an_error_of_a_source_is_kept() -> None:
    with pytest.raises(ConfigurationError, match="was not found"):
        await ConfigurationBuilder({}).add_json_file("missing.json").build()


async def test_an_unexpected_failure_names_the_source_not_the_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    builder = ConfigurationBuilder({})
    builder._json_sources.append(FailingSource(RuntimeError("recognisable-value")))

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await builder.build()

    assert "failing source" in str(caught.value)
    assert "recognisable-value" not in str(caught.value)
    assert "recognisable-value" not in caplog.text
    assert caught.value.__cause__ is None


async def test_a_given_cipher_decrypts_the_secrets(tmp_path: Path) -> None:
    cipher = cipher_for(KEY)
    path = write(tmp_path / "s.json", f'{{"password": "{cipher.encrypt(SECRET)}"}}')

    provider = await (
        ConfigurationBuilder({}, cipher).add_json_file(path, is_secret=True).build()
    )

    assert provider.get_secret("password") == SECRET


async def test_the_cipher_is_created_from_the_environment(tmp_path: Path) -> None:
    token = cipher_for(KEY).encrypt(SECRET)
    path = write(tmp_path / "s.json", f'{{"password": "{token}"}}')

    provider = await (
        ConfigurationBuilder({"CONFIG_SECRET_KEY": KEY})
        .add_json_file(path, is_secret=True)
        .build()
    )

    assert provider.get_secret("password") == SECRET


async def test_a_given_cipher_wins_over_the_environment(tmp_path: Path) -> None:
    other = base64.b64encode(os.urandom(32)).decode("ascii")
    token = cipher_for(KEY).encrypt(SECRET)
    path = write(tmp_path / "s.json", f'{{"password": "{token}"}}')

    provider = await (
        ConfigurationBuilder({"CONFIG_SECRET_KEY": other}, cipher_for(KEY))
        .add_json_file(path, is_secret=True)
        .build()
    )

    assert provider.get_secret("password") == SECRET


async def test_an_invalid_master_key_fails_when_building(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await ConfigurationBuilder({"CONFIG_SECRET_KEY": "not-a-valid-key"}).build()

    assert "not-a-valid-key" not in str(caught.value)
    assert "not-a-valid-key" not in caplog.text


@pytest.mark.parametrize("environ", [{}, {"CONFIG_SECRET_KEY": ""}])
async def test_encrypted_entries_without_a_cipher_fail_the_build(
    environ: dict[str, str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = write(tmp_path / "s.json", '{"password": "x-token"}')

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        await ConfigurationBuilder(environ).add_json_file(path, is_secret=True).build()

    assert "password" in str(caught.value)
    assert "x-token" not in str(caught.value)
    assert "x-token" not in caplog.text


async def test_without_a_cipher_a_build_without_secrets_succeeds(
    tmp_path: Path,
) -> None:
    path = write(tmp_path / "p.json", '{"name": "app"}')

    provider = await ConfigurationBuilder({}).add_json_file(path).build()

    assert provider.get_value("name") == "app"
    with pytest.raises(NotFoundError):
        provider.get_secret("missing")


async def test_the_process_environment_is_used_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ZTEST__GREETING", "hello")

    provider = await ConfigurationBuilder().add_environment_variables("ZTEST__").build()

    assert provider.get_value("greeting") == "hello"


async def test_no_log_record_or_error_contains_data(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = write(tmp_path / "a.json", '{"password": "recognisable-value"}')
    builder = (
        ConfigurationBuilder(
            {"APP__TOKEN": "recognisable-env", "CONFIG_SECRET_KEY": KEY}
        )
        .add_environment_variables("APP__")
        .add_json_file(path)
    )

    with caplog.at_level(logging.DEBUG):
        await builder.build()
        with pytest.raises(ConfigurationError) as caught:
            await ConfigurationBuilder({}).add_json_file(
                write(tmp_path / "b.json", '{"x": recognisable-value')
            ).build()

    for text in (caplog.text, str(caught.value)):
        for value in ("recognisable-value", "recognisable-env", KEY):
            assert value not in text


# --- database -----------------------------------------------------------------


async def test_a_setting_is_read_from_the_database(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    await settings.insert(SettingModel(key="session:idleTime", value="30"))

    provider = await ConfigurationBuilder({}).add_database(session).build()

    assert provider.get_value("session:idleTime", int) == 30


async def test_the_database_overrides_the_files_and_the_environment_in_any_order(
    tmp_path: Path, session: AsyncSession, settings: SettingsRepository
) -> None:
    await settings.insert(SettingModel(key="a", value="database"))
    await settings.insert(SettingModel(key="only:db", value="1"))
    path = write(tmp_path / "a.json", '{"a": "json", "b": "json"}')

    provider = await (
        ConfigurationBuilder({"APP__A": "env", "APP__B": "env", "APP__C": "env"})
        .add_database(session)
        .add_json_file(path)
        .add_environment_variables("APP__")
        .build()
    )

    assert provider.get_value("a", str) == "database"
    assert provider.get_value("b", str) == "json"
    assert provider.get_value("c", str) == "env"
    assert provider.get_value("only:db", int) == 1


async def test_add_database_is_chainable(session: AsyncSession) -> None:
    builder = ConfigurationBuilder({})

    assert builder.add_database(session) is builder


async def test_a_secret_of_the_database_is_decrypted(
    session: AsyncSession, settings: SettingsRepository
) -> None:
    token = cipher_for(KEY).encrypt(SECRET)
    await settings.insert(SettingModel(key="password", value=token, is_secret=True))

    provider = await (
        ConfigurationBuilder({"CONFIG_SECRET_KEY": KEY}).add_database(session).build()
    )

    assert provider.get_secret("password") == SECRET
