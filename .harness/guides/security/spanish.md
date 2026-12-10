# Guía de seguridad

Esta guía define los requisitos de seguridad de las aplicaciones: identidad y autorización (RBAC), gestión de secretos, endurecimiento de API y frontend, protección de datos, cadena de suministro, operación y respuesta a incidentes, y las verificaciones automáticas que se aplican antes de integrar un cambio.

> [English version](english.md)

## 1. Resumen

La seguridad se diseña desde el principio y se verifica de forma continua. Esta guía toma como base los marcos de **OWASP** y los traduce en reglas concretas y comprobables.

Contexto: se asume un backend en Python con **arquitectura hexagonal** (capas `domain`, `application` e `infrastructure`) y una API REST con FastAPI, y un frontend **React** como aplicación de página única (SPA) sin servidor propio. Los controles son aplicables igualmente a otras tecnologías.

### Marcos de referencia

| Marco | Edición | Uso en esta guía |
|---|---|---|
| **OWASP Top 10** (aplicaciones web) | 2025 | Riesgos que se previenen; correspondencia en el anexo |
| **OWASP API Security Top 10** | 2023 | Riesgos específicos de las APIs; correspondencia en el anexo |
| **OWASP ASVS** (*Application Security Verification Standard*) | 5.0 | Estándar de verificación: el objetivo es el **nivel 2**; sus capítulos se usan como referencia de revisión |
| **OWASP Proactive Controls** | 2024 | Controles preventivos que orientan las reglas por tema |

Las correspondencias con las categorías de cada marco se recogen en el anexo (sección 14). Si OWASP publica una edición nueva, se actualizan las referencias y se revisan las reglas afectadas.

Reglas de oro:

1. **Denegar por defecto**: todo endpoint exige autenticación y autorización salvo que se declare explícitamente público.
2. La **autenticación** se delega en un proveedor de identidad externo (OIDC); la aplicación no almacena contraseñas.
3. La **autorización** se comprueba en el backend, en la capa de aplicación, con RBAC y **comprobación de propiedad del objeto**; el frontend nunca es una barrera de seguridad.
4. Los **secretos** no están nunca en el código, el repositorio, los logs ni el frontend; se guardan **cifrados** en ficheros JSON o en la tabla `settings`, se leen con el proveedor de configuración (`get_secret`) y solo los secretos de arranque los inyecta un gestor de secretos.
5. **Toda entrada se valida** en el borde y toda salida se codifica; no se confía en el cliente.
6. Los datos se protegen **en tránsito (TLS)** y **en reposo**; se recoge el mínimo de datos personales necesario y no se registran en logs.
7. Las **dependencias** se bloquean, se auditan y se mantienen actualizadas.
8. Los eventos de seguridad quedan **auditados**; las vulnerabilidades se corrigen en plazo.
9. Antes de integrar cualquier cambio deben pasar las **verificaciones de seguridad** (sección 11).

## 2. Principios de seguridad

| Principio | Cómo se aplica |
|---|---|
| **Mínimo privilegio** | Usuarios, servicios, roles de base de datos y credenciales tienen solo los permisos que necesitan. |
| **Denegar por defecto** | Lo que no está permitido expresamente, está prohibido (endpoints, permisos, orígenes CORS, destinos de red). |
| **Defensa en profundidad** | Ningún control es el único: se combinan validación, autorización, cifrado, límites y auditoría. |
| **Seguro por defecto** | La configuración por defecto es la segura; relajarla es una decisión explícita y documentada. |
| **Validar en el borde** | Los datos externos se validan al entrar (schemas, límites); el dominio recibe datos ya válidos. |
| **No confiar en el cliente** | Todo lo que llega del navegador, de otra aplicación o de un mensaje se considera no confiable. |
| **Fallar de forma segura** | Ante un error se deniega el acceso y no se revelan detalles internos. |
| **Seguridad desde el diseño** | Los cambios que afectan a identidad, datos o exposición de red se analizan antes de implementarse (sección 10). |

## 3. Identidad y autenticación

La autenticación se delega en un **proveedor de identidad externo** (*identity provider*, IdP) que implementa **OpenID Connect / OAuth 2.1**. La guía no impone un proveedor concreto.

- Los usuarios se autentican en el IdP; la aplicación **no almacena ni procesa contraseñas**. La autenticación multifactor (MFA) y las políticas de contraseñas se configuran en el IdP.
- El frontend usa el flujo **Authorization Code con PKCE**; el backend recibe el **token de acceso** (JWT) en la cabecera `Authorization: Bearer`.
- Los tokens de acceso son de **vida corta** (minutos). La renovación se hace con el flujo del IdP (renovación silenciosa o *refresh token* con rotación).
- Cada aplicación se registra como **cliente propio** en el IdP, con las URI de redirección exactas (sin comodines) y solo los *scopes* necesarios.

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

