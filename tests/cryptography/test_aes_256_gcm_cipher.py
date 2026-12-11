import base64
import logging
import os

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from nexora.cryptography import (
    Aes256GcmCipher,
    Aes256GcmCipherOptions,
    BaseCipher,
)
from nexora.errors import BaseError, CryptographyError

KEY_BYTES = bytes(range(32))
KEY = base64.b64encode(KEY_BYTES).decode("ascii")
SECRET = "s3cr3t-Ünïcode ✓ pass word"


@pytest.fixture
def cipher() -> Aes256GcmCipher:
    return Aes256GcmCipher(Aes256GcmCipherOptions(master_key=KEY))


def test_it_honours_the_contract(cipher: Aes256GcmCipher) -> None:
    assert isinstance(cipher, BaseCipher)


@pytest.mark.parametrize("secret", [SECRET, "", "a", "x" * 10_000])
def test_a_secret_survives_a_round_trip(cipher: Aes256GcmCipher, secret: str) -> None:
    assert cipher.decrypt(cipher.encrypt(secret)) == secret


def test_the_same_secret_gives_different_results(cipher: Aes256GcmCipher) -> None:
    assert cipher.encrypt(SECRET) != cipher.encrypt(SECRET)


def test_the_encrypted_text_has_the_nonce_ciphertext_tag_format(
    cipher: Aes256GcmCipher,
) -> None:
    raw = base64.b64decode(cipher.encrypt("abc"), validate=True)

    assert len(raw) == 12 + 3 + 16


def test_text_that_is_not_base64_cannot_be_decrypted(cipher: Aes256GcmCipher) -> None:
    with pytest.raises(CryptographyError):
        cipher.decrypt("this is not base64!")


def test_truncated_text_cannot_be_decrypted(cipher: Aes256GcmCipher) -> None:
    token = base64.b64encode(os.urandom(12)).decode("ascii")

    with pytest.raises(CryptographyError):
        cipher.decrypt(token)


def test_altered_text_cannot_be_decrypted(cipher: Aes256GcmCipher) -> None:
    raw = bytearray(base64.b64decode(cipher.encrypt(SECRET)))
    raw[-1] ^= 0x01

    with pytest.raises(CryptographyError):
        cipher.decrypt(base64.b64encode(bytes(raw)).decode("ascii"))


def test_a_different_key_cannot_decrypt() -> None:
    other_key = base64.b64encode(os.urandom(32)).decode("ascii")
    other = Aes256GcmCipher(Aes256GcmCipherOptions(master_key=other_key))
    token = Aes256GcmCipher(Aes256GcmCipherOptions(master_key=KEY)).encrypt(SECRET)

    with pytest.raises(CryptographyError):
        other.decrypt(token)


def test_text_that_is_not_utf8_after_decrypting_is_a_cryptography_error(
    cipher: Aes256GcmCipher,
) -> None:
    nonce = os.urandom(12)
    token = base64.b64encode(nonce + AESGCM(KEY_BYTES).encrypt(nonce, b"\xff", None))

    with pytest.raises(CryptographyError):
        cipher.decrypt(token.decode("ascii"))


def test_it_decrypts_a_value_in_the_sibling_project_format(
    cipher: Aes256GcmCipher,
) -> None:
    nonce = bytes(range(100, 112))
    stored = base64.b64encode(
        nonce + AESGCM(KEY_BYTES).encrypt(nonce, SECRET.encode("utf-8"), None)
    ).decode("ascii")

    assert cipher.decrypt(stored) == SECRET


def test_the_values_produced_can_be_read_by_the_library_directly(
    cipher: Aes256GcmCipher,
) -> None:
    raw = base64.b64decode(cipher.encrypt(SECRET))

    plain = AESGCM(KEY_BYTES).decrypt(raw[:12], raw[12:], None)

    assert plain.decode("utf-8") == SECRET


def test_failures_do_not_expose_sensitive_data(
    cipher: Aes256GcmCipher, caplog: pytest.LogCaptureFixture
) -> None:
    token = cipher.encrypt(SECRET)
    altered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    sensitive = [KEY, SECRET, token, altered]

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(CryptographyError) as caught:
            cipher.decrypt(altered)
        cipher.decrypt(token)

    texts = [str(caught.value), repr(caught.value), caplog.text]
    for text in texts:
        for value in sensitive:
            assert value not in text
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__


