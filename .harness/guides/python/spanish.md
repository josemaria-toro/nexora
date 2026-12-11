# Guía de desarrollo con Python

Esta guía define cómo se desarrollan en Python las aplicaciones de backend (APIs, servicios gRPC, workers, jobs, etc.): estructura, arquitectura, estilo, tecnologías y verificaciones de calidad.

> [English version](english.md)

## 1. Resumen

Python se utiliza para el desarrollo de aplicaciones de backend. Todo proyecto debe cumplir:

- **Estilo**: PEP 8 y formateo con `black`.
- **Arquitectura**: hexagonal (puertos y adaptadores), respetando los principios SOLID.
- **Asincronía**: todo el código de entrada/salida es asíncrono (`asyncio`).
- **Configuración**: se construye una sola vez en el arranque con el proveedor de configuración (`nexora.configuration`) a partir de variables de entorno, ficheros JSON y la base de datos.
- **Nombres expuestos a la red** (JSON, parámetros, formularios, rutas): siempre en `camelCase`.

### Tecnologías recomendadas

| Ámbito | Tecnología | Librería |
|---|---|---|
| Lenguaje | Python 3.12 o superior | — |
| API REST | FastAPI sobre uvicorn | `fastapi`, `uvicorn` |
| gRPC (si el proyecto lo requiere) | gRPC asíncrono | `grpcio`, `grpcio-tools` (`grpc.aio`) |
| Base de datos | PostgreSQL | `sqlalchemy[asyncio]`, `asyncpg` |
| Migraciones | Alembic | `alembic` |
| Mensajería | RabbitMQ | `aio-pika` |
| Cliente HTTP | HTTP asíncrono | `httpx` (`AsyncClient`) |
| Concurrencia | `asyncio` | biblioteca estándar |
| Configuración | Proveedor de configuración (entorno, JSON, base de datos) | `nexora.configuration` |
| Logging | `logging` | biblioteca estándar |
| Tests | pytest | `pytest`, `pytest-asyncio`, `pytest-cov` |
| Formato | black | `black` |
| Lint | ruff | `ruff` |
| Tipado estático | mypy | `mypy` |
| Reglas de arquitectura | import-linter | `import-linter` |
| Validación de tokens | JWT | `PyJWT` |
| Dependencias vulnerables | pip-audit | `pip-audit` |
| Secretos en el repositorio | gitleaks | `gitleaks` (herramienta externa) |

Reglas de oro:

1. Cada proyecto trabaja con **su propio entorno virtual**, nunca con el de usuario ni el del sistema.
2. El código se organiza en capas (`domain`, `application`, `infrastructure`) y **las dependencias solo apuntan hacia dentro**.
3. **Un fichero solo define un tipo.**
4. Las clases siguen un **orden fijo** de miembros (sección 7).
5. Todo el I/O es **asíncrono**; nada bloquea el bucle de eventos.
6. Todo lo que se expone a la red (JSON, parámetros de ruta y de consulta, formularios, rutas) usa **camelCase** y solo se mapean las propiedades coincidentes.
7. La configuración se lee **únicamente a través del proveedor de configuración** (`nexora.configuration`), una sola vez, en una clase `Settings` tipada.
8. Antes de integrar cualquier cambio deben pasar `black`, `ruff`, `mypy`, `import-linter`, `pytest`, `pip-audit` y `gitleaks`.
9. Todo el código fuente (identificadores, nombres de fichero, comentarios, docstrings, excepciones y errores, mensajes de log, tests, esquema de base de datos y mensajes de commit) se escribe **en inglés**.
10. Los métodos dejan **trazas de logging** con distintas severidades (sección 10.7) y las clases, propiedades y métodos públicos están **documentados en inglés** (sección 6).
11. La capa de aplicación se organiza en **comandos y consultas** (sección 4), los repositorios de infraestructura heredan de una **clase base** común (sección 10.4) y la información compartida entre DTOs, modelos y entidades se reutiliza mediante **clases base o composición** (sección 4).
12. **Seguridad**: autenticación delegada en un proveedor de identidad, autorización con RBAC y comprobación de propiedad del objeto en la capa de aplicación, secretos cifrados en ficheros JSON o en la tabla `settings` y leídos con `get_secret` (nunca en variables de entorno en claro) y entradas validadas (sección 10.8).

## 2. Entorno virtual y dependencias

- Cada proyecto tiene su entorno virtual en `.venv/`, en la raíz del repositorio. No se usan entornos a nivel de usuario ni de sistema, ni se instalan paquetes globalmente.
- `.venv/` **no se versiona** (se incluye en `.gitignore`).
- La versión de Python se declara en `pyproject.toml` (`requires-python`).
- Las dependencias y la configuración de las herramientas se declaran en `pyproject.toml`: dependencias de ejecución en `[project] dependencies` y las de desarrollo (black, ruff, mypy, import-linter, pytest, pytest-cov, pip-audit…) en `[project.optional-dependencies] dev`. Las versiones se acotan para que la instalación sea reproducible.

Creación y uso del entorno:

```bash
python3 -m venv .venv
source .venv/bin/activate                 # o invocar directamente .venv/bin/<herramienta>
python -m pip install -e ".[dev]"
```

Todas las herramientas (`black`, `ruff`, `mypy`, `pytest`, `alembic`, `uvicorn`…) se ejecutan desde el entorno del proyecto, tanto en local como en CI.

Configuración base de las herramientas (`pyproject.toml`):

```toml
[tool.black]
line-length = 88
target-version = ["py312"]

[tool.ruff]
line-length = 88
target-version = "py312"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "N", "D", "UP", "B", "SIM", "ASYNC", "ANN", "TID", "G", "RUF", "S"]
ignore = ["D100", "D105", "D107"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.per-file-ignores]
"infrastructure/inbound/api/**/routers/*.py" = ["N803"]  # path parameters in camelCase
"migrations/**" = ["D"]
"tests/**" = ["D", "S101"]

[tool.mypy]
strict = true
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "--cov --cov-report=term-missing -m 'not integration and not e2e'"
markers = [
    "integration: tests against real external services (PostgreSQL, RabbitMQ)",
    "e2e: end-to-end tests against the complete running application",
]

[tool.coverage.run]
source = ["domain", "application", "infrastructure"]
branch = true

[tool.coverage.report]
fail_under = 80
skip_empty = true
```

`ruff` se usa solo como **linter** (incluida la ordenación de imports, regla `I`); el **formateo** lo hace `black`.

## 3. Estructura del proyecto

Los directorios de las capas están **en la raíz del proyecto** (no hay directorio `src/`):

```
<project>/
├── .venv/                            # entorno virtual (no versionado)
├── domain/                           # capa de dominio
│   ├── __init__.py
│   ├── exceptions/
│   │   ├── __init__.py
│   │   ├── entity_not_found_error.py
│   │   ├── invalid_order_state_error.py
│   │   └── order_not_found_error.py
│   └── model/
│       ├── __init__.py
│       ├── entity.py                 # class Entity (base)
│       ├── order.py                  # class Order
│       ├── order_item.py             # class OrderItem
│       └── order_status.py           # enum OrderStatus
├── application/                      # capa de aplicación
│   ├── __init__.py
│   ├── commands/
│   │   ├── __init__.py
│   │   └── create_order_command.py
│   ├── ports/
│   │   ├── __init__.py
│   │   ├── event_publisher.py
│   │   ├── orders_repository.py
│   │   ├── repository.py             # puerto genérico (base)
│   │   └── unit_of_work.py
│   ├── queries/
│   │   ├── __init__.py
│   │   └── get_order_query.py
│   ├── results/
│   │   ├── __init__.py
│   │   └── order_result.py
│   └── use_cases/
│       ├── __init__.py
│       ├── create_order.py
│       └── get_order.py
├── infrastructure/                   # capa de infraestructura (adaptadores)
│   ├── __init__.py
│   ├── bootstrap/                    # raíz de composición y puntos de entrada
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py
│   ├── inbound/                      # adaptadores de entrada
│   │   ├── api/                      # FastAPI (main.py, v1/routers/, v1/schemas/)
│   │   ├── grpc_services/
│   │   ├── jobs/
│   │   └── workers/
│   ├── outbound/                     # adaptadores de salida
│   │   ├── http_clients/
│   │   ├── messaging/
│   │   └── persistence/              # models/, mappers/, repositories/
│   └── serialization/
│       ├── __init__.py
│       └── camel_model.py
├── migrations/                       # Alembic
├── tests/
│   ├── __init__.py
│   ├── application/
│   ├── architecture/
│   ├── domain/
│   ├── e2e/
│   ├── fakes/
│   ├── infrastructure/
│   └── integration/
├── docs/
├── alembic.ini
├── pyproject.toml
└── README.md
```