### 3.1 Backend: validación del token

El backend **valida siempre** el token en cada petición; no basta con decodificarlo.

- **Firma** verificada con las claves públicas del IdP (JWKS), cacheadas y renovadas cuando aparece un `kid` desconocido.
- **Algoritmos** permitidos fijados en la configuración (por ejemplo, `RS256`); nunca `none` ni el algoritmo que declare el propio token.
- Se comprueban `iss` (emisor esperado), `aud` (esta API), `exp` (no caducado) y la presencia de `sub` e `iat`.
- Los errores de validación devuelven `401` sin detalles; las causas se registran en el log como `WARNING`, sin el token.
- La URL del IdP, el emisor y la audiencia salen de la configuración (proveedor de configuración; el secreto del cliente, si lo hay, se lee con `get_secret`).
- La descarga de las claves (JWKS) es asíncrona (`httpx.AsyncClient`); no se bloquea el bucle de eventos.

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

### 3.2 Frontend: Authorization Code con PKCE

- Se usa el flujo **Authorization Code con PKCE** mediante una librería OIDC mantenida (por ejemplo, `oidc-client-ts`); no se implementa el protocolo a mano.
- Los **tokens se guardan solo en memoria**. **Nunca** se almacenan en `localStorage`, `sessionStorage` ni en cookies accesibles desde JavaScript. Al recargar la página, la sesión se recupera con el IdP (renovación silenciosa).
- El token de acceso se añade a las peticiones en un único punto (el cliente HTTP) y no se escribe en logs ni en la URL.
- El cierre de sesión revoca la sesión en el IdP (*end session*) y borra el estado en memoria.
- La URL del IdP y el identificador del cliente son **configuración pública** (`VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID`); no son secretos.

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

### 3.3 Comunicación entre servicios

- Un servicio que llama a otro se autentica con su **propia identidad** (flujo *client credentials* del IdP), con permisos mínimos; no reutiliza el token del usuario salvo que se necesite propagar su identidad.
- Los endpoints internos exigen autenticación igual que los públicos; **estar en la red interna no es una credencial**.

### 3.4 Excepción: sesión en el servidor con cookie opaca

Cuando un backend se autentica contra el IdP en nombre de un frontend (el componente `oauth` del framework), los tokens permanecen en el servidor y el navegador solo guarda una **cookie de sesión opaca**. Se acepta como excepción a la regla del token *bearer* de esta sección, con estos controles:

- El flujo es Authorization Code con PKCE (`S256`), `state` y `nonce`, con un **cliente confidencial**: su secreto se lee de la configuración y nunca se guarda en la base de datos.
- La cookie es un valor aleatorio de al menos 256 bits (`secrets`), `HttpOnly`, `Secure`, `SameSite` (`Lax` o `Strict`) y, cuando es posible, con el prefijo `__Host-`. La base de datos guarda **solo su hash**; los tokens y el verificador de código se cifran en reposo.
- La sesión tiene una caducidad por **inactividad** y otra **absoluta**, y las sesiones caducadas o invalidadas se borran periódicamente.
- CSRF (sección 6.5): la excepción supone que **backend y frontend comparten el dominio principal**, así que `SameSite` es el control; los endpoints que cambian el estado nunca son `GET`. Si dejan de compartir dominio, el token anti-CSRF y la comprobación del origen vuelven a ser obligatorios.
- Los tokens, los valores de la cookie, el `state`, el `nonce` y los verificadores nunca se escriben en logs ni en errores.

## 4. Autorización (RBAC)

### 4.1 Modelo

- Se usa **RBAC** (*role-based access control*): los **roles** agrupan **permisos** y a los usuarios se les asignan roles en el IdP.
- Los **permisos** son lo que el código comprueba; los roles son solo agrupaciones de permisos. Nombre: `<recurso>:<acción>` en inglés y minúsculas (`orders:read`, `orders:cancel`, `orders:cancel:any`).
- **Denegar por defecto**: sin permiso expreso, se deniega.
- Los roles se definen por responsabilidad de negocio (`customer`, `support-agent`, `admin`), se documentan junto con sus permisos y se aplican con **mínimo privilegio**. Los roles de administración son pocos y están auditados.
- La asignación de roles a permisos vive en **infraestructura** (configuración) y se revisa en el PR; cambiarla es un cambio de seguridad.

| Rol | Permisos (ejemplo) |
|---|---|
| `customer` | `orders:read`, `orders:create`, `orders:cancel` |
| `support-agent` | `orders:read:any`, `orders:cancel:any` |
| `admin` | todos los de `support-agent` y `users:manage` |