def test_failures_are_logged_as_warnings_and_operations_as_debug(
    cipher: Aes256GcmCipher, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        cipher.decrypt(cipher.encrypt(SECRET))
        with pytest.raises(CryptographyError):
            cipher.decrypt("not base64!")

    levels = [record.levelno for record in caplog.records]
    assert levels == [
        logging.DEBUG,
        logging.DEBUG,
        logging.DEBUG,
        logging.WARNING,
    ]


def test_a_cryptography_error_is_a_base_error() -> None:
    assert issubclass(CryptographyError, BaseError)


class FailingAead:
    """Stand-in of the library cipher whose encryption fails."""

    def encrypt(self, nonce: bytes, data: bytes, associated_data: None) -> bytes:
        raise OverflowError(f"too long: {data!r}")


def test_a_failure_to_encrypt_is_a_cryptography_error_without_data(
    cipher: Aes256GcmCipher, caplog: pytest.LogCaptureFixture
) -> None:
    cipher._aead = FailingAead()  # type: ignore[assignment]

    with caplog.at_level(logging.DEBUG), pytest.raises(CryptographyError) as caught:
        cipher.encrypt(SECRET)

    assert caught.value.message == "The secret cannot be encrypted"
    assert SECRET not in caplog.text
    assert SECRET not in str(caught.value)
    assert caught.value.__cause__ is None
    assert caplog.records[-1].levelno == logging.WARNING


CONTEXT = "database:password"


@pytest.mark.parametrize("secret", [SECRET, "", "a", "x" * 10_000])
def test_a_secret_with_a_context_survives_a_round_trip(
    cipher: Aes256GcmCipher, secret: str
) -> None:
    assert cipher.decrypt(cipher.encrypt(secret, CONTEXT), CONTEXT) == secret


def test_the_context_format_has_a_version_nonce_ciphertext_tag_layout(
    cipher: Aes256GcmCipher,
) -> None:
    raw = base64.b64decode(cipher.encrypt("abc", "a:b"), validate=True)

    assert len(raw) == 1 + 12 + 3 + 16
    assert raw[0] == 1


def test_the_context_format_can_be_read_by_the_library_directly(
    cipher: Aes256GcmCipher,
) -> None:
    raw = base64.b64decode(cipher.encrypt(SECRET, CONTEXT))

    plain = AESGCM(KEY_BYTES).decrypt(raw[1:13], raw[13:], CONTEXT.encode("utf-8"))

    assert plain.decode("utf-8") == SECRET


def test_a_token_bound_to_a_context_cannot_be_used_with_another_one(
    cipher: Aes256GcmCipher,
) -> None:
    token = cipher.encrypt(SECRET, "a:b")

    with pytest.raises(CryptographyError):
        cipher.decrypt(token, "a:c")


def test_a_token_bound_to_a_context_cannot_be_used_without_one(
    cipher: Aes256GcmCipher,
) -> None:
    with pytest.raises(CryptographyError):
        cipher.decrypt(cipher.encrypt(SECRET, "a:b"))


def test_a_token_without_a_context_still_decrypts_whatever_the_context(
    cipher: Aes256GcmCipher,
) -> None:
    assert cipher.decrypt(cipher.encrypt(SECRET), CONTEXT) == SECRET


def test_a_sibling_format_token_decrypts_with_a_context(
    cipher: Aes256GcmCipher,
) -> None:
    nonce = bytes(range(100, 112))
    stored = base64.b64encode(
        nonce + AESGCM(KEY_BYTES).encrypt(nonce, SECRET.encode("utf-8"), None)
    ).decode("ascii")

    assert cipher.decrypt(stored, CONTEXT) == SECRET


def test_a_legacy_token_whose_nonce_starts_with_the_version_byte_decrypts(
    cipher: Aes256GcmCipher,
) -> None:
    nonce = b"\x01" + bytes(range(50, 61))
    stored = base64.b64encode(
        nonce + AESGCM(KEY_BYTES).encrypt(nonce, SECRET.encode("utf-8"), None)
    ).decode("ascii")

    assert cipher.decrypt(stored) == SECRET
    assert cipher.decrypt(stored, CONTEXT) == SECRET


def test_an_altered_token_with_a_context_cannot_be_decrypted(
    cipher: Aes256GcmCipher,
) -> None:
    raw = bytearray(base64.b64decode(cipher.encrypt(SECRET, CONTEXT)))
    raw[-1] ^= 0x01

    with pytest.raises(CryptographyError):
        cipher.decrypt(base64.b64encode(bytes(raw)).decode("ascii"), CONTEXT)


def test_a_context_failure_does_not_expose_the_context(
    cipher: Aes256GcmCipher, caplog: pytest.LogCaptureFixture
) -> None:
    token = cipher.encrypt(SECRET, CONTEXT)

    with caplog.at_level(logging.DEBUG), pytest.raises(CryptographyError) as caught:
        cipher.decrypt(token, "other:key")

    for text in (str(caught.value), caplog.text):
        assert CONTEXT not in text
        assert "other:key" not in text
    assert caught.value.__cause__ is None