Reglas:

- **Nombres de fichero**: `snake_case` y coincidentes con el tipo que contienen (`OrdersRepository` → `orders_repository.py`).
- **Repositorios en plural, modelos en singular**: un repositorio se nombra con el plural de lo que guarda (`OrdersRepository`, su puerto, y `SqlOrdersRepository`, su implementación, en `orders_repository.py` y `sql_orders_repository.py`), y un modelo ORM con el singular (`OrderModel`, `Customer`). La tabla es plural (`orders`), como el repositorio, y el modelo que mapea una fila es singular. Las clases base genéricas (`Repository`, `SqlRepository`) quedan exentas.
- **Nombres de paquete**: `snake_case`, en minúscula. No deben coincidir con módulos de la biblioteca estándar ni con librerías usadas (`http`, `grpc`, `logging`, `queue`…); por eso se usan `http_clients` y `grpc_services`.
- Todo directorio de código y de tests es un paquete con `__init__.py` (no se usan paquetes de espacio de nombres).
- Los ficheros que contienen solo funciones o datos (por ejemplo, `main.py` con `create_app()`, un `router` de FastAPI o una migración) no definen tipos y no están afectados por la regla de un tipo por fichero.

### Ficheros `__init__.py`

Los `__init__.py` deben estar siempre correctamente cumplimentados:

1. **Docstring** de módulo que describe el contenido del paquete.
2. Un paquete que **define tipos** los reexporta con imports explícitos y los lista en `__all__`, ordenado alfabéticamente.
3. Un paquete que solo agrupa subpaquetes lleva únicamente el docstring.
4. **Sin lógica ni efectos secundarios**, y sin imports con comodín (`from x import *`).
5. Los imports son **absolutos** (los relativos están prohibidos por `ruff`).

```python
"""Domain model: entities and value objects of the orders domain."""

from domain.model.order import Order
from domain.model.order_item import OrderItem
from domain.model.order_status import OrderStatus

__all__ = ["Order", "OrderItem", "OrderStatus"]
```

Para evitar importaciones circulares:

- **Desde otro paquete** se importa del paquete: `from domain.model import Order`.
- **Dentro del mismo paquete** se importa del módulo concreto: `from domain.model.order_status import OrderStatus`.

## 4. Arquitectura hexagonal

El núcleo de la aplicación (dominio y casos de uso) no conoce los detalles técnicos (HTTP, base de datos, mensajería). Se comunica con el exterior a través de **puertos** y los **adaptadores** los implementan.

```mermaid
flowchart LR
    subgraph infrastructure
        inbound["Inbound adapters: api, grpc, workers, jobs"]
        outbound["Outbound adapters: persistence, messaging, http"]
    end
    subgraph application
        usecases[Use cases]
        ports[Outbound ports]
    end
    subgraph domain
        model[Entities and value objects]
    end
    inbound --> usecases
    usecases --> model
    usecases --> ports
    outbound -. implements .-> ports
```

### Capas

| Capa | Contiene | Puede depender de | No puede usar |
|---|---|---|---|
| `domain` | Entidades, objetos de valor, servicios de dominio y excepciones de dominio. Código **síncrono y puro**, sin acceso a recursos externos | Nada (solo biblioteca estándar, incluido `logging`) | Frameworks, drivers, `asyncio` |
| `application` | Casos de uso, puertos (interfaces) y objetos de comando/consulta/resultado | `domain` | FastAPI, SQLAlchemy, aio-pika, httpx, gRPC, Pydantic… |
| `infrastructure` | Adaptadores de entrada y de salida, configuración, serialización y raíz de composición | `application`, `domain` | — |

Regla de dependencia: **`infrastructure` → `application` → `domain`**. Nunca en sentido contrario.

### Puertos y adaptadores

- Los **puertos de salida** (repositorios, publicadores de eventos, pasarelas externas, unidad de trabajo) se definen en `application/ports` como clases abstractas (`abc.ABC`). Los repositorios extienden un puerto genérico `Repository` con las operaciones comunes y añaden las consultas propias de cada agregado.
- Los **adaptadores de salida** (`infrastructure/outbound`) los implementan: SQLAlchemy para persistencia, aio-pika para mensajería, httpx para servicios externos.
- Los **adaptadores de entrada** (`infrastructure/inbound`) —API REST, gRPC, workers que consumen mensajes, jobs— traducen la petición externa a un comando y **invocan un caso de uso**. No contienen lógica de negocio.
- Un **caso de uso** es una clase con una única responsabilidad y un método público `execute`, que recibe un **comando** o una **consulta** (ver «Comandos y consultas»). Recibe sus dependencias (puertos) por constructor.
- Los objetos de **dominio no se exponen** al exterior: los adaptadores usan sus propios objetos de transferencia (schemas, modelos ORM, mensajes) y los convierten mediante mapeadores explícitos.
- Los **modelos ORM** de SQLAlchemy son distintos de las entidades de dominio.
- La **raíz de composición** (`infrastructure/bootstrap`) es el único lugar donde se instancian los adaptadores y se inyectan en los casos de uso. Cada ejecutable (API, worker, job) tiene su punto de entrada allí.

Ejemplo de puerto genérico, puerto del agregado y caso de uso (el adaptador se muestra en la sección 10.4):

```python
# application/ports/repository.py
from abc import ABC, abstractmethod
from uuid import UUID

from domain.model import Entity


class Repository[TEntity: Entity](ABC):
    """Generic persistence port with the operations common to all entities."""

    @abstractmethod
    async def add(self, entity: TEntity) -> None:
        """Insert a new entity.

        Args:
            entity: The entity to insert.
        """

    @abstractmethod
    async def delete(self, entity_id: UUID) -> None:
        """Delete an entity.

        Args:
            entity_id: The identifier of the entity to delete.
        """

    @abstractmethod
    async def get(self, entity_id: UUID) -> TEntity | None:
        """Find an entity by its identifier.

        Args:
            entity_id: The entity identifier.

        Returns:
            The entity, or ``None`` if it does not exist.
        """

    @abstractmethod
    async def list_all(self) -> list[TEntity]:
        """List all the entities.

        Returns:
            The stored entities.
        """

    @abstractmethod
    async def update(self, entity: TEntity) -> None:
        """Update an existing entity.

        Args:
            entity: The entity with its new state.
        """
```

```python
# application/ports/orders_repository.py
from abc import ABC, abstractmethod
from uuid import UUID

from application.ports.repository import Repository
from domain.model import Order


class OrdersRepository(Repository[Order], ABC):
    """Persistence port for orders."""

    @abstractmethod
    async def find_by_customer(self, customer_id: UUID) -> list[Order]:
        """Find the orders placed by a customer.

        Args:
            customer_id: The customer identifier.

        Returns:
            The orders of the customer.
        """
```

```python
# application/use_cases/get_order.py
import logging

from application.ports import OrdersRepository
from application.queries import GetOrderQuery
from application.results import OrderResult
from domain.exceptions import OrderNotFoundError

logger = logging.getLogger(__name__)


class GetOrder:
    """Use case: retrieve an order by its identifier.

    Args:
        orders: The order repository.
    """

    def __init__(self, orders: OrdersRepository) -> None:
        self._orders = orders

    async def execute(self, query: GetOrderQuery) -> OrderResult:
        """Retrieve an order.

        Args:
            query: The query with the order identifier.

        Returns:
            The requested order.

        Raises:
            OrderNotFoundError: If no order exists with that identifier.
        """
        logger.debug("Executing query: orderId=%s", query.order_id)
        order = await self._orders.get(query.order_id)
        if order is None:
            logger.warning("Order not found: id=%s", query.order_id)
            raise OrderNotFoundError(query.order_id)
        logger.debug("Order retrieved: id=%s status=%s", order.id, order.status)
        return OrderResult.from_order(order)
```

Los métodos que sobrescriben un puerto (`@override`) no repiten el docstring: el contrato se documenta una vez, en el puerto.

### Comandos y consultas

Se recomienda organizar la capa de aplicación en **comandos** y **consultas** (separación comando-consulta):

