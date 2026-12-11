import base64
import logging
import os

import pytest

from nexora.configuration import (
    BaseConfigurationProvider,
    ConfigurationProvider,
    Entry,
)
from nexora.cryptography import (
    Aes256GcmCipher,
    Aes256GcmCipherOptions,
    BaseCipher,
)
from nexora.errors import ConfigurationError, NotFoundError, TypeCastError

SOURCE = "JSON file 'settings.json'"
SECRET = "recognisable-secret"
VALUE = "recognisable-value"


def make_cipher() -> BaseCipher:
    key = base64.b64encode(os.urandom(32)).decode("ascii")
    return Aes256GcmCipher(Aes256GcmCipherOptions(master_key=key))


@pytest.fixture
def cipher() -> BaseCipher:
    return make_cipher()


@pytest.fixture
def entries(cipher: BaseCipher) -> dict[str, Entry]:
    return {
        "session:idleTime": Entry("session:idleTime", "30", False, SOURCE),
        "app:tags": Entry("app:tags", "a,b,c", False, SOURCE),
        "app:name": Entry("app:name", VALUE, False, SOURCE),
        "database:password": Entry(
            "database:password", cipher.encrypt(SECRET), True, SOURCE
        ),
        "database:port": Entry("database:port", cipher.encrypt("42"), True, SOURCE),
        "database:bad": Entry("database:bad", cipher.encrypt("abc"), True, SOURCE),
        "database:other": Entry(
            "database:other", make_cipher().encrypt(SECRET), True, SOURCE
        ),
        "database:number": Entry("database:number", 7, True, SOURCE),
    }


@pytest.fixture
def provider(entries: dict[str, Entry], cipher: BaseCipher) -> ConfigurationProvider:
    return ConfigurationProvider(entries, cipher)


def test_it_honours_the_contract(provider: ConfigurationProvider) -> None:
    assert isinstance(provider, BaseConfigurationProvider)


def test_a_value_is_text_by_default_and_can_be_typed(
    provider: ConfigurationProvider,
) -> None:
    assert provider.get_value("session:idleTime") == "30"
    assert provider.get_value("session:idleTime", int) == 30


def test_a_value_can_be_a_list(provider: ConfigurationProvider) -> None:
    assert provider.get_value("app:tags", list[str]) == ["a", "b", "c"]


def test_a_missing_key_is_not_found(provider: ConfigurationProvider) -> None:
    with pytest.raises(NotFoundError, match="session:missing"):
        provider.get_value("session:missing")


def test_keys_are_matched_exactly(provider: ConfigurationProvider) -> None:
    with pytest.raises(NotFoundError):
        provider.get_value("session:idletime")


def test_an_unconvertible_value_is_a_type_cast_error_without_the_value(
    provider: ConfigurationProvider,
) -> None:
    with pytest.raises(TypeCastError) as caught:
        provider.get_value("app:name", int)

    message = str(caught.value)
    assert "app:name" in message
    assert SOURCE in message
    assert "int" in message
    assert VALUE not in message
    assert caught.value.__cause__ is None


def test_a_generic_type_is_named_in_the_error(
    provider: ConfigurationProvider,
) -> None:
    with pytest.raises(TypeCastError, match="list"):
        provider.get_value("database:number", list[list[int]])


def test_an_encrypted_value_is_not_decrypted_when_read_as_a_value(
    provider: ConfigurationProvider, entries: dict[str, Entry]
) -> None:
    assert provider.get_value("database:password") == entries["database:password"].value


def test_a_secret_is_decrypted(provider: ConfigurationProvider) -> None:
    assert provider.get_secret("database:password") == SECRET


def test_a_secret_can_be_typed(provider: ConfigurationProvider) -> None:
    assert provider.get_secret("database:port", int) == 42


def test_an_entry_that_is_not_a_secret_is_a_configuration_error(
    provider: ConfigurationProvider,
) -> None:
    with pytest.raises(ConfigurationError, match="not a secret"):
        provider.get_secret("app:name")


