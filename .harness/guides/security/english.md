# Security guide

This guide defines the security requirements for applications: identity and authorization (RBAC), secrets management, API and frontend hardening, data protection, supply chain, operations and incident response, and the automated checks applied before a change is merged.

> [Spanish version](spanish.md)

## 1. Summary

Security is designed in from the start and verified continuously. This guide builds on the **OWASP** frameworks and turns them into concrete, verifiable rules.

Context: a Python backend with **hexagonal architecture** (`domain`, `application` and `infrastructure` layers) and a REST API with FastAPI is assumed, along with a **React** frontend as a single-page application (SPA) with no server of its own. The controls apply equally to other technologies.

### Reference frameworks

| Framework | Edition | Use in this guide |
|---|---|---|
| **OWASP Top 10** (web applications) | 2025 | Risks that are prevented; mapping in the appendix |
| **OWASP API Security Top 10** | 2023 | Risks specific to APIs; mapping in the appendix |
| **OWASP ASVS** (*Application Security Verification Standard*) | 5.0 | Verification standard: the target is **level 2**; its chapters are used as a review reference |
| **OWASP Proactive Controls** | 2024 | Preventive controls that guide the rules for each topic |

The mappings to the categories of each framework are collected in the appendix (section 14). If OWASP publishes a new edition, the references are updated and the affected rules are reviewed.

Golden rules:

1. **Deny by default**: every endpoint requires authentication and authorization unless it is explicitly declared public.
2. **Authentication** is delegated to an external identity provider (IdP) (OIDC); the application does not store passwords.
3. **Authorization** is checked in the backend, in the application layer, with RBAC and **object ownership checks**; the frontend is never a security barrier.
4. **Secrets** are never in the code, the repository, the logs or the frontend; they are stored **encrypted** in JSON files or in the `settings` table, read with the configuration provider (`get_secret`), and only the bootstrap secrets are injected by a secrets manager.
5. **All input is validated** at the edge and all output is encoded; the client is not trusted.
6. Data is protected **in transit (TLS)** and **at rest**; the minimum personal data necessary is collected and it is not written to logs.
7. **Dependencies** are locked, audited and kept up to date.
8. Security events are **audited**; vulnerabilities are fixed within the deadline.
9. Before any change is merged, the **security checks** must pass (section 11).

## 2. Security principles

| Principle | How it is applied |
|---|---|
| **Least privilege** | Users, services, database roles and credentials have only the permissions they need. |
| **Deny by default** | What is not expressly allowed is forbidden (endpoints, permissions, CORS origins, network destinations). |
| **Defence in depth** | No control stands alone: validation, authorization, encryption, limits and auditing are combined. |
| **Secure by default** | The default configuration is the secure one; relaxing it is an explicit, documented decision. |
| **Validate at the edge** | External data is validated on entry (schemas, limits); the domain receives data that is already valid. |
| **Do not trust the client** | Everything that comes from the browser, from another application or from a message is considered untrusted. |
| **Fail securely** | On an error, access is denied and no internal details are revealed. |
| **Security by design** | Changes that affect identity, data or network exposure are analysed before being implemented (section 10). |

## 3. Identity and authentication

Authentication is delegated to an **external identity provider** (IdP) that implements **OpenID Connect / OAuth 2.1**. The guide does not mandate a specific provider.

- Users authenticate with the IdP; the application **neither stores nor processes passwords**. Multi-factor authentication (MFA) and password policies are configured in the IdP.
- The frontend uses the **Authorization Code with PKCE** flow; the backend receives the **access token** (JWT) in the `Authorization: Bearer` header.
- Access tokens are **short-lived** (minutes). Renewal is done with the IdP flow (silent renewal or *refresh token* with rotation).
- Each application is registered as its **own client** in the IdP, with exact redirect URIs (no wildcards) and only the necessary *scopes*.

```mermaid
sequenceDiagram
    participant U as User
    participant S as SPA (React)
    participant I as Identity provider
    participant A as API (FastAPI)
    U->>S: Open the application
    S->>I: Authorization request (code + PKCE challenge)
    I->>U: Login (and MFA)
    I->>S: Authorization code
    S->>I: Code + PKCE verifier
    I->>S: Access token
    S->>A: Request with Bearer token
    A->>A: Validate token and check permissions
    A->>S: Response
```

### 3.1 Backend: token validation

The backend **always validates** the token on every request; decoding it is not enough.