### 4.2 Implementación en el backend

La autorización se comprueba **en la capa de aplicación** (en los casos de uso), no solo en los routers: así se aplica igual para cualquier adaptador de entrada (API, worker, gRPC).

- El adaptador de entrada valida el token, convierte los roles del token en **permisos** y construye un objeto `Principal` (sin dependencias de frameworks) que se incluye en el comando o la consulta.
- El caso de uso **exige el permiso** (`require`) antes de ejecutar la lógica.
- Todos los routers se registran con la dependencia de autenticación; solo los endpoints públicos (como el de salud) se registran sin ella. Así, un endpoint nuevo queda protegido por defecto.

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

### 4.3 Propiedad del objeto

Tener el permiso no basta: hay que comprobar que **el usuario puede acceder a ese objeto concreto** (evita el acceso a objetos de otros usuarios, BOLA/IDOR). Es la regla de seguridad más importante de una API.

- Todo caso de uso que recibe el identificador de un recurso **verifica que el llamante es su propietario** (o que tiene el permiso `:any` correspondiente).
- Si el recurso no existe **o** no es accesible, la respuesta es la misma (`404`): no se revela la existencia de recursos ajenos.
- Los identificadores no se consideran secretos ni una protección (se usan UUID, pero se comprueba igualmente).
- Las respuestas incluyen **solo las propiedades** que el llamante puede ver (schemas de respuesta propios); no se devuelven entidades ni modelos completos. De igual forma, al escribir solo se aceptan las propiedades permitidas (`extra="ignore"` y schemas de entrada específicos).
- Las operaciones de listado filtran por propietario **en la consulta**, no después de cargar los datos.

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

- La interfaz **oculta o deshabilita** lo que el usuario no puede hacer (según los permisos del token), solo para mejorar la experiencia. **No es un control de seguridad**: el backend vuelve a comprobarlo siempre.
- Las rutas protegidas redirigen al login si no hay sesión; los datos sensibles no se cargan hasta que hay sesión.
- Los permisos o roles que usa el frontend proceden del token o de un endpoint del backend, nunca de valores editables por el usuario.

### 4.5 Tests de autorización

- Cada caso de uso protegido tiene tests que cubren: **sin permiso** (denegado), **con permiso sobre un objeto propio** (permitido), **con permiso sobre un objeto ajeno** (no encontrado) y el permiso `:any` cuando exista.
- Los tests de integración de la API comprueban que **los endpoints rechazan peticiones sin token (`401`) y con token inválido o caducado** y que un endpoint nuevo no queda público por error.

## 5. Secretos

Son secretos: contraseñas, claves de API, tokens, claves privadas y de cifrado, cadenas de conexión con credenciales y secretos de cliente OIDC.

### 5.1 Reglas

- Los secretos **no se escriben en el código, el repositorio, los logs, los mensajes de error, las imágenes de despliegue ni el frontend**.
- La aplicación **solo lee secretos con el proveedor de configuración** (`get_secret`), en el módulo de configuración (`Settings`). Los secretos se guardan **cifrados** (AES-256-GCM) en ficheros JSON o en la tabla `settings` (`is_secret`), nunca en variables de entorno en claro.
- **Excepción de arranque**: la clave maestra (`CONFIG_SECRET_KEY`) y la cadena de conexión de la base de datos de configuración no pueden guardarse en las fuentes que desbloquean, por lo que son los únicos secretos que se inyectan por variables de entorno. Cómo llegan allí depende del entorno (secciones 5.2 y 5.3).
- Cada **entorno** (desarrollo, pruebas, preproducción, producción) tiene **secretos distintos**; nunca se reutilizan.
- Los secretos se asignan con **mínimo privilegio**: una cuenta de base de datos por aplicación, y **cuentas distintas para ejecutar la aplicación y para las migraciones** (la de ejecución no puede modificar el esquema).
- Los secretos **no se comparten** por chat, correo ni tickets; se entregan por el gestor de secretos.

### 5.2 Desarrollo local

- Se usa un fichero **`.env`**, que **no se versiona** (está en `.gitignore`), con valores de desarrollo sin valor real.
- Se versiona un **`.env.example`** con los nombres de las variables y valores ficticios o vacíos; se actualiza cada vez que se añade una variable.
- Ningún valor de producción se usa en local.

### 5.3 Servidores (on-premise)

