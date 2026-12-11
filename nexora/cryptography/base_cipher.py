from abc import ABC, abstractmethod


class BaseCipher(ABC):
    """Contract of a cipher that protects secrets.

    It has no implementation: components depend on this type and a concrete cipher
    implements it. Operations are synchronous because they are CPU work with no I/O.
    Implementations never log or include in errors the key, the secret or the
    encrypted text.
    """

    @abstractmethod
    def decrypt(self, token: str) -> str:
        """Decrypt an encrypted text.

        Args:
            token: The encrypted text produced by ``encrypt``.

        Returns:
            The original secret.

        Raises:
            CryptographyError: If the text cannot be decrypted.
        """

    @abstractmethod
    def encrypt(self, secret: str) -> str:
        """Encrypt a secret.

        Args:
            secret: The secret to protect.

        Returns:
            The encrypted text.

        Raises:
            CryptographyError: If the secret cannot be encrypted.
        """
