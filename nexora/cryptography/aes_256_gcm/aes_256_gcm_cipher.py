import base64
import binascii
import logging
import os
from typing import override

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from nexora.cryptography.aes_256_gcm.aes_256_gcm_cipher_options import (
    Aes256GcmCipherOptions,
)
from nexora.cryptography.base_cipher import BaseCipher
from nexora.errors import CryptographyError

logger = logging.getLogger(__name__)

_NONCE_BYTES = 12


class Aes256GcmCipher(BaseCipher):
    """Cipher that protects secrets with AES-256-GCM.

    The encrypted text is the base64 of a random 12-byte nonce followed by the
    ciphertext and its authentication tag, the same format as the ``SecretCipher``
    of ``oauth-http-proxy``. Encrypting the same secret twice gives different
    results. The key, the secret and the encrypted text are never logged nor
    included in errors.

    Args:
        options: The options with the master key.
    """

    def __init__(self, options: Aes256GcmCipherOptions) -> None:
        self._aead = AESGCM(base64.b64decode(options.master_key))

    @override
    def decrypt(self, token: str) -> str:
        """Decrypt an encrypted text.

        Args:
            token: The encrypted text produced by ``encrypt``.

        Returns:
            The original secret.

        Raises:
            CryptographyError: If the text is not base64, is too short, has been altered
                or was encrypted with another key.
        """
        logger.debug("Decrypting a secret")
        try:
            raw = base64.b64decode(token, validate=True)
            if len(raw) <= _NONCE_BYTES:
                raise ValueError
            nonce, data = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
            return self._aead.decrypt(nonce, data, None).decode("utf-8")
        except (binascii.Error, ValueError, InvalidTag):
            logger.warning("The secret cannot be decrypted")
            raise CryptographyError("The secret cannot be decrypted") from None

    @override
    def encrypt(self, secret: str) -> str:
        """Encrypt a secret.

        Args:
            secret: The secret to protect.

        Returns:
            The encrypted text.

        Raises:
            CryptographyError: If the secret cannot be encrypted.
        """
        logger.debug("Encrypting a secret")
        try:
            nonce = os.urandom(_NONCE_BYTES)
            data = self._aead.encrypt(nonce, secret.encode("utf-8"), None)
        except (ValueError, OverflowError):
            logger.warning("The secret cannot be encrypted")
            raise CryptographyError("The secret cannot be encrypted") from None
        return base64.b64encode(nonce + data).decode("ascii")