- **Signature** verified with the IdP public keys (JWKS), cached and refreshed when an unknown `kid` appears.
- Permitted **algorithms** are fixed in the configuration (for example, `RS256`); never `none` and never the algorithm declared by the token itself.
- The following are checked: `iss` (expected issuer), `aud` (this API), `exp` (not expired) and the presence of `sub` and `iat`.
- Validation errors return `401` with no details; the causes are written to the log as `WARNING`, without the token.
- The IdP URL, the issuer and the audience come from the configuration (configuration provider; the client secret, if any, is read with `get_secret`).
- Downloading the keys (JWKS) is asynchronous (`httpx.AsyncClient`); the event loop is not blocked.

```python
# infrastructure/outbound/security/jwt_token_verifier.py
import logging
from typing import Any

import jwt

from application.exceptions import AuthenticationError
from infrastructure.config import SecuritySettings
from infrastructure.outbound.security.jwks_provider import JwksProvider

logger = logging.getLogger(__name__)


class JwtTokenVerifier:
    """Validate access tokens issued by the identity provider.

    Args:
        settings: The security settings (issuer, audience and algorithms).
        jwks: The provider of the identity provider public keys.
    """

    def __init__(self, settings: SecuritySettings, jwks: JwksProvider) -> None:
        self._jwks = jwks
        self._settings = settings

    async def verify(self, token: str) -> dict[str, Any]:
        """Validate a token and return its claims.

        Args:
            token: The encoded JWT.

        Returns:
            The validated claims.

        Raises:
            AuthenticationError: If the token is not valid.
        """
        try:
            header = jwt.get_unverified_header(token)
            key = await self._jwks.get_key(header["kid"])
            claims: dict[str, Any] = jwt.decode(
                token,
                key,
                algorithms=self._settings.oidc_algorithms,
                audience=self._settings.oidc_audience,
                issuer=self._settings.oidc_issuer,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except (jwt.InvalidTokenError, KeyError) as error:
            logger.warning("Token rejected: reason=%s", type(error).__name__)
            raise AuthenticationError("Invalid token") from error
        logger.debug("Token validated: sub=%s", claims["sub"])
        return claims
```

### 3.2 Frontend: Authorization Code with PKCE

- The **Authorization Code with PKCE** flow is used through a maintained OIDC library (for example, `oidc-client-ts`); the protocol is not implemented by hand.
- **Tokens are kept in memory only**. They are **never** stored in `localStorage`, `sessionStorage` or in cookies accessible from JavaScript. When the page is reloaded, the session is recovered with the IdP (silent renewal).
- The access token is added to requests in a single place (the HTTP client) and is not written to logs or to the URL.
- Logging out revokes the session in the IdP (*end session*) and clears the in-memory state.
- The IdP URL and the client identifier are **public configuration** (`VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID`); they are not secrets.

```ts
// src/lib/auth/userManager.ts
import { InMemoryWebStorage, UserManager, WebStorageStateStore } from 'oidc-client-ts';

import { env } from '@/config/env';

/** OIDC client: Authorization Code with PKCE and tokens kept only in memory. */
export const userManager = new UserManager({
  authority: env.oidcAuthority,
  client_id: env.oidcClientId,
  redirect_uri: `${window.location.origin}/auth/callback`,
  response_type: 'code',
  scope: 'openid profile',
  userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
});
```

```ts
// src/lib/api/client.ts (fragment): the token is added in a single place
hooks: {
  beforeRequest: [
    async (request) => {
      const user = await userManager.getUser();
      if (user && !user.expired) {
        request.headers.set('Authorization', `Bearer ${user.access_token}`);
      }
    },
  ],
},
```

### 3.3 Service-to-service communication

- A service that calls another authenticates with its **own identity** (the IdP *client credentials* flow), with minimal permissions; it does not reuse the user's token unless the user's identity needs to be propagated.
- Internal endpoints require authentication just like public ones; **being on the internal network is not a credential**.

### 3.4 Exception: server-side session with an opaque cookie

When a backend authenticates against the IdP on behalf of a frontend (the framework `oauth` component), the tokens stay on the server and the browser only holds an **opaque session cookie**. It is accepted as an exception to the bearer-token rule of this section, with these controls:

- The flow is Authorization Code with PKCE (`S256`), `state` and `nonce`, with a **confidential client**: its secret is read from the configuration and never stored in the database.
- The cookie is a random value of at least 256 bits (`secrets`), `HttpOnly`, `Secure`, `SameSite` (`Lax` or `Strict`) and, when possible, with the `__Host-` prefix. The database stores **only its hash**; the tokens and the code verifier are encrypted at rest.
- The session has an **idle** and an **absolute** expiration, and expired or invalidated sessions are deleted periodically.
- CSRF (section 6.5): the exception assumes that **backend and frontend share the main domain**, so `SameSite` is the control; endpoints that change state are never `GET`. If they stop sharing the domain, the anti-CSRF token and the origin check become mandatory again.
- Tokens, cookie values, `state`, `nonce` and verifiers are never written to logs or errors.