| | Comando | Consulta |
|---|---|---|
| Intención | Cambiar el estado del sistema | Leer información |
| Nombre | Verbo en imperativo + `Command` (`CreateOrderCommand`) | `Get`/`List`/`Find` + `Query` (`GetOrderQuery`) |
| Contiene | Los datos necesarios para la operación | Criterios de búsqueda, filtros y paginación |
| Lo ejecuta | Un caso de uso: `CreateOrder.execute(command)` | Un caso de uso: `GetOrder.execute(query)` |
| Resultado | Nada, o como mucho el identificador del recurso afectado | Un objeto de resultado (`OrderResult`), no la entidad de dominio |
| Efectos | Puede modificar el estado, publicar eventos y delimitar la transacción | **No modifica el estado** ni publica eventos |

Reglas:

- Cada comando y cada consulta tiene **un único caso de uso** que lo ejecuta.
- Son objetos **inmutables y sin lógica** (`@dataclass(frozen=True)`), definidos en `application/commands` y `application/queries`; los resultados, en `application/results`.
- Los adaptadores de entrada construyen el comando o la consulta a partir de la petición externa (schema → comando) y convierten el resultado en la respuesta (resultado → schema).
- La validación sintáctica de la entrada se hace en el adaptador (schemas); las reglas de negocio, en el dominio y el caso de uso.
- Opcionalmente, las consultas pueden apoyarse en puertos de lectura propios (por ejemplo, `OrderReader`), separados de los repositorios de escritura, e incluso en modelos de lectura optimizados.

```python
# application/commands/create_order_command.py
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class CreateOrderCommand:
    """Command: create a new order.

    Attributes:
        customer_id: The identifier of the customer who places the order.
        notes: Optional free-text notes.
    """

    customer_id: UUID
    notes: str | None = None
```

```python
# application/queries/get_order_query.py
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class GetOrderQuery:
    """Query: retrieve an order by its identifier.

    Attributes:
        order_id: The order identifier.
    """

    order_id: UUID
```

### Clases base y composición

Para compartir información o comportamiento entre DTOs, modelos y entidades se recomienda usar **clases base** o **composición**, según el caso:

| | Clase base (herencia) | Composición |
|---|---|---|
| Cuándo | Relación **«es un»**: los tipos comparten estructura o comportamiento y son intercambiables (LSP) | Relación **«tiene un»**, o se comparte solo un subconjunto de datos o comportamiento |
| Ejemplos | `Entity` (identificador e igualdad), `Base` del ORM, `CamelModel` (JSON), `OrderBase` (campos comunes de schemas), `SqlRepository` | Un objeto de valor `Address` o `Money` como atributo, un `Pagination` dentro de una consulta, colaboradores inyectados (estrategias) |

Reglas:

- Jerarquías **poco profundas** (como máximo 2-3 niveles) y bases con **una única razón de ser**: no se crean bases «cajón de sastre» con campos sin relación entre sí.
- Si solo se quiere **reutilizar código** y no existe una relación «es un», se usa composición.
- Las subclases son **sustituibles** por su base sin cambiar el comportamiento esperado (LSP).
- Las clases base respetan las reglas de ficheros: **un tipo por fichero**, en el paquete de su capa. Una base de una capa no se usa en otra (la `Entity` del dominio no es el `Base` del ORM).
- Los campos de una clase mantienen su orden de declaración; los miembros heredados no se reordenan.

```python
# domain/model/entity.py
from uuid import UUID


class Entity:
    """Base class for domain entities, identified by their ``id``.

    Args:
        entity_id: The entity identifier.
    """

    def __init__(self, entity_id: UUID) -> None:
        self._id = entity_id

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Entity):
            return NotImplemented
        return type(self) is type(other) and self._id == other.id

    def __hash__(self) -> int:
        return hash((type(self), self._id))

    @property
    def id(self) -> UUID:
        """The entity identifier."""
        return self._id
```

```python
# Schemas: base class for the fields shared by request and response
class OrderBase(CamelModel):
    customer_id: UUID
    notes: str | None = None


class CreateOrderRequest(OrderBase):
    pass


class OrderResponse(OrderBase):
    id: UUID
    status: str


# Schemas: composition, an Address is part of a CustomerResponse
class Address(CamelModel):
    city: str
    postal_code: str
    street: str


class CustomerResponse(CamelModel):
    address: Address
    id: UUID
```

(En el proyecto cada schema va en su propio fichero; se agrupan aquí solo para el ejemplo.)

### Verificación con import-linter

Las reglas de dependencia se comprueban automáticamente con `import-linter`:

```toml
[tool.importlinter]
root_packages = ["domain", "application", "infrastructure"]
include_external_packages = true

[[tool.importlinter.contracts]]
name = "Hexagonal layers"
type = "layers"
layers = ["infrastructure", "application", "domain"]

[[tool.importlinter.contracts]]
name = "Domain and application do not depend on frameworks"
type = "forbidden"
source_modules = ["domain", "application"]
forbidden_modules = [
    "alembic",
    "aio_pika",
    "fastapi",
    "grpc",
    "httpx",
    "pydantic",
    "sqlalchemy",
    "uvicorn",
]

[[tool.importlinter.contracts]]
name = "Inbound and outbound adapters are independent"
type = "independence"
modules = ["infrastructure.inbound", "infrastructure.outbound"]
```

## 5. Principios SOLID

| Principio | Cómo se aplica |
|---|---|
| **S** — Responsabilidad única | Una clase, una responsabilidad. Un fichero define un único tipo. Un caso de uso resuelve una única operación. |
| **O** — Abierto/cerrado | Se añade comportamiento nuevo con nuevas implementaciones de un puerto (otro adaptador, otra estrategia), no modificando el código que ya funciona. |
| **L** — Sustitución de Liskov | Todo adaptador cumple el contrato de su puerto: mismos tipos, mismas excepciones y mismas precondiciones. Se puede cambiar un adaptador (por ejemplo, SQL por uno en memoria en los tests) sin que el llamante lo note. |
| **I** — Segregación de interfaces | Los puertos son pequeños y específicos (`OrdersRepository`, `EventPublisher`), no interfaces genéricas con métodos que el cliente no usa. |
| **D** — Inversión de dependencias | Los casos de uso dependen de puertos (abstracciones), no de adaptadores concretos. Las dependencias se inyectan por constructor; no hay estado global, singletons ni localizadores de servicios. |

## 6. Estilo y calidad de código

- **PEP 8** y **formato `black`** (88 columnas). El formato no se discute en las revisiones: lo decide `black`.
- **Nombres** (PEP 8): `snake_case` para módulos, funciones, métodos y variables; `PascalCase` para tipos; `UPPER_SNAKE_CASE` para constantes. Sufijo `Error` para excepciones.
- **Tipado**: anotaciones de tipo obligatorias en todas las funciones y métodos, comprobadas con `mypy` en modo estricto. Se usa la sintaxis moderna (`X | None`, `list[str]`).
- **Documentación**: los tipos, propiedades y métodos públicos se documentan en inglés (ver «Documentación del código»).
- **Trazas**: los métodos dejan trazas de logging con distintas severidades (sección 10.7).
- **Imports** absolutos, ordenados por `ruff` (biblioteca estándar, terceros, proyecto).
- **Inmutabilidad**: los objetos de valor y los comandos son inmutables (`@dataclass(frozen=True)`).
- **Excepciones**: las de dominio heredan de una excepción base del proyecto; no se usan `except:` desnudos ni se silencian errores.
- No se usa `print`: se usa `logging`.
- **Código generado** (por ejemplo, `*_pb2.py` de gRPC) no se edita a mano y se excluye de `black`, `ruff`, `mypy` e `import-linter`.

### Idioma del código

Todo lo que forma parte del código fuente se escribe **en inglés**:

- **Identificadores y ficheros**: nombres de módulos, clases, funciones, métodos, variables, constantes, directorios y ficheros.
- **Comentarios y docstrings**.
- **Excepciones y errores**: los mensajes de las excepciones (de dominio, de aplicación y de infraestructura), de los errores de validación y de las respuestas de error de la API (`detail`).
- **Mensajes de log** (sección 10.7).
- **Tests**: nombres de los tests (`test_cancels_pending_order`), datos de prueba y comentarios.
- **Base de datos y mensajería**: nombres de tablas, columnas, índices y restricciones, mensajes de las migraciones de Alembic, y nombres de colas, intercambios y claves de enrutado.
- **Configuración**: nombres de variables de entorno y claves de configuración.

