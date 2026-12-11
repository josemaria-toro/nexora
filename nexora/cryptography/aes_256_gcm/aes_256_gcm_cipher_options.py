import base64
import binascii
from dataclasses import dataclass, field

from nexora.errors import ConfigurationError

KEY_BYTES = 32


@dataclass(frozen=True)
class Aes256GcmCipherOptions:
    """Options of the AES-256-GCM cipher.

    The options are validated when they are created, so an invalid set of options
    cannot exist. The master key is excluded from the textual representation.

    Attributes:
        master_key: The master key, the base64 text of exactly 32 bytes.

    Raises:
        ConfigurationError: If the master key is empty, is not base64 or does not
            decode to 32 bytes. The message never contains the key.
    """

    master_key: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.master_key:
            raise ConfigurationError("The master key is not set")
        try:
            raw = base64.b64decode(self.master_key, validate=True)
        except (binascii.Error, ValueError):
            raise ConfigurationError("The master key is invalid") from None
        if len(raw) != KEY_BYTES:
            raise ConfigurationError("The master key is invalid")