## 4. Authorization (RBAC)

### 4.1 Model

- **RBAC** (*role-based access control*) is used: **roles** group **permissions**, and users are assigned roles in the IdP.
- **Permissions** are what the code checks; roles are only groupings of permissions. Name: `<resource>:<action>` in English and lowercase (`orders:read`, `orders:cancel`, `orders:cancel:any`).
- **Deny by default**: without an express permission, access is denied.
- Roles are defined by business responsibility (`customer`, `support-agent`, `admin`), documented together with their permissions and applied with **least privilege**. Administration roles are few and audited.
- The mapping of roles to permissions lives in **infrastructure** (configuration) and is reviewed in the PR; changing it is a security change.

| Role | Permissions (example) |
|---|---|
| `customer` | `orders:read`, `orders:create`, `orders:cancel` |
| `support-agent` | `orders:read:any`, `orders:cancel:any` |
| `admin` | all those of `support-agent` and `users:manage` |

### 4.2 Implementation in the backend

Authorization is checked **in the application layer** (in the use cases), not only in the routers: this way it applies equally to any inbound adapter (API, worker, gRPC).

- The inbound adapter validates the token, converts the token roles into **permissions** and builds a `Principal` object (with no framework dependencies) that is included in the command or the query.
- The use case **requires the permission** (`require`) before running the logic.
- All routers are registered with the authentication dependency; only public endpoints (such as the health one) are registered without it. This way, a new endpoint is protected by default.

```python
# application/security/principal.py
from dataclasses import dataclass

from application.exceptions import AccessDeniedError


@dataclass(frozen=True)
class Principal:
    """The authenticated caller of a use case.

    Attributes:
        subject: The identifier of the user or service (``sub`` claim).
        permissions: The permissions granted to the caller.
    """

    subject: str
    permissions: frozenset[str]

    def has_permission(self, permission: str) -> bool:
        """Tell whether the caller holds a permission."""
        return permission in self.permissions

    def require(self, permission: str) -> None:
        """Require a permission.

        Raises:
            AccessDeniedError: If the caller does not hold the permission.
        """
        if permission not in self.permissions:
            raise AccessDeniedError(permission)
```

```python
# infrastructure/inbound/api/main.py (fragment)
app.include_router(health_router)  # public: declared explicitly
app.include_router(orders_router, dependencies=[Depends(authenticate)])  # protected
```

### 4.3 Object ownership