El backend no genera textos para el usuario final: las respuestas de error llevan mensajes técnicos en inglés y el cliente (por ejemplo, un frontend) es quien muestra al usuario el texto en su idioma.

### Documentación del código

- Todas las **clases, propiedades y métodos públicos** (y las funciones públicas) llevan docstring **en inglés** (PEP 257), con el estilo **Google**.
- **Clases**: describen su responsabilidad; los argumentos del constructor se documentan en el docstring de la clase (`Args:`). `__init__` y el resto de métodos especiales no llevan docstring propio.
- **Propiedades**: una línea de descripción en el `getter`.
- **Métodos y funciones públicos**: línea de resumen en imperativo (*"Add an item to the order."*) y, cuando proceda, las secciones `Args:`, `Returns:` y `Raises:`.
- Los métodos que sobrescriben un puerto o una clase base (`@override`) heredan su documentación.
- Los miembros no públicos (`_x`) se documentan solo si su lógica no es evidente.
- Los docstrings se mantienen **actualizados** con el código: un cambio de comportamiento o de firma actualiza su documentación en el mismo PR.
- `ruff` lo comprueba con las reglas `D` (convención Google).

## 7. Ficheros y clases

### Un fichero, un tipo

Un fichero solo puede contener la **definición de un tipo**: una clase, una enumeración, una clase abstracta, un `Protocol`, un `TypedDict`, un `NewType`, una excepción, etc.

- El nombre del fichero es el nombre del tipo en `snake_case`.
- Las **excepciones** también son tipos: una excepción por fichero.
- Los ficheros que solo contienen funciones o constantes no definen tipos y pueden agrupar varias.
- Un tipo auxiliar privado que solo tiene sentido dentro de otro tipo **también va en su propio fichero**.
- No hay herramienta en la pila recomendada que compruebe esta regla: se revisa en el PR y se recomienda un **test de arquitectura** (`tests/architecture`) que recorra los ficheros con `ast` y falle si alguno define más de un tipo.

### Orden de los miembros de una clase

Los miembros de una clase se organizan siempre así:

1. **Atributos de clase y constantes** (y, en `dataclass` y modelos Pydantic, los campos, que mantienen su orden de declaración).
2. **`__init__`** y, a continuación, el resto de **métodos especiales** (`__eq__`, `__hash__`, `__repr__`…), estos últimos en orden alfabético.
3. **Propiedades** (`@property`, con su `setter` justo después del `getter`).
4. **Métodos** (de instancia, `@classmethod` y `@staticmethod`).

Dentro de las propiedades y dentro de los métodos:

- Orden **alfabético** por nombre.
- Primero los **públicos** y después **el resto** (protegidos `_x` y privados `__x`), también en orden alfabético. Para ordenar se ignoran los guiones bajos iniciales.

```python
import logging
from uuid import UUID

from domain.exceptions import InvalidOrderStateError
from domain.model.entity import Entity
from domain.model.order_item import OrderItem
from domain.model.order_status import OrderStatus

logger = logging.getLogger(__name__)


class Order(Entity):
    """An order placed by a customer.

    Args:
        order_id: The order identifier.
        customer_id: The identifier of the customer who places the order.
    """

    def __init__(self, order_id: UUID, customer_id: UUID) -> None:
        super().__init__(order_id)
        self._customer_id = customer_id
        self._items: list[OrderItem] = []
        self._status = OrderStatus.PENDING

    def __repr__(self) -> str:
        return f"Order(id={self.id}, status={self._status})"

    @property
    def customer_id(self) -> UUID:
        """The identifier of the customer who placed the order."""
        return self._customer_id

    @property
    def status(self) -> OrderStatus:
        """The current status of the order."""
        return self._status

    def add_item(self, item: OrderItem) -> None:
        """Add an item to the order.

        Args:
            item: The item to add.

        Raises:
            InvalidOrderStateError: If the order is no longer pending.
        """
        logger.debug("Adding item to order: id=%s sku=%s", self.id, item.sku)
        self._ensure_pending()
        self._items.append(item)
        logger.info("Item added to order: id=%s sku=%s", self.id, item.sku)

    def cancel(self) -> None:
        """Cancel the order.

        Raises:
            InvalidOrderStateError: If the order is no longer pending.
        """
        logger.debug("Cancelling order: id=%s status=%s", self.id, self._status)
        self._ensure_pending()
        self._status = OrderStatus.CANCELLED
        logger.info("Order cancelled: id=%s", self.id)

    def total_cents(self) -> int:
        """Calculate the order total.

        Returns:
            The sum of the item totals, in cents.
        """
        total = sum(item.total_cents() for item in self._items)
        logger.debug("Order total calculated: id=%s total=%s", self.id, total)
        return total

    def _ensure_pending(self) -> None:
        if self._status is not OrderStatus.PENDING:
            logger.warning(
                "Business rule violated (order must be pending): id=%s status=%s",
                self.id,
                self._status,
            )
            raise InvalidOrderStateError(self.id, self._status)
```

Esta regla tampoco la comprueba `ruff`: se revisa en el PR y puede incluirse en el test de arquitectura.

## 8. Nombres expuestos a la red: camelCase

Todo lo que la aplicación **expone a la red** usa `camelCase`:

| Elemento | Ejemplo |
|---|---|
| Cuerpos JSON de peticiones y respuestas (incluidos los errores) | `{"customerId": "…"}` |
| Mensajes de RabbitMQ y llamadas a servicios externos en JSON | `{"orderId": "…"}` |
| Parámetros de ruta | `/api/v1/orders/{orderId}` |
| Parámetros de consulta (*query string*) | `?customerId=…&pageSize=20` |
| Campos de formularios (`application/x-www-form-urlencoded`, `multipart/form-data`) | `userName` |
| Nombres de recursos en la ruta | `/api/v1/orderItems` |
| Cabeceras HTTP personalizadas (las cabeceras estándar mantienen su nombre) | `correlationId` |

Reglas:

- El formato admitido es **`camelCase`** (`customerId`, no `customer_id`). No se aceptan ni se emiten otros formatos.
- Los identificadores en el código siguen PEP 8 (`snake_case`): la conversión se hace en los adaptadores mediante alias, nunca renombrando el código.
- Solo se **mapean las propiedades coincidentes**: al deserializar, las claves, parámetros o campos que no se corresponden con una propiedad del objeto destino se **ignoran**, y al serializar solo se emiten las propiedades declaradas en el schema. No se vuelcan `__dict__` ni se asignan atributos de forma dinámica.
- La serialización y el mapeo se realizan **solo en los adaptadores** (`infrastructure`), con schemas propios. Las entidades de dominio no se serializan directamente.

Todos los schemas (JSON, parámetros de consulta y formularios) heredan de una base común:

```python
# infrastructure/serialization/camel_model.py
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, extra="ignore")
```

```python
# infrastructure/inbound/api/v1/schemas/create_order_request.py
from uuid import UUID

from infrastructure.serialization import CamelModel


class CreateOrderRequest(CamelModel):
    customer_id: UUID
    notes: str | None = None
```

Con esta configuración, `{"customerId": "…", "unknown": 1}` se carga ignorando `unknown`, mientras que `{"customer_id": "…"}` se rechaza (no se admite `populate_by_name`). Para serializar se usa `by_alias=True` (`model_dump(by_alias=True)`, `model_dump_json(by_alias=True)`); FastAPI lo hace por defecto en las respuestas. No se usa `extra="allow"`.

### Parámetros de ruta, de consulta y formularios

- **Parámetros de ruta**: FastAPI no admite alias en ellos, así que el nombre del parámetro de la función coincide con el de la ruta y va en `camelCase` (`{orderId}` → `orderId: UUID`). `ruff` tiene desactivada la regla `N803` en los routers para permitirlo.
- **Parámetros de consulta**: se agrupan en un modelo que hereda de `CamelModel` y se recibe con `Annotated[Params, Query()]`; un parámetro suelto puede declararse con `Query(alias="pageSize")`.
- **Formularios**: se agrupan en un modelo que hereda de `CamelModel` y se recibe con `Annotated[Form, Form()]`.
- **Cabeceras personalizadas**: se declaran con un alias en `camelCase` (`Header(alias="correlationId")`).

