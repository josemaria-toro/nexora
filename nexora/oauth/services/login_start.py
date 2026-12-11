from dataclasses import dataclass, field

from nexora.oauth.models.session_model import SessionModel


@dataclass(frozen=True)
class LoginStart:
    """The result of starting a login: the pending session and its credentials.

    The state, the nonce and the code verifier are given once, to build the request
    to the identity provider; the database only keeps their hashes and the encrypted
    verifier. They are left out of the representation.

    Args:
        session: The pending session.
        state: The random state of the authorization request.
        nonce: The random nonce of the authorization request.
        code_verifier: The PKCE code verifier.
    """

    session: SessionModel
    state: str = field(repr=False)
    nonce: str = field(repr=False)
    code_verifier: str = field(repr=False)