Having the permission is not enough: it must be checked that **the user can access that specific object** (this prevents access to other users' objects, BOLA/IDOR). It is the most important security rule of an API.

- Every use case that receives a resource identifier **verifies that the caller is its owner** (or that it holds the corresponding `:any` permission).
- If the resource does not exist **or** is not accessible, the response is the same (`404`): the existence of other people's resources is not revealed.
- Identifiers are not considered secrets or a protection (UUIDs are used, but the check is still performed).
- Responses include **only the properties** the caller may see (dedicated response schemas); whole entities or models are not returned. Likewise, when writing, only the permitted properties are accepted (`extra="ignore"` and specific input schemas).
- List operations filter by owner **in the query**, not after loading the data.

```python
# application/use_cases/cancel_order.py
import logging

from application.commands import CancelOrderCommand
from application.ports import OrdersRepository
from domain.exceptions import OrderNotFoundError

logger = logging.getLogger(__name__)


class CancelOrder:
    """Use case: cancel an order.

    Args:
        orders: The order repository.
    """

    def __init__(self, orders: OrdersRepository) -> None:
        self._orders = orders

    async def execute(self, command: CancelOrderCommand) -> None:
        """Cancel an order owned by the caller, or any order for support agents.

        Args:
            command: The command with the order identifier and the caller.

        Raises:
            AccessDeniedError: If the caller cannot cancel orders.
            OrderNotFoundError: If the order does not exist or is not accessible.
        """
        actor = command.actor
        actor.require("orders:cancel")
        logger.debug("Cancelling order: id=%s actor=%s", command.order_id, actor.subject)
        order = await self._orders.get(command.order_id)
        is_owner = order is not None and str(order.customer_id) == actor.subject
        if order is None or not (is_owner or actor.has_permission("orders:cancel:any")):
            logger.warning(
                "Order not found or not accessible: id=%s actor=%s",
                command.order_id,
                actor.subject,
            )
            raise OrderNotFoundError(command.order_id)
        order.cancel()
        await self._orders.update(order)
        logger.info("Order cancelled: id=%s actor=%s", order.id, actor.subject)
```

### 4.4 Frontend

- The interface **hides or disables** what the user cannot do (according to the token permissions), only to improve the experience. It is **not a security control**: the backend always checks again.
- Protected routes redirect to the login if there is no session; sensitive data is not loaded until there is a session.
- The permissions or roles used by the frontend come from the token or from a backend endpoint, never from values the user can edit.

### 4.5 Authorization tests

- Each protected use case has tests that cover: **without permission** (denied), **with permission on an own object** (allowed), **with permission on someone else's object** (not found) and the `:any` permission where it exists.
- The API integration tests check that **endpoints reject requests without a token (`401`) and with an invalid or expired token**, and that a new endpoint is not left public by mistake.

## 5. Secrets

Secrets are: passwords, API keys, tokens, private and encryption keys, connection strings with credentials and OIDC client secrets.

### 5.1 Rules

- Secrets are **not written in the code, the repository, the logs, error messages, deployment images or the frontend**.
- The application **only reads secrets with the configuration provider** (`get_secret`), in the configuration module (`Settings`). Secrets are stored **encrypted** (AES-256-GCM) in JSON files or in the `settings` table (`is_secret`), never in plain environment variables.
- **Bootstrap exception**: the master key (`CONFIG_SECRET_KEY`) and the connection string of the configuration database cannot be stored in the sources they unlock, so they are the only secrets injected through environment variables. How they get there depends on the environment (sections 5.2 and 5.3).
- Each **environment** (development, testing, staging, production) has **different secrets**; they are never reused.
- Secrets are assigned with **least privilege**: one database account per application, and **different accounts for running the application and for migrations** (the runtime one cannot modify the schema).
- Secrets are **not shared** by chat, email or tickets; they are delivered through the secrets manager.

### 5.2 Local development

- A **`.env`** file is used, which is **not versioned** (it is in `.gitignore`), with development values that have no real value.
- A **`.env.example`** is versioned with the variable names and dummy or empty values; it is updated every time a variable is added.
- No production value is used locally.

### 5.3 Servers (on-premise)

- The **bootstrap secrets** (`CONFIG_SECRET_KEY` and the configuration database connection string) are stored in a **secrets manager** (for example, HashiCorp Vault) that injects environment variables into the service, or, if there is no manager, in a **protected environment file** owned by `root` with `0600` permissions, loaded by `systemd` (`EnvironmentFile=`). The rest of the secrets travel encrypted in JSON files or in the `settings` table.
- The service runs as an **unprivileged user**, dedicated to the application, and with the relevant `systemd` restrictions (`NoNewPrivileges=true`, `ProtectSystem=strict`, `PrivateTmp=true`).
- Access to the manager and to the secrets files is limited to those who deploy, and is **audited**.

```ini
# /etc/systemd/system/orders.service (fragment)
[Service]
User=orders
EnvironmentFile=/etc/orders/orders.env   # owner root, mode 0600
NoNewPrivileges=true
ProtectSystem=strict
PrivateTmp=true
```

### 5.4 Rotation and leaks

- Secrets are **rotated** periodically (at most every 90 days, or according to the organisation's policy), when a person with access leaves the team and **immediately** if exposure is suspected.
- Secrets are detected in the repository with **gitleaks** (in the *pre-commit* on the changes and in continuous integration, section 9).
- **If a secret leaks** (commit, log, chat...): first it is **revoked and rotated** (deleting it from the history is not enough, because it is considered compromised), then it is removed from the history if appropriate and the accesses made with it are reviewed. It is recorded as an incident (section 10).

### 5.5 Frontend

- The frontend **contains no secrets**: everything compiled into the bundle is visible to any user. `VITE_*` variables are **public** configuration.
- A public OIDC client (SPA) **has no client secret**; security is provided by PKCE.
- Third-party service keys that must be used from the browser are restricted at the provider (by domain and by functionality).

## 6. API hardening (backend)

### 6.1 Input validation

- All input is validated at the edge with **schemas** (Pydantic): type, format, range and **maximum length**. Strings carry `max_length`, lists `max_length` and pagination a maximum (`page_size` ≤ 100).
- Values are validated against an **allowlist** (known valid values), not a denylist.
- Route and query **identifiers** are typed (`UUID`, integers), not free-form strings.
- Validated data is used; unvalidated data does not reach the domain. Unknown keys are ignored (`extra="ignore"`).

```python
# infrastructure/inbound/api/v1/schemas/list_orders_params.py
from pydantic import Field

from infrastructure.serialization import CamelModel


class ListOrdersParams(CamelModel):
    """Query parameters of the list orders endpoint."""

    page_size: int = Field(default=20, ge=1, le=100)
    status: str | None = Field(default=None, max_length=32)
```

### 6.2 Injection and deserialisation

- **SQL**: only queries with bound parameters (SQLAlchemy); SQL is never built by concatenating strings, not even for sorting or filtering (a list of allowed columns is used).
- **System commands** are not run with external data (`subprocess` without `shell=True` and with a fixed argument list, or avoided).
- **`pickle`**, `eval`, `exec` and `yaml.load` without `SafeLoader` are not used on external data.
- Received file names and paths are normalised and checked to ensure they stay within the permitted directory.

### 6.3 SSRF and outgoing calls

- The URLs the backend calls come from configuration, not from user input. If an external URL is unavoidable, it is validated against an **allowlist of destinations** and private and metadata ranges are blocked.
- Outgoing calls have a **maximum time** and do not follow redirects without checking them.
- Responses from external services are **validated** just like any input (they are not trusted).

### 6.4 Limits and resource consumption

- **Rate limiting** per user and per IP at the reverse proxy, with stricter limits on authentication and on sensitive business operations.
- **Maximum size** of request bodies at the proxy and in the application; maximum request time; connection limit.
- Costly queries have mandatory pagination and filter limits.

### 6.5 CORS, CSRF and headers

- **CORS**: an **explicit** list of allowed origins, loaded from configuration (`allow_origins`). Never `*` with credentials; methods and headers limited to those needed. If there is no frontend on another origin, CORS is not enabled.
- **CSRF**: with tokens in the `Authorization` header (no session cookies) it is not applicable; if any endpoint uses cookies, `SameSite` (`Lax` or `Strict`), an anti-CSRF token and an origin check are required.
- Response **security headers** (at the proxy or in a *middleware*): `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on responses with sensitive data.

```python
# infrastructure/inbound/api/main.py (fragment)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,  # explicit list from configuration
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "correlationId"],
)
```

### 6.6 Errors and exceptions

- Centralised handlers return **generic messages** and a correlation identifier; **never** stack traces, SQL queries, server paths or software versions.
- On an unexpected error, access is **denied** (fail securely): an exception in a permission check never equals "allowed".
- Authentication and authorization return `401` and `403`/`404` without indicating whether the user, the permission or the object failed.
- Debug mode is disabled outside development.

### 6.7 Files and Swagger portal

- **File upload** validates size, type (by content, not by extension) and name; the file is stored outside the public root with a generated name and is not executed.
- The **Swagger** portal (`/api/v1/docs`) is only enabled in pre-production environments (`swagger:enabled`) and is disabled in production.

## 7. Frontend hardening

### 7.1 XSS

- React escapes content by default. **`dangerouslySetInnerHTML` is not used** (the `react/no-danger` rule forbids it); if displaying external HTML is unavoidable, it is **sanitised** with a dedicated library (for example, DOMPurify) and justified in the PR.
- URLs that come from data (`href`, `src`) are validated: only `https:` (and `mailto:` where appropriate); never `javascript:`. Links to other sites use `rel="noopener noreferrer"`.
- `eval`, `new Function` and strings as code in timers are not used (`no-eval`, `no-implied-eval` and `no-new-func`).
- User data is not inserted into the DOM or the URL without encoding (`URL`/`URLSearchParams` are used).

### 7.2 Headers and CSP

The server that delivers the SPA (web server or proxy) sends a restrictive **Content-Security-Policy** and the rest of the security headers:

```
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' https://api.example.com https://idp.example.com; frame-ancestors 'none'; base-uri 'self'; form-action 'self'
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