```python
# infrastructure/inbound/api/v1/schemas/list_orders_params.py
from uuid import UUID

from infrastructure.serialization import CamelModel


class ListOrdersParams(CamelModel):
    """Query parameters of the list orders endpoint (``customerId``, ``pageSize``)."""

    customer_id: UUID | None = None
    page_size: int = 20
```

## 9. Configuración

La configuración se lee **únicamente a través del proveedor de configuración** (`nexora.configuration`).

- **Fuentes**, combinadas con una precedencia fija (**variables de entorno < ficheros JSON < base de datos**, sea cual sea el orden de las llamadas): variables de entorno con un prefijo del proyecto (`ORDERS_`), ficheros JSON (opcionales u obligatorios) y la tabla `settings` (ver la guía de base de datos).
- Las **claves** tienen la forma `<sección>:<clave>` en `camelCase`. En las variables de entorno `__` separa secciones y `_` separa palabras: `ORDERS_SESSION__IDLE_TIME` es `session:idleTime`.
- **Tipos**: `get_value(clave, tipo)` convierte a `str`, `int`, `float`, `bool`, `Decimal`, `Enum` o listas de ellos; una clave inexistente lanza `ConfigurationNotFoundError` y un valor inválido `ConfigurationTypeError`.
- Los **secretos** se guardan **cifrados** (AES-256-GCM) en ficheros JSON o en la tabla `settings` (`is_secret`) y se leen con `get_secret`. Las variables de entorno no llevan secretos, con una **excepción de arranque**: la clave maestra `CONFIG_SECRET_KEY` y la cadena de conexión de la base de datos de configuración, que inyecta el gestor de secretos o el entorno.
- La clase `Settings` (`infrastructure/config`) es **tipada e inmutable**, y se construye **una sola vez** en el arranque (raíz de composición) con `await ConfigurationBuilder()...build()`, leyendo cada valor con `get_value` o `get_secret`. Se inyecta donde se necesita; **ningún otro código lee `os.environ` ni las fuentes**.
- La validación es **estricta y falla rápido**: un `ConfigurationError` al construir, o una clave ausente o inválida al crear `Settings`, impide que la aplicación arranque.
- Los valores secretos nunca se registran en logs ni se versionan. Un fichero `.env` puede usarse solo en desarrollo local; **no se versiona**. Se versiona un `.env.example` sin valores reales.
- Todos los ajustes se documentan (clave, fuente, descripción, tipo, valor por defecto y si son obligatorios) en la documentación del proyecto.

```python
# infrastructure/config/settings.py
from dataclasses import dataclass

from nexora.configuration import ConfigurationBuilder


@dataclass(frozen=True)
class Settings:
    log_level: str
    swagger_enabled: bool
    database_password: str


async def load_settings() -> Settings:
    provider = await (
        ConfigurationBuilder()
        .add_environment_variables("ORDERS_")
        .add_json_file("settings.json", is_optional=True, is_secret=True)
        .build()
    )
    return Settings(
        log_level=provider.get_value("logLevel"),
        swagger_enabled=provider.get_value("swagger:enabled", bool),
        database_password=provider.get_secret("database:password"),
    )
```

## 10. Tecnologías

### 10.1 asyncio

- Todo el **I/O es asíncrono**: base de datos (`asyncpg` vía SQLAlchemy), RabbitMQ (`aio-pika`), HTTP (`httpx.AsyncClient`) y gRPC (`grpc.aio`). Los endpoints de la API, los casos de uso y los puertos de salida son `async`.
- No se bloquea el bucle de eventos: nada de `time.sleep`, `requests` ni drivers síncronos. Si es inevitable ejecutar código bloqueante o intensivo en CPU, se usa `asyncio.to_thread`.
- La concurrencia estructurada se hace con `asyncio.TaskGroup`; las esperas llevan **timeout** (`asyncio.timeout`).
- No se captura `asyncio.CancelledError` sin volver a lanzarla. Las tareas lanzadas en segundo plano se guardan para no perderlas.
- Cada ejecutable arranca con `asyncio.run` (o uvicorn en la API) y se **cierra de forma ordenada** al recibir `SIGTERM`: termina lo que está en curso y libera las conexiones.

### 10.2 FastAPI y uvicorn

- Los **routers** viven en `infrastructure/inbound/api/v<version>/routers` (uno por recurso) y los **schemas** de petición/respuesta en `infrastructure/inbound/api/v<version>/schemas`, heredando de `CamelModel`. Cada versión de la API es un paquete (`v1`, `v2`…).
- **Rutas**: todos los endpoints de la API siguen el patrón **`/api/v<version>/<path>`**, donde `<version>` es el número mayor de la versión (`v1`, `v2`…) y `<path>` identifica el recurso. Por ejemplo: `/api/v1/orders` y `/api/v1/orders/{orderId}`. El prefijo se declara en el router de cada recurso. Los nombres de recursos, parámetros de ruta, de consulta y de formulario van en `camelCase` (sección 8).
- **Versionado**: un cambio incompatible en el contrato (campos eliminados o renombrados, cambios de tipo o de comportamiento) se publica en una **nueva versión**; los cambios compatibles (nuevos campos o endpoints opcionales) se añaden a la versión vigente. Las versiones anteriores se mantienen mientras haya consumidores y se retiran con aviso previo.
- Los **endpoints técnicos** también siguen el patrón y se publican bajo la versión vigente de la API: el de salud (`/api/v1/health`) y el portal Swagger (`/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`). Al publicarse una nueva versión, pasan a la nueva versión vigente.
- Los endpoints son **siempre asíncronos** (`async def`): no se definen endpoints con `def` síncrono, que FastAPI ejecutaría en un pool de hilos fuera del modelo asíncrono de la aplicación. Se limitan a: validar la entrada, invocar un caso de uso y construir la respuesta. Los casos de uso se obtienen con `Depends` (también `async def`), resueltos desde la raíz de composición.
- La aplicación se crea con una función fábrica (`create_app(settings)`); los recursos compartidos (pool de conexiones, cliente HTTP, canal de RabbitMQ) se abren y cierran en el `lifespan`.
- Las excepciones de dominio y de aplicación se traducen a respuestas HTTP en manejadores de excepciones centralizados.
- Se expone un endpoint de salud (`/api/v1/health`).
- **Portal Swagger**: en los **entornos previos a producción** (desarrollo, pruebas, preproducción…) se recomienda tener disponible el portal Swagger UI (`/api/v1/docs`) junto con la especificación OpenAPI (`/api/v1/openapi.json`); opcionalmente, ReDoc (`/api/v1/redoc`).
- La disponibilidad del portal se controla con una **clave de configuración** (`swagger:enabled`, ver sección 9), que por defecto está desactivada: se activa en los entornos previos a producción y en producción permanece desactivada, salvo decisión expresa del proyecto.
- Para que el portal sea útil, cada endpoint declara su `summary`, sus etiquetas (`tags`), el `response_model` y los códigos de estado y errores posibles (`responses`), con schemas que describen sus campos. La URL del portal en cada entorno se documenta en la documentación del proyecto.

```python
# infrastructure/inbound/api/v1/routers/orders_router.py
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from infrastructure.inbound.api.v1.schemas import ListOrdersParams, OrderResponse

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.get("", response_model=list[OrderResponse], summary="List orders")
async def list_orders(
    params: Annotated[ListOrdersParams, Query()],
) -> list[OrderResponse]:
    """List the orders, optionally filtered by customer."""
    ...


@router.get("/{orderId}", response_model=OrderResponse, summary="Get an order")
async def get_order(orderId: UUID) -> OrderResponse:
    """Retrieve an order by its identifier."""
    ...
```

```python
# infrastructure/inbound/api/main.py
import asyncio

import uvicorn
from fastapi import FastAPI

from infrastructure.config import Settings, load_settings


def create_app(settings: Settings) -> FastAPI:
    """Create the FastAPI application."""
    enabled = settings.swagger_enabled
    return FastAPI(
        title="Orders API",
        docs_url="/api/v1/docs" if enabled else None,
        redoc_url="/api/v1/redoc" if enabled else None,
        openapi_url="/api/v1/openapi.json" if enabled else None,
    )


def main() -> None:
    """Load the configuration once and start the server."""
    settings = asyncio.run(load_settings())
    uvicorn.run(create_app(settings))


if __name__ == "__main__":
    main()
```
- Arranque: `python -m infrastructure.inbound.api.main` (el punto de entrada carga `Settings` con `asyncio.run` antes de arrancar uvicorn).

