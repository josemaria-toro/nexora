from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    """A configuration value loaded from a source.

    The value is excluded from the textual representation, because it can be a
    secret or an encrypted text.

    Attributes:
        key: The normalised key (``<section>:<key>``).
        value: The stored value; encrypted text when ``is_encrypted`` is true.
        is_encrypted: Whether the value is encrypted and must be read as a secret.
        source: Human-readable name of the source, used in error messages.
    """

    key: str
    value: object = field(repr=False)
    is_encrypted: bool
    source: str