- `script-src` **does not allow** `'unsafe-inline'` or `'unsafe-eval'`. If a component library needs inline styles, they are allowed for styles only and in the narrowest way possible.
- `connect-src` lists only the API and the IdP. `frame-ancestors 'none'` prevents *clickjacking*.
- Third-party resources (scripts, fonts, images) are avoided or served from the same origin; if they are loaded from a CDN, **Subresource Integrity** (`integrity`) is used.

### 7.3 Data in the browser

- **Sensitive data and tokens** are not stored in `localStorage`, `sessionStorage` or `IndexedDB`; the session state is in memory.
- Sensitive forms use the appropriate `autocomplete` attributes and responses with sensitive data are not cached (`Cache-Control: no-store`).
- The error messages the user sees do not reveal technical details (section 6.6); the details go to the log.

## 8. Data protection and encryption

### 8.1 Encryption in transit

- All traffic uses **TLS 1.2 or higher** (TLS 1.3 is recommended), including between internal services and towards the database and the message broker. There is no cleartext traffic.
- Certificates are valid and are **verified** (`verify-full` in PostgreSQL; verification is not disabled in HTTP clients, not even in pre-production).
- **HSTS** enabled on public endpoints.
- TLS termination is done at the reverse proxy with a maintained configuration (current suites and protocols, no SSLv3 or TLS 1.0/1.1).

