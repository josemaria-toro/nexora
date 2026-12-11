import pytest

from nexora.cryptography import BaseCipher


class IncompleteCipher(BaseCipher):
    """Cipher that implements only some of the operations."""

    def encrypt(self, secret: str, context: str | None = None) -> str:
        return secret


class CompleteCipher(BaseCipher):
    """Cipher that implements every operation."""

    def decrypt(self, token: str, context: str | None = None) -> str:
        return token

    def encrypt(self, secret: str, context: str | None = None) -> str:
        return secret


def test_the_contract_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        BaseCipher()  # type: ignore[abstract]


def test_a_subclass_must_implement_every_operation() -> None:
    with pytest.raises(TypeError):
        IncompleteCipher()  # type: ignore[abstract]


def test_the_contract_declares_the_two_operations() -> None:
    assert BaseCipher.__abstractmethods__ == {"decrypt", "encrypt"}


def test_a_complete_subclass_can_be_instantiated() -> None:
    assert CompleteCipher().encrypt("a") == "a"


def test_the_context_is_optional() -> None:
    cipher = CompleteCipher()

    assert cipher.decrypt("a") == cipher.decrypt("a", None) == "a"