- Los **secretos de arranque** (`CONFIG_SECRET_KEY` y la cadena de conexión de la base de datos de configuración) se almacenan en un **gestor de secretos** (por ejemplo, HashiCorp Vault) que inyecta variables de entorno al servicio, o, si no hay gestor, en un **fichero de entorno protegido** con propietario `root` y permisos `0600` cargado por `systemd` (`EnvironmentFile=`). El resto de secretos viajan cifrados en ficheros JSON o en la tabla `settings`.
- El servicio se ejecuta con un **usuario sin privilegios**, dedicado a la aplicación, y con las restricciones de `systemd` que correspondan (`NoNewPrivileges=true`, `ProtectSystem=strict`, `PrivateTmp=true`).
- El acceso al gestor y a los ficheros de secretos está limitado a quienes despliegan, y queda **auditado**.

```ini
# /etc/systemd/system/orders.service (fragment)
[Service]
User=orders
EnvironmentFile=/etc/orders/orders.env   # owner root, mode 0600
NoNewPrivileges=true
ProtectSystem=strict
PrivateTmp=true
```

### 5.4 Rotación y filtración

- Los secretos se **rotan** de forma periódica (como máximo cada 90 días, o según la política de la organización), cuando una persona con acceso deja el equipo y **inmediatamente** si se sospecha de su exposición.
- Se detectan secretos en el repositorio con **gitleaks** (en el *pre-commit* sobre los cambios y en la integración continua, sección 9).
- **Si un secreto se filtra** (commit, log, chat…): primero se **revoca y se rota** (borrarlo del historial no basta, porque se considera comprometido), después se elimina del historial si procede y se revisan los accesos realizados con él. Se registra como incidente (sección 10).

### 5.5 Frontend

- El frontend **no contiene secretos**: todo lo que se compila en el bundle es visible para cualquier usuario. Las variables `VITE_*` son configuración **pública**.
- Un cliente OIDC público (SPA) **no tiene secreto de cliente**; la seguridad la aporta PKCE.
- Las claves de servicios de terceros que haya que usar desde el navegador se restringen en el proveedor (por dominio y por funcionalidad).

## 6. Endurecimiento de la API (backend)

### 6.1 Validación de entrada

- Toda entrada se valida en el borde con **schemas** (Pydantic): tipo, formato, rango y **longitud máxima**. Las cadenas llevan `max_length`, las listas `max_length` y la paginación un máximo (`page_size` ≤ 100).
- Se validan por **lista de permitidos** (valores válidos conocidos), no por lista de prohibidos.
- Los **identificadores** de ruta y de consulta se tipan (`UUID`, enteros), no son cadenas libres.
- Los datos validados se usan; los no validados no pasan al dominio. Las claves desconocidas se ignoran (`extra="ignore"`).

```python
# infrastructure/inbound/api/v1/schemas/list_orders_params.py
from pydantic import Field

from infrastructure.serialization import CamelModel


class ListOrdersParams(CamelModel):
    """Query parameters of the list orders endpoint."""

    page_size: int = Field(default=20, ge=1, le=100)
    status: str | None = Field(default=None, max_length=32)
```

### 6.2 Inyección y deserialización

- **SQL**: solo consultas con parámetros enlazados (SQLAlchemy); nunca se construye SQL concatenando cadenas, ni siquiera para ordenar o filtrar (se usa una lista de columnas permitidas).
- No se ejecutan **comandos del sistema** con datos externos (`subprocess` sin `shell=True` y con lista de argumentos fija, o se evita).
- No se usa **`pickle`**, `eval`, `exec` ni `yaml.load` sin `SafeLoader` sobre datos externos.
- Los nombres de fichero y rutas recibidos se normalizan y se comprueba que quedan dentro del directorio permitido.

### 6.3 SSRF y llamadas salientes

- Las URL a las que llama el backend proceden de configuración, no de entradas del usuario. Si una URL externa es imprescindible, se valida contra una **lista de destinos permitidos** y se bloquean los rangos privados y de metadatos.
- Las llamadas salientes llevan **tiempo máximo** y no siguen redirecciones sin comprobarlas.
- Las respuestas de servicios externos se **validan** igual que cualquier entrada (no se confía en ellas).

### 6.4 Límites y consumo de recursos

- **Límite de tasa** (*rate limiting*) por usuario y por IP en el proxy inverso, con límites más estrictos en autenticación y en operaciones de negocio sensibles.
- **Tamaño máximo** del cuerpo de las peticiones en el proxy y en la aplicación; tiempo máximo de las peticiones; límite de conexiones.
- Las consultas costosas tienen paginación obligatoria y límites de filtros.

### 6.5 CORS, CSRF y cabeceras

