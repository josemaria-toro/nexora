# nexora

> English version: [project.en.md](project.en.md)

| Campo | Contenido |
|---|---|
| Proyecto | nexora |
| Responsable | José María Toro |
| Repositorio | https://github.com/josemaria-toro/nexora |
| Estado | Publicado |
| Última versión | 1.0.0 |
| Última actualización | 2026-12-11 |

## 1. Contexto y objetivos

### Contexto
`nexora` es una pieza fundamental de la plataforma de desarrollo agéntico **agentix**. Es un framework de desarrollo en Python que ofrece un conjunto de componentes para estandarizar y acelerar el desarrollo de nuevos productos basados en Python.

### Objetivos
- Ofrecer componentes reutilizables y bien probados (configuración, persistencia, seguridad, logging, caché…) para que los productos no los reimplementen.
- Imponer una forma de trabajar: arquitectura hexagonal, E/S asíncrona y las guías del proyecto en `.harness/guides/`.

### Alcance
Incluye: los componentes de la sección 3. No incluye: la lógica de negocio de cada producto, las interfaces de usuario ni el despliegue de los productos construidos con el framework.

### Usuarios y actores
Desarrolladores de productos de agentix que dependen de `nexora`, y los agentes de código que trabajan sobre ellos.

### Glosario
| Término | Significado |
|---|---|
| Component | Subpaquete de `nexora/` con su propia API pública (por ejemplo, `nexora.cache`) |
| agentix | La plataforma de desarrollo agéntico a la que pertenece `nexora` |
| Specification | Un cambio de OpenSpec que describe el comportamiento de un componente |

### Restricciones y supuestos
Python 3.12 o superior; toda la E/S es asíncrona; PostgreSQL es la base de datos objetivo (SQLite se usa en los tests unitarios); la identidad se delega en un proveedor externo (Microsoft Entra ID).

## 2. Diagrama de arquitectura

`nexora` es una librería: se ejecuta dentro de los productos que la importan.

```mermaid
flowchart LR
    dev([Desarrollador de producto]) --> product[Producto construido sobre nexora]
    product --> nexora[Framework nexora]
    nexora -->|SQL / asyncpg| db[(PostgreSQL)]
    nexora -.->|HTTPS / OIDC| idp[Microsoft Entra ID]
```

## 3. Diagrama de componentes

Las flechas apuntan al componente que se utiliza.

```mermaid
flowchart TB
    oauth --> configuration
    oauth --> persistence
    oauth --> cache
    oauth --> cryptography
    configuration --> persistence
    configuration --> cryptography
    configuration --> core
    persistence --> core
    logging --> diagnostics
    cache --> errors
    core --> errors
    cryptography --> errors
    diagnostics --> errors
    persistence --> errors
```

| Componente | Responsabilidad |
|---|---|
| `errors` | Tipos de error comunes del framework |
| `core` | Conversión de valores y generación de identificadores |
| `diagnostics` | Actividades y propagación del contexto de traza |
| `logging` | Loggers de consola y de fichero plano |
| `cryptography` | Cifrado AES-256-GCM |
| `cache` | Caché en memoria |
| `configuration` | Proveedor de configuración (entorno, ficheros JSON, base de datos) y secretos |
| `persistence` | Acceso a base de datos, repositorios, paginación y unidad de trabajo |
| `oauth` | Sesiones en el servidor e inicio de sesión mediante el proveedor de identidad |

## 4. Diagrama de clases

El comportamiento de cada componente se describe en su especificación de OpenSpec (`openspec/specs/`). El diagrama muestra las clases públicas agrupadas por componente.