### 8.2 Encryption at rest

- Data at rest (database, files, **backups** and logs) is stored on **encrypted volumes** or with the encryption of the storage system itself.
- Especially sensitive fields (official identifiers, payment data...) are additionally encrypted at **application level** (for example, AES-256-GCM), with keys held in the secrets manager and kept separate from the data.
- Backups are encrypted, with restricted access, and their restoration is tested periodically.

### 8.3 Cryptography

- **No custom cryptography is designed**: standard, maintained libraries are used (`cryptography`).
- Supported algorithms: AES-256-GCM (encryption), SHA-256 or higher (digest), RSA ≥ 2048 bits or elliptic curves (Ed25519, P-256) (signing), Argon2id (passwords, only if an application ever were to store them). MD5, SHA-1, DES/3DES and RC4 are **prohibited** for security purposes.
- Security-relevant random values (tokens, nonces, unpredictable identifiers) are generated with a cryptographic source (`secrets`), never with `random`.
- Keys are **rotated** and separated by environment and by purpose.

### 8.4 Personal data

| Class | Examples | Handling |
|---|---|---|
| **Public** | Published content | No restrictions |
| **Internal** | Configuration, operational data | Access limited to authorised staff |
| **Confidential** | Non-public business data | Access control, encryption at rest |
| **Personal** | Name, email, phone, user identifiers | Minimisation, defined purpose, encryption at rest, not recorded in logs |
| **Sensitive** | Health data, financial data, official identifiers | Application-level encryption, audited access, minimal retention |

- The **minimum** of personal data necessary for the purpose is collected, and what is stored, where and why is documented.
- A **retention period** is defined for each type of data, and data is deleted or anonymised when it expires; development and test environments use **fictitious or anonymised data**, never copies of production.
- **Logs and error messages contain no personal data** or secrets: identifiers are recorded, not whole objects (see section 10).
- The system makes it possible to honour individuals' rights (access, rectification and erasure) where the applicable regulation (for example, GDPR) requires it, and breaches involving personal data are notified to the authority within the legal deadline (72 hours under the GDPR).

## 9. Supply chain and automated analysis

### 9.1 Dependencies

- Dependencies are **pinned** and locked with a versioned lock file (`package-lock.json` in React; lock file or pinned versions in Python); reproducible installs use `npm ci`.
- Before adding a dependency, it is checked that it is **necessary**, that it is maintained, that its licence is compatible and that the name is the right one (beware of *typosquatting*). Few, well-known dependencies are preferred.
- The install scripts of new dependencies are reviewed.
- Dependencies are **updated periodically** (at least once a month) and vulnerabilities are handled within the deadlines in section 10.
- On each release, an **SBOM** (list of components, CycloneDX format) is generated for the backend (`cyclonedx-py`) and the frontend (`@cyclonedx/cyclonedx-npm`) and is kept with the version.

### 9.2 Static analysis (SAST)

- **Python**: the `ruff` security rules (`S`, equivalent to *bandit*) are enabled. Assertions in tests (`S101`) are allowed only in `tests/`.
- **React**: ESLint with `react/no-danger`, `react/jsx-no-target-blank`, `react/jsx-no-script-url`, `no-eval`, `no-implied-eval` and `no-new-func` set to `error`.

```toml
# pyproject.toml (fragment)
[tool.ruff.lint]
select = ["E", "W", "F", "I", "N", "D", "UP", "B", "SIM", "ASYNC", "ANN", "TID", "G", "RUF", "S"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D", "S101"]
```

### 9.3 Vulnerabilities in dependencies and secrets in the repository

- **`pip-audit`** (backend) and **`npm audit`** (frontend) detect dependencies with known vulnerabilities; they fail on **high or critical** severity.
- **`gitleaks`** detects secrets in the code and in the history; it runs in the *pre-commit* hook on staged changes and in continuous integration on the repository.
- A false positive is justified and added to the repository's exceptions list, with a comment; the tool is not disabled.

## 10. Operations and response

### 10.1 Audit logging

In addition to application logging, **security events** are recorded:

| Event | Level |
|---|---|
| Successful or failed authentication (without credentials or token) | `INFO` / `WARNING` |
| Access denied (insufficient permission, inaccessible object) | `WARNING` |
| Changes to roles, permissions or security configuration | `INFO` |
| Administrative actions and access to sensitive data | `INFO` |
| Rejection due to rate limiting or repeated validation | `WARNING` |
| Failure of a security check or unexpected error | `ERROR` |

