from dataclasses import dataclass, field


@dataclass(frozen=True)
class UserIdentity:
    """The user an identity token identifies.

    The name and the email are personal data and are left out of the representation.

    Args:
        subject: The identifier of the user in the identity provider.
        name: The name of the user, if the token carries it.
        email: The email of the user, if the token carries it.
    """

    subject: str
    name: str | None = field(repr=False, default=None)
    email: str | None = field(repr=False, default=None)
