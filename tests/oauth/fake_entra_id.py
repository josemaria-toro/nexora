import itertools
import json
import time
from typing import Any
from urllib.parse import parse_qs

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

TENANT = "11111111-2222-3333-4444-555555555555"
CLIENT_ID = "client-1"
AUTHORITY = "https://login.example.test"


_KEYS = [
    rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(3)
]
_OTHERS = itertools.cycle(_KEYS[1:])


def new_key() -> rsa.RSAPrivateKey:
    """Give a key that is not the one of the provider (they are generated once)."""
    return next(_OTHERS)


class FakeEntraId:
    """EntraID of the tests: an ``httpx`` transport that records the requests."""

    def __init__(self) -> None:
        self.keys: dict[str, rsa.RSAPrivateKey] = {"key-1": _KEYS[0]}
        self.requests: list[httpx.Request] = []
        self.token_status = 200
        self.token_body: dict[str, Any] | str | None = None
        self.keys_status = 200
        self.keys_body: Any = None
        self.error: Exception | None = None
        self.refresh_token = "refresh-token-value"

    def claims(self, **overrides: object) -> dict[str, object]:
        now = int(time.time())
        claims: dict[str, object] = {
            "iss": f"{AUTHORITY}/{TENANT}/v2.0",
            "aud": CLIENT_ID,
            "tid": TENANT,
            "oid": "user-oid",
            "sub": "user-sub",
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "nonce": "the-nonce",
            "iat": now,
            "exp": now + 3600,
        }
        claims.update(overrides)
        return {key: value for key, value in claims.items() if value is not None}

    def sign(
        self,
        claims: dict[str, Any] | None = None,
        kid: str | None = "key-1",
        key: rsa.RSAPrivateKey | None = None,
        algorithm: str = "RS256",
    ) -> str:
        headers = {} if kid is None else {"kid": kid}
        signing_key: Any = (
            key or self.keys.get(kid or "key-1") or next(iter(self.keys.values()))
        )
        return jwt.encode(
            claims or self.claims(), signing_key, algorithm=algorithm, headers=headers
        )

    def jwks(self) -> dict[str, Any]:
        keys = []
        for kid, private in self.keys.items():
            jwk = json.loads(RSAAlgorithm.to_jwk(private.public_key()))
            keys.append({**jwk, "kid": kid, "use": "sig", "alg": "RS256"})
        return {"keys": keys}

    def forms(self) -> list[dict[str, str]]:
        return [
            {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
            for r in self.requests
            if r.method == "POST"
        ]

    def key_requests(self) -> int:
        return sum(1 for r in self.requests if r.method == "GET")

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        if request.method == "GET":
            body = self.jwks() if self.keys_body is None else self.keys_body
            return httpx.Response(self.keys_status, json=body)
        if isinstance(self.token_body, str):
            return httpx.Response(self.token_status, content=self.token_body)
        body = self.token_body
        if body is None:
            body = {
                "access_token": "access-token-value",
                "refresh_token": self.refresh_token,
                "expires_in": 3599,
                "id_token": self.sign(),
            }
        return httpx.Response(self.token_status, json=body)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handle))