- Each record includes date and time (UTC), **correlation identifier**, subject identifier (`sub`), action, resource identifier, result and origin of the request.
- Records **do not contain** tokens, passwords, secrets or unnecessary personal data, and cannot be modified by the application's users.
- Audit records are **retained** for the period defined by the organisation (at least 12 months is recommended) and are centralised in a system separate from the application server.
- **Alerts** are defined for anomalous patterns: repeated authentication failures, spikes in `401`, `403` or `429`, out-of-pattern access and token validation errors.

### 10.2 Vulnerability management

Vulnerabilities (in dependencies or in the code itself) are classified by **severity** (CVSS) and fixed within the deadline:

| Severity | Maximum remediation time |
|---|---|
| **Critical** | 7 days |
| **High** | 30 days |
| **Medium** | 90 days |
| **Low** | Planned in the backlog |

- A vulnerability that is **actively exploited** is treated as critical, regardless of its score.
- If it cannot be fixed within the deadline, the **mitigation** and the planned date are documented, with the approval of the security officer.
- Each fix includes a test that reproduces the problem.

### 10.3 Threat modelling in design

When designing a change that affects **identity, sensitive data, a new integration or the exposure of an endpoint**, a lightweight threat modelling exercise is carried out using the **STRIDE** questions:

| Threat | Question |
|---|---|
| **S**poofing | How is the caller authenticated? |
| **T**ampering | What data can be modified and how is its integrity protected? |
| **R**epudiation | Are the action and who performed it recorded? |
| **I**nformation disclosure | What information could leak, and to whom? |
| **D**enial of service | What limits prevent resource exhaustion? |
| **E**levation of privilege | How is access to what is not permitted prevented? |

The identified threats and their mitigations are recorded in the design of the change; those that are accepted are documented.

### 10.4 Incident response

1. **Detect and record**: an incident record is opened with date, description and initial scope.
2. **Contain**: whatever is affected is isolated (sessions or credentials are revoked, access is blocked, the feature is disabled).
3. **Eradicate and recover**: the cause is fixed, potentially exposed **secrets are rotated** and the service is restored.
4. **Notify**: those responsible are informed and, if personal data is affected, so are the authority and the affected individuals within the legal deadlines.
5. **Learn**: a subsequent review (*post-mortem*) without assigning blame, with improvement actions and their follow-up.

Each project identifies in its documentation who is notified of a security incident.

## 11. Verification

These security checks are run locally before opening a PR and in continuous integration, together with the quality checks; if any of them fails, the change is not merged:

```bash
.venv/bin/ruff check .                    # includes the security rules (S)
.venv/bin/pip-audit                       # vulnerable Python dependencies
npm audit --omit=dev --audit-level=high   # vulnerable frontend dependencies
gitleaks detect --source . --redact       # secrets in the repository
```

| Tool | What it checks | When |
|---|---|---|
| `ruff` (`S` rules) | Insecure patterns in Python | Local and CI |
| ESLint (security rules) | Insecure patterns in React (XSS, `eval`...) | Local and CI |
| `pip-audit` | Vulnerabilities in Python dependencies | CI and daily or weekly |
| `npm audit` | Vulnerabilities in frontend dependencies | CI and daily or weekly |
| `gitleaks` | Secrets in the code and in the history | Pre-commit and CI |
| Authorization tests | Permissions and object ownership (section 4.5) | Local and CI |

In addition, the **review of each PR** checks what cannot be automated: the authorization of new use cases and endpoints, that personal data is not recorded in logs and that no controls have been relaxed (CORS, CSP, limits).

## 12. Summary of restrictions

| Action | Allowed |
|---|---|
| Endpoint without authentication and authorization, except those explicitly declared public | ❌ |
| Storing or processing user passwords in the application (identity is managed by the IdP) | ❌ |
| Trusting the token without validating signature, issuer, audience and expiry | ❌ |
| Checking permissions only in the frontend, or only in the routers | ❌ |
| Accessing a resource by its identifier without checking that it belongs to the caller | ❌ |
| Storing tokens or sensitive data in `localStorage`, `sessionStorage` or cookies accessible from JavaScript | ❌ |
| Secrets in the code, the repository, the logs or the frontend (including `VITE_*` variables) | ❌ |
| Sharing or reusing secrets between environments | ❌ |
| Versioning `.env` files with real values | ❌ |
| Building SQL by concatenating strings, or using `eval`, `exec`, `pickle` or unsafe `yaml.load` with external data | ❌ |
| `dangerouslySetInnerHTML` without sanitising, or `eval` in the frontend | ❌ |
| CORS with `*` and credentials, or with unlisted origins | ❌ |
| Returning stack traces or internal details in error responses | ❌ |
| Traffic without TLS or with certificate verification disabled | ❌ |
| Logging secrets, tokens or personal data | ❌ |
| Production data in development or test environments | ❌ |
| Custom cryptography or obsolete algorithms (MD5, SHA-1, DES) | ❌ |
| Swagger enabled in production | ❌ |
| Adding dependencies without reviewing their necessity, maintenance and licence | ❌ |
| Ignoring critical or high dependency vulnerabilities past the deadline | ❌ |
| Merging changes without passing the security checks | ❌ |