- **CORS**: lista **explícita** de orígenes permitidos, cargada desde configuración (`allow_origins`). Nunca `*` con credenciales; métodos y cabeceras limitados a los necesarios. Si no hay frontend de otro origen, CORS no se habilita.
- **CSRF**: con tokens en cabecera `Authorization` (sin cookies de sesión) no es aplicable; si algún endpoint usa cookies, se exige `SameSite` (`Lax` o `Strict`), un token anti-CSRF y la comprobación del origen.
- **Cabeceras de seguridad** de las respuestas (en el proxy o en un *middleware*): `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` y `Cache-Control: no-store` en respuestas con datos sensibles.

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

### 6.6 Errores y excepciones

- Los manejadores centralizados devuelven **mensajes genéricos** y un identificador de correlación; **nunca** trazas de pila, consultas SQL, rutas del servidor ni versiones de software.
- Ante un error inesperado se **deniega** (falla de forma segura): una excepción en una comprobación de permisos nunca equivale a «permitido».
- La autenticación y la autorización devuelven `401` y `403`/`404` sin indicar si falló el usuario, el permiso o el objeto.
- El modo de depuración está desactivado fuera de desarrollo.

### 6.7 Ficheros y portal Swagger

- La **subida de ficheros** valida tamaño, tipo (por contenido, no por extensión) y nombre; se guarda fuera de la raíz pública con un nombre generado y no se ejecuta.
- El portal **Swagger** (`/api/v1/docs`) solo está habilitado en entornos previos a producción (`swagger:enabled`) y está desactivado en producción.

## 7. Endurecimiento del frontend

### 7.1 XSS

- React escapa el contenido por defecto. **No se usa `dangerouslySetInnerHTML`** (la regla `react/no-danger` lo prohíbe); si es imprescindible mostrar HTML externo, se **sanea** con una librería específica (por ejemplo, DOMPurify) y se justifica en el PR.
- Las URL que proceden de datos (`href`, `src`) se validan: solo `https:` (y `mailto:` si procede); nunca `javascript:`. Los enlaces a otros sitios usan `rel="noopener noreferrer"`.
- No se usan `eval`, `new Function` ni cadenas como código en temporizadores (`no-eval`, `no-implied-eval` y `no-new-func`).
- Los datos del usuario no se insertan en el DOM ni en la URL sin codificar (se usan `URL`/`URLSearchParams`).

### 7.2 Cabeceras y CSP

El servidor que entrega la SPA (servidor web o proxy) envía una **Content-Security-Policy** restrictiva y el resto de cabeceras de seguridad:

```
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' https://api.example.com https://idp.example.com; frame-ancestors 'none'; base-uri 'self'; form-action 'self'
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

- `script-src` **no admite** `'unsafe-inline'` ni `'unsafe-eval'`. Si una librería de componentes necesita estilos en línea, se permiten solo para estilos y de la forma más acotada posible.
- `connect-src` lista solo la API y el IdP. `frame-ancestors 'none'` evita el *clickjacking*.
- Los recursos de terceros (scripts, fuentes, imágenes) se evitan o se sirven desde el propio origen; si se cargan de un CDN se usa **Subresource Integrity** (`integrity`).

### 7.3 Datos en el navegador

- No se guardan **datos sensibles ni tokens** en `localStorage`, `sessionStorage` ni `IndexedDB`; el estado de la sesión está en memoria.
- Los formularios sensibles usan los atributos `autocomplete` adecuados y las respuestas con datos sensibles no se cachean (`Cache-Control: no-store`).
- Los mensajes de error que ve el usuario no revelan detalles técnicos (sección 6.6); los detalles van al log.

## 8. Protección de datos y cifrado

### 8.1 Cifrado en tránsito

- Todo el tráfico usa **TLS 1.2 o superior** (se recomienda TLS 1.3), también entre servicios internos y hacia la base de datos y el broker de mensajes. No hay tráfico en claro.
- Los certificados son válidos y se **verifican** (`verify-full` en PostgreSQL; no se desactiva la verificación en los clientes HTTP, ni siquiera en preproducción).
- **HSTS** habilitado en los endpoints públicos.
- La terminación TLS se hace en el proxy inverso con una configuración mantenida (suites y protocolos actuales, sin SSLv3 ni TLS 1.0/1.1).

### 8.2 Cifrado en reposo

- Los datos en reposo (base de datos, ficheros, **copias de seguridad** y registros) se almacenan en **volúmenes cifrados** o con el cifrado del propio sistema de almacenamiento.
- Los campos especialmente sensibles (identificadores oficiales, datos de pago…) se cifran además a **nivel de aplicación** (por ejemplo, AES-256-GCM), con claves en el gestor de secretos y separadas de los datos.
- Las copias de seguridad están cifradas, con acceso restringido, y se prueba su restauración periódicamente.

### 8.3 Criptografía

- **No se diseña criptografía propia**: se usan librerías estándar y mantenidas (`cryptography`).
- Algoritmos admitidos: AES-256-GCM (cifrado), SHA-256 o superior (resumen), RSA ≥ 2048 bits o curvas elípticas (Ed25519, P-256) (firma), Argon2id (contraseñas, solo si una aplicación llegara a almacenarlas). Están **prohibidos** MD5, SHA-1, DES/3DES y RC4 para fines de seguridad.
- Los valores aleatorios de seguridad (tokens, nonces, identificadores no predecibles) se generan con una fuente criptográfica (`secrets`), nunca con `random`.
- Las claves se **rotan** y se separan por entorno y por finalidad.

### 8.4 Datos personales

| Clase | Ejemplos | Tratamiento |
|---|---|---|
| **Público** | Contenido publicado | Sin restricciones |
| **Interno** | Configuración, datos operativos | Acceso limitado a personal autorizado |
| **Confidencial** | Datos de negocio no públicos | Control de acceso, cifrado en reposo |
| **Personal** | Nombre, correo, teléfono, identificadores de usuario | Minimización, finalidad definida, cifrado en reposo, no se registra en logs |
| **Sensible** | Datos de salud, financieros, identificadores oficiales | Cifrado a nivel de aplicación, acceso auditado, retención mínima |

- Se **recoge el mínimo** de datos personales necesario para la finalidad y se documenta qué se guarda, dónde y por qué.
- Se define un **periodo de retención** para cada tipo de dato y se eliminan o anonimizan al cumplirse; los entornos de desarrollo y pruebas usan **datos ficticios o anonimizados**, nunca copias de producción.
- Los **logs y los mensajes de error no contienen datos personales** ni secretos: se registran identificadores, no objetos completos (ver sección 10).
- El sistema permite atender los derechos de las personas (acceso, rectificación y supresión) cuando la normativa aplicable (por ejemplo, RGPD) lo exija, y las brechas con datos personales se notifican a la autoridad en el plazo legal (72 horas en el RGPD).

## 9. Cadena de suministro y análisis automático

### 9.1 Dependencias

- Las dependencias están **acotadas** y bloqueadas con un fichero de bloqueo versionado (`package-lock.json` en React; fichero de bloqueo o versiones acotadas en Python); las instalaciones reproducibles usan `npm ci`.
- Antes de añadir una dependencia se comprueba que es **necesaria**, que está mantenida, que su licencia es compatible y que el nombre es el correcto (cuidado con el *typosquatting*). Se prefieren pocas dependencias y bien conocidas.
- Los scripts de instalación de las dependencias nuevas se revisan.
- Las dependencias se **actualizan de forma periódica** (al menos una vez al mes) y las vulnerabilidades se tratan en los plazos de la sección 10.
- En cada release se genera un **SBOM** (lista de componentes, formato CycloneDX) del backend (`cyclonedx-py`) y del frontend (`@cyclonedx/cyclonedx-npm`) y se conserva con la versión.

### 9.2 Análisis estático (SAST)

- **Python**: se activan las reglas de seguridad de `ruff` (`S`, equivalentes a *bandit*). Las aserciones en tests (`S101`) se permiten solo en `tests/`.
- **React**: ESLint con `react/no-danger`, `react/jsx-no-target-blank`, `react/jsx-no-script-url`, `no-eval`, `no-implied-eval` y `no-new-func` en `error`.

```toml
# pyproject.toml (fragment)
[tool.ruff.lint]
select = ["E", "W", "F", "I", "N", "D", "UP", "B", "SIM", "ASYNC", "ANN", "TID", "G", "RUF", "S"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D", "S101"]
```

### 9.3 Vulnerabilidades en dependencias y secretos en el repositorio

- **`pip-audit`** (backend) y **`npm audit`** (frontend) detectan dependencias con vulnerabilidades conocidas; fallan con severidad **alta o crítica**.
- **`gitleaks`** detecta secretos en el código y en el historial; se ejecuta en el *pre-commit* sobre los cambios en staging y en la integración continua sobre el repositorio.
- Un falso positivo se justifica y se añade a la lista de excepciones del repositorio, con un comentario; no se desactiva la herramienta.

## 10. Operación y respuesta

### 10.1 Logging de auditoría

Además del logging de la aplicación, se registran los **eventos de seguridad**:

| Evento | Nivel |
|---|---|
| Autenticación correcta o fallida (sin credenciales ni token) | `INFO` / `WARNING` |
| Acceso denegado (permiso insuficiente, objeto no accesible) | `WARNING` |
| Cambios de roles, permisos o configuración de seguridad | `INFO` |
| Acciones administrativas y acceso a datos sensibles | `INFO` |
| Rechazo por límite de tasa o por validación repetida | `WARNING` |
| Fallo de una comprobación de seguridad o error inesperado | `ERROR` |

- Cada registro incluye fecha y hora (UTC), **identificador de correlación**, identificador del sujeto (`sub`), acción, identificador del recurso, resultado y origen de la petición.
- Los registros **no contienen** tokens, contraseñas, secretos ni datos personales innecesarios, y no se pueden modificar por los usuarios de la aplicación.
- Los registros de auditoría se **conservan** durante el periodo definido por la organización (se recomienda al menos 12 meses) y se centralizan en un sistema aparte del servidor de la aplicación.
- Se definen **alertas** sobre patrones anómalos: fallos de autenticación repetidos, picos de `401`, `403` o `429`, accesos fuera de patrón y errores de validación de tokens.

### 10.2 Gestión de vulnerabilidades

Las vulnerabilidades (de dependencias o del propio código) se clasifican por **severidad** (CVSS) y se corrigen en plazo:

| Severidad | Plazo máximo de corrección |
|---|---|
| **Crítica** | 7 días |
| **Alta** | 30 días |
| **Media** | 90 días |
| **Baja** | Se planifica en el backlog |

- Una vulnerabilidad **explotada activamente** se trata como crítica, con independencia de su puntuación.
- Si no se puede corregir en plazo, se documenta la **mitigación** y la fecha prevista, con la aprobación del responsable de seguridad.
- Cada corrección incluye un test que reproduce el problema.

### 10.3 Modelado de amenazas en el diseño

Al diseñar un cambio que afecte a **identidad, datos sensibles, una nueva integración o la exposición de un endpoint**, se hace un modelado de amenazas ligero con las preguntas **STRIDE**:

| Amenaza | Pregunta |
|---|---|
| **S**poofing (suplantación) | ¿Cómo se autentica quien llama? |
| **T**ampering (manipulación) | ¿Qué datos se pueden modificar y cómo se protege su integridad? |
| **R**epudiation (repudio) | ¿Queda registrada la acción y quién la realizó? |
| **I**nformation disclosure (revelación) | ¿Qué información se podría filtrar y a quién? |
| **D**enial of service (denegación) | ¿Qué límites evitan el agotamiento de recursos? |
| **E**levation of privilege (elevación) | ¿Cómo se evita acceder a lo que no corresponde? |

Las amenazas identificadas y sus mitigaciones se recogen en el diseño del cambio; las que se aceptan, se documentan.

### 10.4 Respuesta a incidentes

1. **Detectar y registrar**: se abre un registro del incidente con fecha, descripción y alcance inicial.
2. **Contener**: se aísla lo afectado (se revocan sesiones o credenciales, se bloquea el acceso, se desactiva la función).
3. **Erradicar y recuperar**: se corrige la causa, se **rotan los secretos** potencialmente expuestos y se restaura el servicio.
4. **Notificar**: se avisa a los responsables y, si hay datos personales afectados, a la autoridad y a los afectados en los plazos legales.
5. **Aprender**: revisión posterior (*post-mortem*) sin atribuir culpas, con acciones de mejora y su seguimiento.

Cada proyecto identifica en su documentación a quién se notifica un incidente de seguridad.

## 11. Verificación

Estas comprobaciones de seguridad se ejecutan en local antes de abrir un PR y en la integración continua, junto con las de calidad; si alguna falla, el cambio no se integra:

```bash
.venv/bin/ruff check .                    # includes the security rules (S)
.venv/bin/pip-audit                       # vulnerable Python dependencies
npm audit --omit=dev --audit-level=high   # vulnerable frontend dependencies
gitleaks detect --source . --redact       # secrets in the repository
```

| Herramienta | Qué comprueba | Cuándo |
|---|---|---|
| `ruff` (reglas `S`) | Patrones inseguros en Python | Local y CI |
| ESLint (reglas de seguridad) | Patrones inseguros en React (XSS, `eval`…) | Local y CI |
| `pip-audit` | Vulnerabilidades en dependencias de Python | CI y a diario o semanalmente |
| `npm audit` | Vulnerabilidades en dependencias del frontend | CI y a diario o semanalmente |
| `gitleaks` | Secretos en el código y en el historial | Pre-commit y CI |
| Tests de autorización | Permisos y propiedad del objeto (sección 4.5) | Local y CI |

Además, en la **revisión de cada PR** se comprueba lo que no puede automatizarse: la autorización de los casos de uso y endpoints nuevos, que los datos personales no se registran en logs y que no se han relajado controles (CORS, CSP, límites).

## 12. Resumen de restricciones

| Acción | Permitida |
|---|---|
| Endpoint sin autenticación y autorización, salvo los públicos declarados explícitamente | ❌ |
| Almacenar o procesar contraseñas de usuarios en la aplicación (la identidad la gestiona el IdP) | ❌ |
| Confiar en el token sin validar firma, emisor, audiencia y caducidad | ❌ |
| Comprobar permisos solo en el frontend, o solo en los routers | ❌ |
| Acceder a un recurso por su identificador sin comprobar que pertenece al llamante | ❌ |
| Guardar tokens o datos sensibles en `localStorage`, `sessionStorage` o cookies accesibles desde JavaScript | ❌ |
| Secretos en el código, el repositorio, los logs o el frontend (incluidas variables `VITE_*`) | ❌ |
| Compartir o reutilizar secretos entre entornos | ❌ |
| Versionar ficheros `.env` con valores reales | ❌ |
| Construir SQL concatenando cadenas, o usar `eval`, `exec`, `pickle` o `yaml.load` inseguros con datos externos | ❌ |
| `dangerouslySetInnerHTML` sin sanear, o `eval` en el frontend | ❌ |
| CORS con `*` y credenciales, o con orígenes no listados | ❌ |
| Devolver trazas de pila o detalles internos en las respuestas de error | ❌ |
| Tráfico sin TLS o con la verificación de certificados desactivada | ❌ |
| Registrar secretos, tokens o datos personales en logs | ❌ |
| Datos de producción en entornos de desarrollo o pruebas | ❌ |
| Criptografía propia o algoritmos obsoletos (MD5, SHA-1, DES) | ❌ |
| Swagger habilitado en producción | ❌ |
| Añadir dependencias sin revisar su necesidad, mantenimiento y licencia | ❌ |
| Ignorar vulnerabilidades críticas o altas de dependencias fuera de plazo | ❌ |
| Integrar cambios sin pasar las verificaciones de seguridad | ❌ |

## 13. Checklist rápida

**Al crear un proyecto**
- [ ] Cliente registrado en el IdP (URI de redirección exactas, *scopes* mínimos) y configuración OIDC mediante el proveedor de configuración.
- [ ] Roles y permisos definidos y documentados; denegación por defecto (dependencia de autenticación en todos los routers salvo los públicos).
- [ ] `.env` en `.gitignore`, `.env.example` sin valores reales, y gestor de secretos o fichero `0600` en los servidores solo para los secretos de arranque.
- [ ] Cuentas de base de datos distintas para la aplicación y para las migraciones.
- [ ] `S` de `ruff`, reglas de seguridad de ESLint, `pip-audit`, `npm audit` y `gitleaks` configurados.
- [ ] CSP y cabeceras de seguridad en el servidor del frontend; TLS configurado en el proxy.

**Antes de abrir un PR**
- [ ] Verificaciones de seguridad superadas (`ruff`, `pip-audit`, `npm audit`, `gitleaks`).
- [ ] Endpoints y casos de uso nuevos con autenticación, permiso y **comprobación de propiedad del objeto**.
- [ ] Tests de autorización: sin permiso, objeto propio, objeto ajeno y sin token.
- [ ] Entradas validadas con schemas (tipos, longitudes y rangos); paginación con máximo.
- [ ] Sin secretos, tokens ni datos personales en el código, los logs ni los mensajes de error.
- [ ] Respuestas con solo las propiedades necesarias; errores genéricos, sin detalles internos.
- [ ] Dependencias nuevas revisadas (necesidad, mantenimiento, licencia) y bloqueadas.
- [ ] Frontend: sin `dangerouslySetInnerHTML` sin sanear, sin tokens en el almacenamiento del navegador y con la CSP actualizada si cambian los orígenes.
- [ ] Si el cambio afecta a identidad, datos sensibles, integraciones o exposición: modelado de amenazas hecho.

**Operación**
- [ ] Eventos de seguridad auditados y alertas configuradas.
- [ ] Vulnerabilidades tratadas en los plazos (crítica 7 días, alta 30, media 90).
- [ ] Secretos rotados periódicamente y ante cualquier sospecha de exposición.
- [ ] Contacto de notificación de incidentes documentado en el proyecto.

## 14. Anexo: correspondencia con OWASP

Las tablas relacionan cada categoría con las secciones de esta guía donde se aborda. Son una referencia; no sustituyen a los estándares.

### OWASP Top 10 (2025)

| Categoría | Secciones |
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

| Categoría | Secciones |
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

### OWASP ASVS 5.0 (capítulos)

| Capítulo | Secciones |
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