```mermaid
classDiagram
    class BaseError
    BaseError <|-- ArgumentError
    BaseError <|-- AuthenticationError
    BaseError <|-- ConfigurationError
    BaseError <|-- ConflictError
    BaseError <|-- CryptographyError
    BaseError <|-- IdentityProviderError
    BaseError <|-- NotFoundError
    BaseError <|-- RateLimitError
    BaseError <|-- TraceContextError
    BaseError <|-- TypeCastError

    class BaseCipher {
        <<abstract>>
        +encrypt(secret, context) str
        +decrypt(token, context) str
    }
    BaseCipher <|-- Aes256GcmCipher

    class BaseCache {
        <<abstract>>
        +add(key, value, ttl) None
        +set(key, value, ttl) None
        +get(key, expected_type) T
        +remove(key) None
    }
    BaseCache <|-- InMemoryCache

    class BaseSource {
        <<abstract>>
        +load() list~Entry~
    }
    BaseSource <|-- EnvironmentVariablesSource
    BaseSource <|-- JsonFileSource
    BaseSource <|-- DatabaseSource
    class ConfigurationBuilder {
        +add_environment_variables(prefix) Self
        +add_json_file(file_name) Self
        +add_database(session) Self
        +build() BaseConfigurationProvider
    }
    class BaseConfigurationProvider {
        <<abstract>>
        +get_value(key, type) T
        +get_secret(key, type) T
    }
    BaseConfigurationProvider <|-- ConfigurationProvider
    ConfigurationBuilder --> BaseSource : loads
    ConfigurationBuilder --> ConfigurationProvider : builds
    ConfigurationProvider --> BaseCipher : decrypts secrets

    class Database {
        +session() AsyncSession
        +dispose() None
    }
    class UnitOfWork {
        +session AsyncSession
    }
    class BaseRepository~M~ {
        +insert(model) M
        +select(identifier) M
        +select_many(page) Page
        +update(model) M
        +delete(target) None
    }
    UnitOfWork --> Database : uses
    BaseRepository --> BaseModel : persists

    class BaseLogger
    BaseLogger <|-- ConsoleLogger
    BaseLogger <|-- FlatFileLogger
    class Activity
    class ActivityContext
    Activity --> ActivityContext : has

    class SessionService
    class OAuthSessionMiddleware
    class OAuthEntraIDRouter
    class EntraIdClient
    BaseIdentityProviderClient <|-- EntraIdClient
    OAuthEntraIDRouter --> EntraIdClient : uses
    OAuthEntraIDRouter --> SessionService : uses
    OAuthSessionMiddleware --> SessionService : uses
```

## 5. Ejemplos de uso

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

Leer la configuración de variables de entorno y usar la caché en memoria (ejemplo probado):

```python
import asyncio
from datetime import timedelta

from nexora.cache import InMemoryCache, InMemoryCacheOptions
from nexora.configuration import ConfigurationBuilder


async def main() -> None:
    environ = {"ORDERS_HTTP__PORT": "8080", "ORDERS_SESSION__IDLE_TIME": "30"}
    provider = await (
        ConfigurationBuilder(environ).add_environment_variables("ORDERS_").build()
    )
    print(provider.get_value("http:port", int))  # 8080
    print(provider.get_value("session:idleTime", int))  # 30

    options = InMemoryCacheOptions(
        max_items=100,
        default_ttl=timedelta(minutes=5),
        cleanup_interval=timedelta(seconds=30),
    )
    async with InMemoryCache(options) as cache:
        await cache.add("answer", 42)
        print(await cache.get("answer", int))  # 42


asyncio.run(main())
```

## 6. Configuración

El framework no lee configuración propia salvo la clave maestra; cada producto construye sus ajustes con `nexora.configuration`. Las claves que usan los componentes se documentan en sus especificaciones.

| Clave | Descripción | Tipo | Valor por defecto | Obligatoria | Origen |
|---|---|---|---|---|---|
| `CONFIG_SECRET_KEY` | Clave maestra (AES-256-GCM) que descifra los secretos de las fuentes; secreto de arranque inyectado por el entorno o un gestor de secretos (el valor nunca se documenta) | string | — | Solo si se leen secretos | Entorno |

## 7. Casos de uso

### UC-01 Construir la configuración de un producto

| Campo | Contenido |
|---|---|
| Actores | Desarrollador de producto |
| Precondiciones | El producto define el prefijo de sus variables de entorno y sus fuentes |
| Flujo principal | 1. Crear un `ConfigurationBuilder`. 2. Añadir las fuentes. 3. Construir el proveedor. 4. Leer valores con `get_value` o `get_secret`. |
| Flujos alternativos y errores | Una clave inexistente lanza un error de no encontrado; un valor inválido lanza un error de conversión de tipo; construir con entradas cifradas y sin cifrador, o leer un secreto que no está cifrado o no se puede descifrar, lanza un error de configuración |
| Postcondiciones | Se dispone de un objeto de ajustes tipado e inmutable |