## 13. Quick checklist

**When creating a project**
- [ ] Client registered in the IdP (exact redirect URIs, minimal *scopes*) and OIDC configuration through the configuration provider.
- [ ] Roles and permissions defined and documented; deny by default (authentication dependency on all routers except the public ones).
- [ ] `.env` in `.gitignore`, `.env.example` without real values, and a secrets manager or `0600` file on the servers for the bootstrap secrets only.
- [ ] Separate database accounts for the application and for migrations.
- [ ] `ruff` `S` rules, ESLint security rules, `pip-audit`, `npm audit` and `gitleaks` configured.
- [ ] CSP and security headers on the frontend server; TLS configured on the proxy.

**Before opening a PR**
- [ ] Security checks passed (`ruff`, `pip-audit`, `npm audit`, `gitleaks`).
- [ ] New endpoints and use cases with authentication, permission and **object ownership check**.
- [ ] Authorization tests: no permission, own object, someone else's object and no token.
- [ ] Inputs validated with schemas (types, lengths and ranges); pagination with a maximum.
- [ ] No secrets, tokens or personal data in the code, the logs or the error messages.
- [ ] Responses with only the necessary properties; generic errors, without internal details.
- [ ] New dependencies reviewed (necessity, maintenance, licence) and locked.
- [ ] Frontend: no unsanitised `dangerouslySetInnerHTML`, no tokens in browser storage and with the CSP updated if origins change.
- [ ] If the change affects identity, sensitive data, integrations or exposure: threat modelling done.

**Operations**
- [ ] Security events audited and alerts configured.
- [ ] Vulnerabilities handled within the deadlines (critical 7 days, high 30, medium 90).
- [ ] Secrets rotated periodically and upon any suspicion of exposure.
- [ ] Incident notification contact documented in the project.

## 14. Annex: mapping to OWASP

The tables relate each category to the sections of this guide where it is addressed. They are a reference; they do not replace the standards.

### OWASP Top 10 (2025)

| Category | Sections |
|---|---|
| A01 Broken Access Control | 4, 6.5, 6.6 |
| A02 Security Misconfiguration | 5, 6.5, 6.7, 7.2 |
| A03 Software Supply Chain Failures | 9 |
| A04 Cryptographic Failures | 8 |
| A05 Injection | 6.1, 6.2, 7.1 |
| A06 Insecure Design | 2, 10.3 |
| A07 Authentication Failures | 3 |
| A08 Software or Data Integrity Failures | 7.2, 9 |
| A09 Security Logging and Alerting Failures | 10.1 |
| A10 Mishandling of Exceptional Conditions | 6.6 |

### OWASP API Security Top 10 (2023)

| Category | Sections |
|---|---|
| API1 Broken Object Level Authorization | 4.3 |
| API2 Broken Authentication | 3 |
| API3 Broken Object Property Level Authorization | 4.3, 6.1 |
| API4 Unrestricted Resource Consumption | 6.4 |
| API5 Broken Function Level Authorization | 4.1, 4.2 |
| API6 Unrestricted Access to Sensitive Business Flows | 6.4, 10.3 |
| API7 Server Side Request Forgery | 6.3 |
| API8 Security Misconfiguration | 5, 6.5, 6.7 |
| API9 Improper Inventory Management | 6.7 |
| API10 Unsafe Consumption of APIs | 6.3 |

### OWASP ASVS 5.0 (chapters)

| Chapter | Sections |
|---|---|
| V1 Encoding and Sanitization | 6.1, 6.2, 7.1 |
| V2 Validation and Business Logic | 6.1, 6.4 |
| V3 Web Frontend Security | 7 |
| V4 API and Web Service | 6 |
| V5 File Handling | 6.7 |
| V6 Authentication | 3 |
| V7 Session Management | 3.2, 7.3 |
| V8 Authorization | 4 |
| V9 Self-contained Tokens | 3.1 |
| V10 OAuth and OIDC | 3 |
| V11 Cryptography | 8.3 |
| V12 Secure Communication | 8.1 |
| V13 Configuration | 5, 6.5 |
| V14 Data Protection | 8, 5 |
| V15 Secure Coding and Architecture | 2, 9, 10.3 |
| V16 Security Logging and Error Handling | 6.6, 10.1 |
