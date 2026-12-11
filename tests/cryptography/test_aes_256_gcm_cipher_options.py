import base64
import dataclasses

import pytest

from nexora.cryptography import Aes256GcmCipherOptions
from nexora.errors import ConfigurationError

VALID_KEY = base64.b64encode(bytes(range(32))).decode("ascii")


def test_valid_options_are_created() -> None:
    assert Aes256GcmCipherOptions(master_key=VALID_KEY).master_key == VALID_KEY


def test_options_cannot_be_modified() -> None:
    options = Aes256GcmCipherOptions(master_key=VALID_KEY)

    with pytest.raises(dataclasses.FrozenInstanceError):
        options.master_key = "other"  # type: ignore[misc]


def test_an_empty_key_is_rejected() -> None:
    with pytest.raises(ConfigurationError, match="not set"):
        Aes256GcmCipherOptions(master_key="")


@pytest.mark.parametrize(
    "key",
    [
        "this is not base64!",
        base64.b64encode(bytes(16)).decode("ascii"),
        base64.b64encode(bytes(33)).decode("ascii"),
    ],
)
def test_a_key_that_is_not_base64_of_32_bytes_is_rejected(key: str) -> None:
    with pytest.raises(ConfigurationError, match="invalid") as caught:
        Aes256GcmCipherOptions(master_key=key)

    assert key not in str(caught.value)


def test_the_key_is_not_in_the_representation() -> None:
    options = Aes256GcmCipherOptions(master_key=VALID_KEY)

    assert VALID_KEY not in repr(options)
    assert VALID_KEY not in str(options)