### 10.3 gRPC

- Se usa `grpcio` con la API asíncrona (`grpc.aio`). Los servicios son adaptadores de entrada en `infrastructure/inbound/grpc_services`.
- Los ficheros `.proto` se versionan junto al código; el código generado **no se edita a mano ni se versiona**: se genera en el build con un comando documentado.
- Los errores de dominio se traducen a códigos de estado gRPC en un único punto.

### 10.4 PostgreSQL, SQLAlchemy y Alembic

- **SQLAlchemy 2.x asíncrono**: `create_async_engine("postgresql+asyncpg://…")`, `async_sessionmaker` y `AsyncSession`.
- Los **modelos ORM** (`infrastructure/outbound/persistence/models`, uno por fichero, con una `Base` propia) y los **mapeadores** a entidades de dominio viven en la capa de infraestructura. Los repositorios implementan los puertos de `application`.
- Todos los **repositorios heredan de una clase base común**, `SqlRepository[TEntity, TModel]`, que gestiona el **tipo de entidad** y de modelo, recibe la **sesión** (`AsyncSession`) y ofrece los métodos comunes para **insertar** (`add`), **eliminar** (`delete`), **consultar** (`get`, `list_all`) y **actualizar** (`update`).
- Cada repositorio concreto hereda de `SqlRepository` y del puerto de su agregado (que extiende el puerto genérico `Repository`), y solo aporta lo específico: la conversión entre modelo y entidad (`_to_entity`, `_to_model`, `_update_model`) y sus consultas propias. Si un agregado no debe exponer alguna operación común, define un puerto más reducido en lugar de extender `Repository`.
- Los repositorios no contienen lógica de negocio.
- Se usa **una sesión por caso de uso o petición**. La transacción se delimita en el caso de uso mediante el puerto `UnitOfWork`, implementado en infraestructura.
- Con el framework `nexora`, el **motor y las sesiones** salen de `Database` (creada con `DatabaseOptions`, cuya cadena de conexión se lee de la configuración y nunca aparece en logs ni errores) y la **transacción** de `UnitOfWork`: `async with UnitOfWork(database) as unit:` abre una sesión, hace `commit` si el bloque termina bien y `rollback` si falla, y los repositorios del bloque comparten `unit.session`.
- Las consultas usan siempre parámetros enlazados; nunca se construyen SQL concatenando cadenas.
- **Alembic** gestiona todos los cambios de esquema, en el directorio `migrations/` de la raíz (plantilla asíncrona: `alembic init -t async migrations`). Con el framework, `target_metadata` es `BaseModel.metadata` de `nexora.persistence`.
- `migrations/env.py` obtiene la URL de la base de datos de `Settings`, no de `alembic.ini`.
- Las migraciones autogeneradas **se revisan a mano** antes de integrarse. Una migración ya integrada **no se modifica**: se crea una nueva.
- En CI las migraciones se ejecutan contra un PostgreSQL efímero.

Clase base y repositorio concreto:

```python
# infrastructure/outbound/persistence/repositories/sql_repository.py
import logging
from abc import abstractmethod
from typing import override
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from application.ports import Repository
from domain.exceptions import EntityNotFoundError
from domain.model import Entity
from infrastructure.outbound.persistence.models import Base

logger = logging.getLogger(__name__)


class SqlRepository[TEntity: Entity, TModel: Base](Repository[TEntity]):
    """Base class for SQLAlchemy repositories.

    Manages the entity type, the database session and the operations common
    to all repositories.

    Args:
        session: The database session of the current unit of work.
        model_type: The ORM model class mapped to the entity.
    """

    def __init__(self, session: AsyncSession, model_type: type[TModel]) -> None:
        self._session = session
        self._model_type = model_type

    @override
    async def add(self, entity: TEntity) -> None:
        logger.debug("Inserting %s: id=%s", self._model_type.__name__, entity.id)
        self._session.add(self._to_model(entity))

    @override
    async def delete(self, entity_id: UUID) -> None:
        logger.debug("Deleting %s: id=%s", self._model_type.__name__, entity_id)
        model = await self._session.get(self._model_type, entity_id)
        if model is not None:
            await self._session.delete(model)

    @override
    async def get(self, entity_id: UUID) -> TEntity | None:
        logger.debug("Querying %s: id=%s", self._model_type.__name__, entity_id)
        model = await self._session.get(self._model_type, entity_id)
        return None if model is None else self._to_entity(model)

    @override
    async def list_all(self) -> list[TEntity]:
        logger.debug("Listing %s", self._model_type.__name__)
        result = await self._session.scalars(select(self._model_type))
        return [self._to_entity(model) for model in result]

    @override
    async def update(self, entity: TEntity) -> None:
        logger.debug("Updating %s: id=%s", self._model_type.__name__, entity.id)
        model = await self._session.get(self._model_type, entity.id)
        if model is None:
            logger.warning("Entity to update not found: id=%s", entity.id)
            raise EntityNotFoundError(entity.id)
        self._update_model(model, entity)

    @abstractmethod
    def _to_entity(self, model: TModel) -> TEntity:
        """Map an ORM model to its domain entity."""

    @abstractmethod
    def _to_model(self, entity: TEntity) -> TModel:
        """Map a domain entity to a new ORM model."""

    @abstractmethod
    def _update_model(self, model: TModel, entity: TEntity) -> None:
        """Copy the state of the entity into an existing ORM model."""
```

```python
# infrastructure/outbound/persistence/repositories/sql_orders_repository.py
# (remaining imports omitted)
import logging
from typing import override

logger = logging.getLogger(__name__)


class SqlOrdersRepository(SqlRepository[Order, OrderModel], OrdersRepository):
    """PostgreSQL implementation of the order repository."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, OrderModel)

    @override
    async def find_by_customer(self, customer_id: UUID) -> list[Order]:
        logger.debug("Querying orders by customer: customerId=%s", customer_id)
        statement = select(OrderModel).where(OrderModel.customer_id == customer_id)
        result = await self._session.scalars(statement)
        return [self._to_entity(model) for model in result]

    @override
    def _to_entity(self, model: OrderModel) -> Order:
        return to_order(model)

    @override
    def _to_model(self, entity: Order) -> OrderModel:
        return to_order_model(entity)

    @override
    def _update_model(self, model: OrderModel, entity: Order) -> None:
        update_order_model(model, entity)
```

### 10.5 RabbitMQ

- Se usa `aio-pika` con conexión robusta (`connect_robust`), que se reconecta automáticamente.
- Los **consumidores** (workers) son adaptadores de entrada en `infrastructure/inbound/workers`; los **publicadores** son adaptadores de salida (implementan un puerto como `EventPublisher`) en `infrastructure/outbound/messaging`.
- Colas y exchanges **durables** y mensajes **persistentes**; los publicadores esperan confirmación (*publisher confirms*).
- **Confirmación manual** (`ack`) solo después de procesar el mensaje con éxito. Los mensajes que no pueden procesarse van a una **dead-letter queue**, no se reencolan indefinidamente.
- Los consumidores son **idempotentes**: procesar dos veces el mismo mensaje no produce efectos duplicados.
- El cuerpo de los mensajes es JSON en `camelCase` (sección 8). Para mantener la consistencia entre base de datos y mensajes se recomienda el patrón *transactional outbox*.

### 10.6 Clientes HTTP

- Se usa `httpx.AsyncClient`, creado una vez por aplicación (en el `lifespan` o la raíz de composición) y reutilizado.
- Toda llamada lleva **timeout explícito**. Los reintentos, con *backoff*, solo en operaciones idempotentes.
- Cada integración se encapsula en un adaptador de salida (`infrastructure/outbound/http_clients`) que implementa un puerto y traduce los errores HTTP a excepciones de aplicación.

### 10.7 Logging

Configuración:

- Se usa el módulo estándar `logging`, con un logger por módulo declarado a nivel de módulo: `logger = logging.getLogger(__name__)`. Se usa en **todas las capas**, incluido el dominio (`logging` es biblioteca estándar).
- El logging se **configura una sola vez**, en el punto de entrada (`logging.config.dictConfig`). El nivel se toma de una clave de configuración (`logLevel`, por defecto `INFO`); el formato puede ser texto en local y JSON en los entornos desplegados.
- Mensajes **en inglés**, con formato diferido y pares `clave=valor` (`logger.info("Order cancelled: id=%s", order_id)`), nunca con f-strings.
- Cada petición o mensaje lleva un **identificador de correlación**, propagado con `contextvars`.
- **No se registran** secretos, credenciales ni datos personales. Se registran identificadores, no objetos completos.

