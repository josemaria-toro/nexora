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
_VERSION_1 = b"\x01"


class Aes256GcmCipher(BaseCipher):
    """Cipher that protects secrets with AES-256-GCM.

    Without a context the encrypted text is the base64 of a random 12-byte nonce
    followed by the ciphertext and its authentication tag, the same format as the
    ``SecretCipher`` of ``oauth-http-proxy``. With a context it is the base64 of a
    version byte (``0x01``), the nonce and the ciphertext with its tag, and the
    context is authenticated as associated data, so the text only decrypts with that
    same context. Both formats are decrypted; a text in the first one ignores the
    context. Encrypting the same secret twice gives different results. The key, the
    secret, the context and the encrypted text are never logged nor included in
    errors.

    Args:
        options: The options with the master key.
    """

    def __init__(self, options: Aes256GcmCipherOptions) -> None:
        self._aead = AESGCM(base64.b64decode(options.master_key))

    @override
    def decrypt(self, token: str, context: str | None = None) -> str:
        """Decrypt an encrypted text.

        Args:
            token: The encrypted text produced by ``encrypt``.
            context: The context the text was encrypted with, if any. It is
                ignored for texts in the format without a context.

        Returns:
            The original secret.

        Raises:
            CryptographyError: If the text is not base64, is too short, has been
                altered, was encrypted with another key or with another context.
        """
        logger.debug("Decrypting a secret")
        try:
            raw = base64.b64decode(token, validate=True)
            if len(raw) <= _NONCE_BYTES:
                raise ValueError
            return self._open(raw, context).decode("utf-8")
        except (binascii.Error, ValueError, InvalidTag):
            logger.warning("The secret cannot be decrypted")
            raise CryptographyError("The secret cannot be decrypted") from None

    @override
    def encrypt(self, secret: str, context: str | None = None) -> str:
        """Encrypt a secret.

        Args:
            secret: The secret to protect.
            context: Optional text the result is bound to. Without it the result
                has the format shared with ``oauth-http-proxy``.

        Returns:
            The encrypted text.

        Raises:
            CryptographyError: If the secret cannot be encrypted.
        """
        logger.debug("Encrypting a secret")
        prefix = b"" if context is None else _VERSION_1
        associated = None if context is None else context.encode("utf-8")
        try:
            nonce = os.urandom(_NONCE_BYTES)
            data = self._aead.encrypt(nonce, secret.encode("utf-8"), associated)
        except (ValueError, OverflowError):
            logger.warning("The secret cannot be encrypted")
            raise CryptographyError("The secret cannot be encrypted") from None
        return base64.b64encode(prefix + nonce + data).decode("ascii")

    def _open(self, raw: bytes, context: str | None) -> bytes:
        if raw.startswith(_VERSION_1) and len(raw) > _NONCE_BYTES + 1:
            associated = b"" if context is None else context.encode("utf-8")
            body = raw[1:]
            try:
                return self._aead.decrypt(
                    body[:_NONCE_BYTES], body[_NONCE_BYTES:], associated
                )
            except InvalidTag:
                pass
        return self._aead.decrypt(raw[:_NONCE_BYTES], raw[_NONCE_BYTES:], None)