```mermaid
sequenceDiagram
    actor Dev as Desarrollador de producto
    participant B as ConfigurationBuilder
    participant P as ConfigurationProvider
    Dev->>B: añadir fuentes
    Dev->>B: build()
    B-->>Dev: proveedor
    Dev->>P: get_value(clave)
    P-->>Dev: valor tipado
```

## 8. Integración con otros sistemas

| Sistema | Sentido | Protocolo / formato | Autenticación | Contrato | Contacto | Comportamiento ante fallo |
|---|---|---|---|---|---|---|
| PostgreSQL | Saliente | SQL sobre asyncpg | Credenciales de base de datos (secreto) | Modelos de SQLAlchemy | Responsable del producto | Los errores llegan al llamante |
| Microsoft Entra ID | Saliente | HTTPS / OIDC | Cliente confidencial | OpenID Connect | Responsable del producto | El inicio de sesión falla con un error del proveedor de identidad |

## 9. Entornos disponibles

`nexora` es una librería y no se despliega por sí sola.

| Entorno | Propósito | Rama / versión desplegada | URL | Acceso | Responsable |
|---|---|---|---|---|---|
| Desarrollo | Integración de cambios | `develop` | — | Equipo de desarrollo | José María Toro |
| Producción | Versiones publicadas | `main` (última etiqueta `v<x.y.z>`) | — | Consumidores de la librería | José María Toro |

## 10. Generación de artefactos

### Requisitos
Python 3.12 o superior, Docker (las pruebas se ejecutan en contenedores).

### Pasos de construcción
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pip wheel . --no-deps -w dist
docker compose -f docker-compose.test.yml run --rm tests pytest
docker compose -f docker-compose.test.yml run --rm tests pytest -m integration --no-cov
docker compose -f docker-compose.test.yml down -v
```

La imagen de pruebas es reproducible y sin privilegios: `Dockerfile.test` fija por digest la imagen base de Python (y `docker-compose.test.yml` la de PostgreSQL), fija pip, instala las dependencias con las versiones exactas de `constraints.txt` (`-c constraints.txt`) y se ejecuta como el usuario no root `nexora`. Las versiones se refrescan cada mes, y siempre que cambien los rangos de `pyproject.toml`, así; después se revisa el diff y se ejecuta `pip-audit`:

```bash
docker run --rm -v "$PWD":/src:ro python:3.12-slim sh -c 'cp -r /src /w && cd /w && python -m venv /v && /v/bin/python -m pip install -q "pip==26.3.1" && /v/bin/python -m pip install -q -e ".[dev]" && /v/bin/python -m pip freeze --exclude-editable' > constraints.txt
docker compose -f docker-compose.test.yml build --no-cache tests
docker compose -f docker-compose.test.yml run --rm tests pip-audit
```

Para actualizar una imagen base, se sustituye su digest (`docker buildx imagetools inspect <imagen>:<etiqueta>`).

### Artefactos generados
Un wheel de Python llamado `nexora-<versión>`. Las versiones de producción coinciden con la etiqueta `v<major>.<minor>.<revision>` de `main`.

### Pipeline de CI
`.github/workflows/ci.yml` se ejecuta en cada push a `main` y `develop` y en cada pull request hacia ellas, con permisos de solo lectura y acciones fijadas a commits SHA.

```mermaid
flowchart LR
    trigger([push o pull request]) --> verify
    trigger --> secrets
    subgraph verify [Job verify, entorno de pruebas en Docker]
        direction LR
        b[black] --> r[ruff] --> m[mypy] --> l[lint-imports] --> a[pip-audit] --> u[pytest] --> i[pytest integración]
    end
    secrets[Job secrets: gitleaks sobre todo el historial]