Trazas en los métodos:

Los métodos con comportamiento (reglas de negocio, flujo de control, I/O) dejan **trazas de logging con distintas severidades**, de modo que a partir de los logs se pueda reconstruir **por dónde pasa la ejecución, qué reglas de negocio se aplican y qué resultado se obtiene**. Se exceptúan las propiedades, los métodos especiales y los métodos triviales (accesores o delegaciones de una línea).

| Severidad | Qué se registra | Ejemplo |
|---|---|---|
| `DEBUG` | **Flujo de ejecución**: entrada a un método con sus identificadores y parámetros relevantes, ramas y decisiones, pasos intermedios y valores calculados | `Adding item to order: id=%s sku=%s` |
| `INFO` | **Hitos de negocio y resultados**: regla de negocio aplicada con éxito, cambio de estado, operación completada | `Order cancelled: id=%s` |
| `WARNING` | **Situaciones anómalas pero controladas**: regla de negocio incumplida o petición rechazada, reintentos, uso de valores por defecto o de mecanismos alternativos | `Business rule violated (order must be pending): id=%s status=%s` |
| `ERROR` | **Fallo de una operación**: excepción inesperada o error de una integración, con la traza de la excepción (`logger.exception`) | `Payment gateway call failed: orderId=%s` |
| `CRITICAL` | **La aplicación no puede continuar**: fallo en el arranque o pérdida de un recurso imprescindible | `Database unavailable, shutting down` |

Qué debe poder deducirse de las trazas:

- **Por dónde pasa**: qué método y qué rama se ejecutan (el logger identifica el módulo y el mensaje, la acción).
- **Qué regla de negocio se ejecuta**: la regla se nombra en el mensaje, tanto si se cumple como si se incumple.
- **Resultado**: qué se ha devuelto, decidido o modificado.
- **Contexto**: los identificadores de las entidades implicadas.

Reglas:

- El **flujo** se traza en `DEBUG` y los **hitos y resultados** en `INFO`; en los entornos desplegados el nivel por defecto es `INFO`, y `DEBUG` se activa con la clave de configuración `logLevel`, sin cambiar el código.
- Los argumentos de las trazas no ejecutan cálculos costosos; si hace falta, se protege con `logger.isEnabledFor(logging.DEBUG)`.
- Las excepciones esperadas (reglas de negocio) se registran como `WARNING` **donde se detectan**; los manejadores centralizados de los adaptadores de entrada solo registran como `ERROR` las excepciones inesperadas. No se registra y relanza la misma excepción en varias capas.
- No se comprueba automáticamente que cada método tenga trazas: se verifica en la revisión del PR.

### 10.8 Seguridad

- **Autenticación**: delegada en un proveedor de identidad externo (OIDC); la aplicación no almacena contraseñas. La API **valida el token JWT en cada petición** con `PyJWT`: firma con las claves públicas del proveedor (JWKS), emisor (`iss`), audiencia (`aud`), caducidad (`exp`) y algoritmos fijados en la configuración; ante un token inválido responde `401` sin detalles. La descarga de claves es asíncrona (`httpx.AsyncClient`) y el emisor, la audiencia y la URL de claves salen de la configuración.
- **Denegar por defecto**: los routers se registran con una dependencia de autenticación (`include_router(..., dependencies=[Depends(authenticate)])`); solo los endpoints públicos (el de salud) se registran sin ella.
- **Autorización (RBAC)**: el adaptador de entrada convierte los roles del token en **permisos** (`orders:cancel`) y construye un `Principal` (objeto inmutable de la capa de aplicación, sin dependencias de frameworks) que viaja en el comando o la consulta. El caso de uso **exige el permiso** y **comprueba la propiedad del objeto**: que el recurso pertenece al llamante o que este tiene el permiso `:any` correspondiente. Si el recurso no existe o no es accesible, la respuesta es la misma (`404`).
- **Entradas y salidas**: schemas con longitudes máximas y rangos (`max_length`, `le`), paginación con máximo y respuestas con solo las propiedades necesarias. SQL únicamente con parámetros enlazados; sin `pickle`, `eval`, `exec` ni `yaml.load` inseguro sobre datos externos.
- **CORS**: lista explícita de orígenes cargada desde la configuración; nunca `*` con credenciales.
- **Errores**: los manejadores centralizados devuelven mensajes genéricos y el identificador de correlación, sin trazas ni detalles internos.
- **Secretos**: cifrados en ficheros JSON o en la tabla `settings` y leídos con `get_secret`; nunca en variables de entorno en claro (salvo la excepción de arranque de la sección 9), el código, el repositorio ni los logs; cuentas de base de datos distintas para ejecutar la aplicación y para las migraciones.
- **Eventos de seguridad** (autenticación fallida, accesos denegados, cambios de permisos) se registran con su severidad y el identificador de correlación, sin tokens ni datos personales.
- **Análisis**: las reglas de seguridad `S` de `ruff`, `pip-audit` para las dependencias y `gitleaks` para los secretos (sección 12).

## 11. Tests

- Se usa `pytest` con `pytest-asyncio` (`asyncio_mode = "auto"`) y `pytest-cov` para medir la cobertura.
- Se recomienda disponer de tres niveles de pruebas:

| Nivel | Qué prueba | Recomendación |
|---|---|---|
| **Unitarias** | Dominio y casos de uso (y, en infraestructura, piezas sin E/S como mapeadores o schemas), usando fakes de los puertos; sin red, base de datos ni reloj real. | Recomendadas, con una **cobertura mínima del 80 %** |
| **Integración** | Adaptadores contra PostgreSQL y RabbitMQ reales y efímeros (contenedores Docker), y la API con `httpx.AsyncClient` sobre la aplicación ASGI. | Recomendadas |
| **End-to-end (e2e)** | Flujos completos contra la aplicación en ejecución y sus dependencias reales, desde la entrada (HTTP, gRPC o mensaje) hasta el resultado observable. | Recomendadas |

- La estructura de `tests/` **refleja las capas** para las pruebas unitarias: `tests/domain`, `tests/application`, `tests/infrastructure`. Las pruebas de integración están en `tests/integration` y las e2e en `tests/e2e`, marcadas con `@pytest.mark.integration` y `@pytest.mark.e2e` (por ejemplo, con `pytestmark` a nivel de módulo). Los dobles de prueba (implementaciones en memoria de los puertos) están en `tests/fakes`, uno por fichero.
- Los tests se escriben como **funciones** `test_<comportamiento>` con la estructura *arrange / act / assert*. Si se agrupan en clase, una clase por fichero.
- Los tests deben ser **independientes y repetibles**: no dependen del orden de ejecución ni de datos previos.
- Las pruebas (unitarias, de integración y e2e) **se ejecutan siempre dentro de contenedores Docker**, tanto en local como en CI, con la misma imagen y versiones de Python y de las dependencias externas (PostgreSQL, RabbitMQ…). Las dependencias se levantan como contenedores efímeros (por ejemplo, con Docker Compose o `testcontainers`) y se destruyen al terminar; no se prueba contra servicios instalados en el equipo ni contra entornos compartidos.

### Ejecución en contenedores

Ejemplo de imagen y de `docker-compose.test.yml` para las pruebas. Los servicios externos son efímeros y se levantan con la misma versión que en producción:

```dockerfile
# Dockerfile.test
FROM python:3.12-slim
WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH"
COPY pyproject.toml ./
COPY domain domain
COPY application application
COPY infrastructure infrastructure
RUN python -m venv /opt/venv && python -m pip install -e ".[dev]"
COPY tests tests
```

```yaml
# docker-compose.test.yml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: test-only-password   # fictitious, valid only for this ephemeral container
      POSTGRES_DB: orders_test
    tmpfs: [/var/lib/postgresql/data]         # nothing is persisted
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders_test"]
      interval: 5s
      timeout: 3s
      retries: 10

  rabbitmq:
    image: rabbitmq:3.13-alpine
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 5s
      timeout: 5s
      retries: 10

  tests:
    build:
      context: .
      dockerfile: Dockerfile.test
    environment:
      ORDERS_DATABASE_URL: postgresql+asyncpg://orders:test-only-password@postgres:5432/orders_test
      ORDERS_RABBITMQ_URL: amqp://guest:guest@rabbitmq:5672/
    depends_on:
      postgres: {condition: service_healthy}
      rabbitmq: {condition: service_healthy}
```