def test_an_encrypted_entry_that_is_not_text_is_a_configuration_error(
    provider: ConfigurationProvider,
) -> None:
    with pytest.raises(ConfigurationError, match="not a secret"):
        provider.get_secret("database:number")


def test_a_missing_secret_is_not_found(provider: ConfigurationProvider) -> None:
    with pytest.raises(NotFoundError, match="database:missing"):
        provider.get_secret("database:missing")


def test_without_a_cipher_no_secret_can_be_read(
    entries: dict[str, Entry],
) -> None:
    provider = ConfigurationProvider(entries)

    with pytest.raises(ConfigurationError, match="no cipher"):
        provider.get_secret("database:password")


def test_a_secret_of_another_key_cannot_be_decrypted(
    provider: ConfigurationProvider,
) -> None:
    with pytest.raises(ConfigurationError, match="cannot be decrypted") as caught:
        provider.get_secret("database:other")

    assert "database:other" in str(caught.value)
    assert SOURCE in str(caught.value)
    assert caught.value.__cause__ is None


def test_a_decrypted_value_that_cannot_be_converted_does_not_leak(
    provider: ConfigurationProvider,
) -> None:
    with pytest.raises(TypeCastError) as caught:
        provider.get_secret("database:bad", int)

    assert "abc" not in str(caught.value)
    assert "database:bad" in str(caught.value)


def test_the_provider_keeps_its_own_copy_of_the_entries(
    entries: dict[str, Entry], cipher: BaseCipher
) -> None:
    provider = ConfigurationProvider(entries, cipher)

    entries["late:key"] = Entry("late:key", "x", False, SOURCE)

    with pytest.raises(NotFoundError):
        provider.get_value("late:key")


def test_no_log_record_error_or_representation_contains_data(
    provider: ConfigurationProvider,
    entries: dict[str, Entry],
    caplog: pytest.LogCaptureFixture,
) -> None:
    encrypted = str(entries["database:password"].value)
    sensitive = [SECRET, VALUE, encrypted, "abc"]
    messages: list[str] = []

    with caplog.at_level(logging.DEBUG):
        provider.get_value("app:name")
        provider.get_secret("database:password")
        for read in (
            lambda: provider.get_value("app:name", int),
            lambda: provider.get_secret("database:bad", int),
            lambda: provider.get_secret("app:name"),
            lambda: provider.get_secret("database:other"),
            lambda: provider.get_value("missing"),
        ):
            with pytest.raises(
                (NotFoundError, ConfigurationError, TypeCastError)
            ) as caught:
                read()
            messages.append(str(caught.value))

    texts = [caplog.text, repr(provider), *messages]
    for text in texts:
        for value in sensitive:
            assert value not in text


def test_reads_are_logged_at_debug_and_failures_at_warning(
    provider: ConfigurationProvider, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        provider.get_value("app:name")
        with pytest.raises(NotFoundError):
            provider.get_value("missing")

    records = [
        record
        for record in caplog.records
        if record.name == "nexora.configuration.configuration_provider"
    ]
    assert [record.levelno for record in records] == [
        logging.DEBUG,
        logging.DEBUG,
        logging.WARNING,
    ]


def test_a_secret_bound_to_its_key_is_decrypted(cipher: BaseCipher) -> None:
    entry = Entry(
        "database:password", cipher.encrypt(SECRET, "database:password"), True, SOURCE
    )
    provider = ConfigurationProvider({entry.key: entry}, cipher)

    assert provider.get_secret("database:password") == SECRET


def test_a_secret_bound_to_another_key_cannot_be_read(
    cipher: BaseCipher, caplog: pytest.LogCaptureFixture
) -> None:
    moved = Entry(
        "oauth:clientSecret", cipher.encrypt(SECRET, "database:password"), True, SOURCE
    )
    provider = ConfigurationProvider({moved.key: moved}, cipher)

    with caplog.at_level(logging.DEBUG), pytest.raises(ConfigurationError) as caught:
        provider.get_secret("oauth:clientSecret")

    assert "cannot be decrypted" in str(caught.value)
    assert SECRET not in str(caught.value) + caplog.text