```

Que el workflow sea una comprobación de estado obligatoria en `main` y `develop` es un ajuste del repositorio. `.pre-commit-config.yaml` añade el hook de gitleaks (`pre-commit install`).

## 11. Despliegue

La librería se publica como wheel; no hay despliegue en ejecución. La reversión consiste en fijar la versión anterior en el producto que la consume.

## 12. Registro de cambios

## [Unreleased]

## [1.0.0] - 2026-12-11

### Added
- Estructura inicial del proyecto: guías, configuración de OpenSpec, formularios de issues y empaquetado.
- Componente `nexora.errors`: la raíz `BaseError` y los errores comunes, de argumentos, de criptografía, del proveedor de identidad y del contexto de traza.
- Componente `nexora.core`: conversión de valores (`Convert`) y generación de UUID versión 7 ordenados en el tiempo (`IdentifierGenerator`).
- Componente `nexora.diagnostics`: actividades W3C Trace Context (`Activity`, `ActivityContext`, `ActivityTraceFlags`) con una actividad actual por contexto de ejecución.
- Componente `nexora.cryptography`: el contrato `BaseCipher` y el cifrador AES-256-GCM (`Aes256GcmCipher`).
- Componente `nexora.cache`: el contrato `BaseCache` y una caché en memoria (`InMemoryCache`) con caducidad y limpieza en segundo plano.
- `nexora.cache`: `BaseCache.set` (y `InMemoryCache.set`) guarda un valor bajo una clave reemplazando el elemento existente, aplicando la comprobación de capacidad solo a las claves nuevas. Las implementaciones de `BaseCache` de terceros deben implementar ahora `set`.
- Componente `nexora.persistence`: acceso a base de datos sobre SQLAlchemy (`Database`, `UnitOfWork`), `BaseModel`, `BaseRepository` y paginación (`Page`).
- Componente `nexora.logging`: loggers de consola y de fichero plano (`ConsoleLogger`, `FlatFileLogger`) con rotación por tamaño y contexto de traza.
- Componente `nexora.configuration`: proveedor de configuración construido a partir de variables de entorno, ficheros JSON y base de datos, con secretos cifrados y lecturas tipadas.
- Sesiones de `nexora.oauth`: sesiones en el servidor con cookie opaca (`SessionService`, `SessionCleanup`, `OAuthSessionMiddleware`), aplicaciones y sus repositorios.
- Límite de logins de `nexora.oauth`: `SessionOptions.max_pending_logins_per_address` (por defecto 30, clave `oauth:session:maxPendingLoginsPerAddress`) limita los logins pendientes no caducados de una dirección de cliente; `GET /login` responde `429` `TOO_MANY_LOGINS` con `Retry-After`, y `SessionService.start_login` lanza el nuevo `RateLimitError` (código `rate_limit`) y registra un WARNING sin secretos. La comprobación no es atómica con la inserción, por lo que peticiones concurrentes pueden superar el límite por unas pocas, y no sustituye a un limitador de tasa delante del router.
- Inicio de sesión con Entra ID de `nexora.oauth`: cliente del proveedor de identidad (`EntraIdClient`) y router de login, callback y logout (`OAuthEntraIDRouter`).
- `nexora.persistence`: concurrencia optimista opcional con `VersionedModel` (una columna `version`; `BaseRepository.update` lanza `ConflictError` cuando la `version` recibida está obsoleta o la fila cambió entretanto), y los campos opcionales de `DatabaseOptions` `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle` y `connect_timeout`, validados y pasados al motor.
- `nexora.cryptography`: el formato de token versionado de `Aes256GcmCipher`: `encrypt(secret, context)` vincula el token a un contexto (base64 del byte de versión `0x01`, el nonce y el texto cifrado, con el contexto como datos asociados de AES-GCM) y `decrypt(token, context)` solo lo abre con ese mismo contexto. Sin contexto el formato no cambia.
- `nexora.logging`: `FlatFileLoggerOptions.max_files` (por defecto `None`, conserva todos los ficheros) limita los ficheros rotados conservados: tras cada rotación se borran los de menor número que excedan el límite, nunca el fichero activo ni ficheros con otros nombres; y `BaseLoggerOptions.non_blocking` (por defecto `False`) hace que `ConsoleLogger` y `FlatFileLogger` construyan la línea en el hilo llamante y la escriban desde un hilo en segundo plano mediante una cola acotada (10 000 registros; si está llena, el registro se descarta mediante `handleError`), que se vacía con `flush` y `close`.
- Pipeline de CI (`.github/workflows/ci.yml`) que ejecuta black, ruff, mypy, import-linter, pip-audit, las pruebas unitarias con cobertura y las de integración en el entorno de pruebas Docker, y un análisis de gitleaks sobre todo el historial; más una configuración de pre-commit con el hook de gitleaks.
- Empaquetado: se distribuye el marcador `py.typed` para que los consumidores obtengan la información de tipos, los metadatos del paquete (autores, palabras clave, clasificadores, URLs) están completos, el requisito de setuptools está acotado y `nexora.__version__` expone la versión instalada.
- `nexora.persistence`, `nexora.configuration` y `nexora.oauth`: cada tabla y cada columna de los modelos tiene un comentario en la base de datos (las columnas base `id`, `created_at`, `updated_at` y `version`, las columnas de `settings` como en la guía de base de datos, las claves foráneas), y las columnas de datos personales de `sessions` (`ip_address`, `subject`, `user_name`, `user_email`) están marcadas como datos personales.

### Changed
- Imagen Docker de pruebas: las dependencias se instalan con las versiones exactas del nuevo `constraints.txt`, las imágenes base de Python y PostgreSQL se fijan por digest, pip se fija y las pruebas se ejecutan como el usuario sin privilegios `nexora`.
- `nexora.cache`: `InMemoryCache` mantiene una cota inferior de la caducidad más próxima y omite el recorrido de elementos caducados mientras ninguno pueda haber caducado, de modo que añadir a una caché llena de elementos vivos ya no recorre todos los elementos en cada llamada.
- Login con Entra ID de `nexora.oauth`: las claves de firma se guardan en caché con un único `BaseCache.set`, de modo que una escritura en caché fallida ya no elimina las claves guardadas anteriormente.
- `nexora.cryptography`: `BaseCipher.encrypt` y `decrypt` reciben un `context` opcional; las implementaciones de terceros deben aceptarlo. Los tokens ya producidos (formato sin versión, que también usa `oauth-http-proxy`) se siguen descifrando, ignorando el contexto.
- `nexora.configuration`: `get_secret` descifra con la clave normalizada como contexto, de modo que un secreto cifrado para una clave y copiado a otra se rechaza con `ConfigurationError`. Los secretos en el formato antiguo siguen funcionando pero quedan sin vincular hasta que se cifren de nuevo con su clave como contexto.
- `nexora.logging`: `BaseLogger` incorpora `flush` (espera a la cola cuando `non_blocking`) y `close` (la vacía); con los valores por defecto el comportamiento no cambia, pero los escritores `non_blocking` pueden perder registros en cola ante una caída abrupta.
- Trazas de log: los repositorios y el servicio de sesiones, las opciones de OAuth (`from_configuration`), `UserSession.of`, `ConfigurationBuilder.add_*`, `KeyNormalizer.normalize_segments`, `Convert.to_*` y `ActivityContext.parse` trazan ahora su flujo en DEBUG solo con identificadores; un bloqueo de refresco que no se obtiene y un valor por defecto de una opción se registran como WARNING. Nunca se registran tokens, cookies, hashes ni valores.
- Miembros de clase: `BaseCache`, `InMemoryCache`, `ConfigurationProvider`, `BaseLogger`, `FlatFileLogger`, `BaseRepository`, `SessionService`, `OAuthSessionMiddleware` y `OAuthEntraIDRouter` siguen el orden exigido por la guía de Python (métodos públicos primero y luego no públicos, alfabéticos). El orden, el docstring de `__init__.py` y el `__all__` ordenado se verifican ahora con tests de arquitectura. Sin cambio de comportamiento.

### Fixed
- `nexora.core`: `Convert` lanza solo `TypeCastError`, también para enteros por encima del rango de `float`, enteros de miles de dígitos y listas JSON muy anidadas; `to_float` y `to_decimal` rechazan `nan`, infinito y `sNaN`, y `to_integer` acepta solo texto formado por un signo opcional y dígitos ASCII.
- Login con Entra ID de `nexora.oauth`: la caché de claves de firma es solo una optimización; una escritura en caché que falla con `ConflictError` u `OverflowError` se registra y se usan las claves obtenidas, y un elemento en caché de otro tipo se trata como un fallo de caché, de modo que ningún fallo de la caché hace fallar un login.
- `nexora.persistence`: `BaseRepository.delete` traduce los errores de integridad a `ConflictError` y mantiene la sesión utilizable; `insert` y `update` lanzan `ConflictError` solo ante violaciones de unicidad (otras violaciones de integridad lanzan `ArgumentError`); `select_many` rechaza páginas superiores a `MAX_PAGE` (10000).
- Inicio de sesión de `nexora.oauth`: el login pendiente queda ligado al navegador que lo inició mediante una cookie `HttpOnly` de corta duración limitada a la ruta del callback; el callback rechaza con `INVALID_STATE` una petición que no lleva el valor correspondiente.
- `nexora.logging`: los caracteres de control, U+2028, U+2029 y los surrogates sueltos se escapan en el mensaje y el nombre del logger, y el traceback y la pila de un registro se escapan y se indentan, de modo que un registro siempre sigue siendo una única entrada lógica.
- `nexora.logging`: `FlatFileLogger` crea el directorio con modo `0o700` y el fichero con modo `0o600`, nunca sigue un enlace simbólico en la ruta del fichero y escribe como escapes con barra invertida los caracteres que no se pueden codificar en lugar de descartar el registro (`ConsoleLogger` hace lo mismo con las codificaciones estrechas del stream); si falla el listado del directorio, al arrancar se cierra el stream y se lanza `ConfigurationError`, y durante la rotación se notifica a `handleError` y se sigue usando el fichero actual.
- `nexora.configuration`: `ConfigurationBuilder.build` falla con `ConfigurationError` (con las claves, nunca los valores) cuando hay entradas cifradas y no hay cifrador; un fichero JSON secreto rechaza valores que no son texto; `get_secret` lanza `NotFoundError` solo para una clave ausente y `ConfigurationError` para una clave que no es secreta, la falta de cifrador o un fallo de descifrado.
- `nexora.oauth` sesiones y login con Entra ID: el callback rechaza (`INVALID_CLIENT`) un login cuya aplicación se deshabilitó entretanto; el email es solo la claim `email` y es informativo (nunca `preferred_username`); una vigencia del token fuera de rango (más de 24 horas, enorme o infinita) es un `IdentityProviderError`; `SessionOptions` rechaza un `activity_interval` mayor que la mitad de `idle_timeout`; `UserSession.access_token_expires_at` permite a la aplicación detectar un token de acceso caducado; los logins rechazados, las sesiones rechazadas, los logins y los logouts se registran en WARNING e INFO sin secretos.
- `nexora.configuration`: los ficheros JSON aceptan una marca de orden de bytes UTF-8 inicial y rechazan nombres de objeto duplicados y `NaN`/`Infinity`; `KeyNormalizer` rechaza los segmentos con caracteres distintos de letras ASCII, dígitos y `_` en lugar de descartarlos en silencio; un prefijo de variables de entorno solo coincide en un límite de nombre (`APP` carga `APP_X` pero no `APPDATA`).
- `nexora.configuration`: `DatabaseSource` lee la tabla de ajustes con una sola sentencia (`SettingsRepository.select_all`) en lugar de página a página, de modo que una inserción o borrado durante la construcción de la configuración ya no puede omitir un ajuste ni devolverlo dos veces.
- `nexora.diagnostics`: `ActivityContext.parse` descarta (deja en `None`) un `tracestate` que no sigue la gramática de W3C Trace Context (miembros `clave=valor` en ASCII imprimible, claves y valores válidos, como máximo 32 miembros) en lugar de propagarlo, de modo que los caracteres de control, CR/LF o texto no ASCII no puedan llegar a cabeceras salientes ni a logs.
- `nexora.oauth` sesiones: `SessionOptions` lanza `ConfigurationError` cuando el nombre de la cookie tiene el prefijo `__Host-` o `__Secure-` y `cookie_secure` es falso (los navegadores descartan esa cookie, lo que causaba un bucle de login silencioso); para desarrollo local con HTTP usar un nombre sin prefijo y `oauth:session:cookieSecure=false`.
- `nexora.logging`: `FlatFileLogger` sigue funcionando tras fallar la reapertura durante la rotación: el error va a `handleError`, el fichero se reabre con el siguiente registro hasta lograrlo (también con `non_blocking`) y, tras fallar el renombrado, el contador de tamaño se reinicia para no reintentar la rotación en cada registro.

[Unreleased]: https://github.com/josemaria-toro/nexora/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/josemaria-toro/nexora/releases/tag/v1.0.0