Las pruebas se lanzan con `docker compose` y, al terminar, se destruyen los contenedores y sus volúmenes:

```bash
docker compose -f docker-compose.test.yml run --rm tests pytest
docker compose -f docker-compose.test.yml run --rm tests pytest -m integration --no-cov
docker compose -f docker-compose.test.yml run --rm tests pytest -m e2e --no-cov
docker compose -f docker-compose.test.yml down -v
```

Las pruebas e2e añaden un servicio con la imagen de la propia aplicación, del que depende `tests`. Las credenciales del ejemplo son ficticias y solo válidas para el entorno de pruebas (ver la guía de seguridad).

### Cobertura

- La cobertura de las pruebas unitarias debe ser, como mínimo, del **80 %** sobre el código de las tres capas (`domain`, `application`, `infrastructure`); se mide con `pytest-cov` y se incluye la cobertura de ramas.
- La configuración anterior ejecuta por defecto solo las pruebas unitarias (excluye las marcadas `integration` y `e2e`, que necesitan servicios externos) y hace fallar la ejecución si la cobertura baja del 80 % (`fail_under`).
- Las pruebas de integración y e2e se ejecutan de forma explícita (`pytest -m integration --no-cov`, `pytest -m e2e --no-cov`), en CI y cuando se modifican adaptadores o flujos completos; no cuentan para el umbral de cobertura.
- El porcentaje es un mínimo, no un objetivo: se priorizan las pruebas que verifican reglas de negocio y casos de error sobre las que solo recorren líneas.

## 12. Verificación

Estas comprobaciones se ejecutan en local antes de abrir un PR y en CI; si alguna falla, el cambio no se integra:

```bash
.venv/bin/black --check .
.venv/bin/ruff check .
.venv/bin/mypy .
.venv/bin/lint-imports
.venv/bin/pytest
.venv/bin/pip-audit
gitleaks detect --source . --redact
```

La ejecución de `pytest` incluye las pruebas unitarias y de arquitectura y comprueba la cobertura mínima del 80 %. Las pruebas de integración y e2e, recomendadas, se ejecutan aparte (ver sección 11).

| Herramienta | Qué comprueba |
|---|---|
| `black` | Formato del código |
| `ruff` | PEP 8, imports, docstrings, errores comunes, anotaciones, buenas prácticas de asyncio y logging, y reglas de seguridad |
| `mypy` | Tipado estático (modo estricto) |
| `import-linter` | Dependencias entre capas y uso de frameworks |
| `pytest` | Tests unitarios y de arquitectura, y cobertura mínima del 80 % (los de integración y e2e se ejecutan con `-m integration` y `-m e2e`) |
| `pip-audit` | Dependencias con vulnerabilidades conocidas (falla con severidad alta o crítica) |
| `gitleaks` | Secretos en el código y en el historial |

## 13. Resumen de restricciones

| Acción | Permitida |
|---|---|
| Usar el Python del sistema o de usuario, o instalar paquetes globalmente | ❌ |
| Versionar `.venv/` o ficheros `.env` con valores reales | ❌ |
| Que `domain` o `application` importen frameworks o drivers | ❌ |
| Que `domain` dependa de `application` o `infrastructure`, o `application` de `infrastructure` | ❌ |
| Lógica de negocio en adaptadores de entrada | ❌ |
| Endpoints de la API, incluidos los técnicos (salud y Swagger), fuera del patrón `/api/v<version>/<path>` | ❌ |
| Repositorio SQL que no hereda de la clase base común `SqlRepository` | ❌ |
| Un repositorio nombrado en singular (`OrderRepository`) o un modelo nombrado en plural (`OrdersModel`) | ❌ |
| Exponer entidades de dominio en JSON, mensajes o ORM | ❌ |
| Dos o más tipos en un mismo fichero | ❌ |
| `__init__.py` sin docstring, con lógica o con imports con comodín | ❌ |
| Alterar el orden de miembros de una clase | ❌ |
| Código bloqueante dentro del bucle de eventos | ❌ |
| Endpoints de la API definidos con `def` síncrono en lugar de `async def` | ❌ |
| Exponer a la red nombres (JSON, parámetros de ruta o de consulta, formularios, rutas, cabeceras personalizadas) en un formato distinto de `camelCase`, o mapear claves que no coinciden con propiedades | ❌ |
| Leer variables de entorno u otras fuentes de configuración fuera de `Settings` | ❌ |
| `print`, o registrar secretos o datos personales en logs | ❌ |
| Métodos con comportamiento sin trazas de logging | ❌ |
| Clases, propiedades o métodos públicos sin documentar, o documentados en un idioma distinto del inglés | ❌ |
| Código fuente (identificadores, comentarios, excepciones, mensajes de log, tests, esquema de base de datos) escrito en un idioma distinto del inglés | ❌ |
| Endpoints sin autenticación y autorización, salvo los públicos declarados explícitamente | ❌ |
| Acceder a un recurso por su identificador sin comprobar que pertenece al llamante | ❌ |
| Secretos en el código, el repositorio o los logs, o CORS con `*` y credenciales | ❌ |
| Devolver trazas de pila o detalles internos en las respuestas de error | ❌ |
| Integrar cambios sin pasar `black`, `ruff`, `mypy`, `import-linter`, `pytest`, `pip-audit` y `gitleaks` | ❌ |
| Ejecutar las pruebas fuera de contenedores Docker (en el equipo local o contra servicios compartidos) | ❌ |

## 14. Checklist rápida

**Al crear un proyecto**
- [ ] Entorno virtual `.venv/` en la raíz, ignorado por git.
- [ ] `pyproject.toml` con dependencias, `requires-python` y configuración de las herramientas.
- [ ] Directorios `domain/`, `application/`, `infrastructure/` y `tests/` en la raíz, todos con `__init__.py`.
- [ ] Contratos de `import-linter` configurados.
- [ ] `.env.example` (variables de arranque y no secretas) y `Settings` construida con `ConfigurationBuilder`.

**Antes de abrir un PR**
- [ ] `black`, `ruff`, `mypy`, `lint-imports`, `pytest`, `pip-audit` y `gitleaks` pasan.
- [ ] Un tipo por fichero y `__init__.py` actualizados (`__all__` ordenado).
- [ ] Orden de miembros de clase respetado (especiales, propiedades, métodos; alfabético, públicos primero).
- [ ] Dependencias entre capas correctas; los casos de uso dependen de puertos.
- [ ] Casos de uso modelados con comandos y consultas; las consultas no modifican el estado.
- [ ] Repositorios heredan de `SqlRepository`; DTOs, modelos y entidades reutilizan información con clases base o composición.
- [ ] Los repositorios se nombran en plural (`OrdersRepository`) y los modelos en singular (`OrderModel`).
- [ ] Todo lo expuesto a la red (JSON, parámetros de ruta y de consulta, formularios, rutas) en `camelCase`, con schemas propios en los adaptadores.
- [ ] API: todos los endpoints (y sus dependencias) son `async def`.
- [ ] API: rutas con el patrón `/api/v<version>/<path>`; un cambio incompatible crea una nueva versión.
- [ ] API: el portal Swagger se activa por variable de entorno y está disponible en los entornos previos a producción.
- [ ] Sin lectura directa de `os.environ`, sin bloqueos en el bucle de eventos, sin secretos en logs.
- [ ] Los métodos con comportamiento tienen trazas `DEBUG`/`INFO`/`WARNING`/`ERROR` que permiten seguir el flujo, las reglas de negocio aplicadas y los resultados.
- [ ] Clases, propiedades y métodos públicos documentados en inglés (docstrings Google).
- [ ] Código fuente, comentarios, excepciones, logs, tests y esquema de base de datos escritos en inglés.
- [ ] Seguridad: endpoints autenticados y autorizados (permiso y propiedad del objeto), entradas validadas con límites y errores genéricos.
- [ ] Tests unitarios nuevos o actualizados, con cobertura total ≥ 80 %.
- [ ] Las pruebas se ejecutan en contenedores Docker (aplicación y dependencias), en local y en CI.
- [ ] Pruebas de integración y e2e añadidas o actualizadas cuando el cambio afecta a adaptadores o a flujos completos (recomendado).
