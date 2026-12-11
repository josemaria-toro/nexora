# Python development guide

This guide defines how backend applications (APIs, gRPC services, workers, jobs, etc.) are developed in Python: structure, architecture, style, technologies and quality checks.

> [Spanish version](spanish.md)

## 1. Overview

Python is used for backend application development. Every project must comply with:

- **Style**: PEP 8 and formatting with `black`.
- **Architecture**: hexagonal (ports and adapters), following the SOLID principles.
- **Asynchrony**: all input/output code is asynchronous (`asyncio`).
- **Configuration**: built once at start-up with the configuration provider (`nexora.configuration`) from environment variables, JSON files and the database.
- **Network-exposed names** (JSON, parameters, forms, routes): always in `camelCase`.

### Recommended technologies

| Area | Technology | Library |
|---|---|---|
| Language | Python 3.12 or higher | — |
| REST API | FastAPI on uvicorn | `fastapi`, `uvicorn` |
| gRPC (if the project requires it) | Asynchronous gRPC | `grpcio`, `grpcio-tools` (`grpc.aio`) |
| Database | PostgreSQL | `sqlalchemy[asyncio]`, `asyncpg` |
| Migrations | Alembic | `alembic` |
| Messaging | RabbitMQ | `aio-pika` |
| HTTP client | Asynchronous HTTP | `httpx` (`AsyncClient`) |
| Concurrency | `asyncio` | standard library |
| Configuration | Configuration provider (environment, JSON, database) | `nexora.configuration` |
| Logging | `logging` | standard library |
| Tests | pytest | `pytest`, `pytest-asyncio`, `pytest-cov` |
| Formatting | black | `black` |
| Lint | ruff | `ruff` |
| Static typing | mypy | `mypy` |
| Architecture rules | import-linter | `import-linter` |
| Token validation | JWT | `PyJWT` |
| Vulnerable dependencies | pip-audit | `pip-audit` |
| Secrets in the repository | gitleaks | `gitleaks` (external tool) |

Golden rules:

1. Each project works with **its own virtual environment**, never with the user's or the system's.
2. The code is organised in layers (`domain`, `application`, `infrastructure`) and **dependencies only point inwards**.
3. **One file defines only one type.**
4. Classes follow a **fixed order** of members (section 7).
5. All I/O is **asynchronous**; nothing blocks the event loop.
6. Everything exposed to the network (JSON, path and query parameters, forms, routes) uses **camelCase** and only matching properties are mapped.
7. Configuration is read **only through the configuration provider** (`nexora.configuration`), once, into a typed `Settings` class.
8. `black`, `ruff`, `mypy`, `import-linter`, `pytest`, `pip-audit` and `gitleaks` must pass before integrating any change.
9. All source code (identifiers, file names, comments, docstrings, exceptions and errors, log messages, tests, database schema and commit messages) is written **in English**.
10. Methods leave **log traces** with different severities (section 10.7) and public classes, properties and methods are **documented in English** (section 6).
11. The application layer is organised into **commands and queries** (section 4), infrastructure repositories inherit from a common **base class** (section 10.4) and information shared between DTOs, models and entities is reused through **base classes or composition** (section 4).
12. **Security**: authentication delegated to an identity provider, authorization with RBAC and object ownership checks in the application layer, secrets encrypted in JSON files or the `settings` table and read with `get_secret` (never in plain environment variables) and validated inputs (section 10.8).

## 2. Virtual environment and dependencies

- Each project has its virtual environment in `.venv/`, at the repository root. User-level or system-level environments are not used, and packages are not installed globally.
- `.venv/` **is not versioned** (it is included in `.gitignore`).
- The Python version is declared in `pyproject.toml` (`requires-python`).
- Dependencies and tool configuration are declared in `pyproject.toml`: runtime dependencies in `[project] dependencies` and development ones (black, ruff, mypy, import-linter, pytest, pytest-cov, pip-audit…) in `[project.optional-dependencies] dev`. Versions are bounded so that installation is reproducible.

Creating and using the environment:

```bash
python3 -m venv .venv
source .venv/bin/activate                 # or invoke .venv/bin/<tool> directly
python -m pip install -e ".[dev]"
```

All tools (`black`, `ruff`, `mypy`, `pytest`, `alembic`, `uvicorn`…) are run from the project environment, both locally and in CI.

Base tool configuration (`pyproject.toml`):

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

`ruff` is used only as a **linter** (including import sorting, rule `I`); **formatting** is done by `black`.

## 3. Project structure

The layer directories are **at the project root** (there is no `src/` directory):

```
<project>/
├── .venv/                            # virtual environment (not versioned)
├── domain/                           # domain layer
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
├── application/                      # application layer
│   ├── __init__.py
│   ├── commands/
│   │   ├── __init__.py
│   │   └── create_order_command.py
│   ├── ports/
│   │   ├── __init__.py
│   │   ├── event_publisher.py
│   │   ├── orders_repository.py
│   │   ├── repository.py             # generic port (base)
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
├── infrastructure/                   # infrastructure layer (adapters)
│   ├── __init__.py
│   ├── bootstrap/                    # composition root and entry points
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py
│   ├── inbound/                      # inbound adapters
│   │   ├── api/                      # FastAPI (main.py, v1/routers/, v1/schemas/)
│   │   ├── grpc_services/
│   │   ├── jobs/
│   │   └── workers/
│   ├── outbound/                     # outbound adapters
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

Rules:

- **File names**: `snake_case` and matching the type they contain (`OrdersRepository` → `orders_repository.py`).
- **Repositories in the plural, models in the singular**: a repository is named after the plural of what it stores (`OrdersRepository`, its port, and `SqlOrdersRepository`, its implementation, in `orders_repository.py` and `sql_orders_repository.py`), and an ORM model after the singular (`OrderModel`, `Customer`). The table is plural (`orders`), like the repository, and the model that maps a row is singular. The generic base classes (`Repository`, `SqlRepository`) are exempt.
- **Package names**: `snake_case`, lowercase. They must not coincide with standard library modules or with libraries in use (`http`, `grpc`, `logging`, `queue`…); that is why `http_clients` and `grpc_services` are used.
- Every code and test directory is a package with an `__init__.py` (namespace packages are not used).
- Files that contain only functions or data (for example, `main.py` with `create_app()`, a FastAPI `router` or a migration) do not define types and are not affected by the one type per file rule.

### `__init__.py` files

`__init__.py` files must always be properly filled in:

1. A module **docstring** describing the contents of the package.
2. A package that **defines types** re-exports them with explicit imports and lists them in `__all__`, sorted alphabetically.
3. A package that only groups subpackages contains only the docstring.
4. **No logic or side effects**, and no wildcard imports (`from x import *`).
5. Imports are **absolute** (relative ones are banned by `ruff`).

```python
"""Domain model: entities and value objects of the orders domain."""

from domain.model.order import Order
from domain.model.order_item import OrderItem
from domain.model.order_status import OrderStatus

__all__ = ["Order", "OrderItem", "OrderStatus"]
```

To avoid circular imports:

- **From another package**, import from the package: `from domain.model import Order`.
- **Within the same package**, import from the specific module: `from domain.model.order_status import OrderStatus`.

## 4. Hexagonal architecture

The core of the application (domain and use cases) does not know the technical details (HTTP, database, messaging). It communicates with the outside world through **ports** and the **adapters** implement them.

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

### Layers

| Layer | Contains | May depend on | Must not use |
|---|---|---|---|
| `domain` | Entities, value objects, domain services and domain exceptions. **Synchronous and pure** code, with no access to external resources | Nothing (only the standard library, including `logging`) | Frameworks, drivers, `asyncio` |
| `application` | Use cases, ports (interfaces) and command/query/result objects | `domain` | FastAPI, SQLAlchemy, aio-pika, httpx, gRPC, Pydantic… |
| `infrastructure` | Inbound and outbound adapters, configuration, serialization and composition root | `application`, `domain` | — |

Dependency rule: **`infrastructure` → `application` → `domain`**. Never in the opposite direction.

### Ports and adapters

- **Outbound ports** (repositories, event publishers, external gateways, unit of work) are defined in `application/ports` as abstract classes (`abc.ABC`). Repositories extend a generic `Repository` port with the common operations and add the queries specific to each aggregate.
- **Outbound adapters** (`infrastructure/outbound`) implement them: SQLAlchemy for persistence, aio-pika for messaging, httpx for external services.
- **Inbound adapters** (`infrastructure/inbound`) —REST API, gRPC, workers that consume messages, jobs— translate the external request into a command and **invoke a use case**. They contain no business logic.
- A **use case** is a class with a single responsibility and a public `execute` method, which receives a **command** or a **query** (see "Commands and queries"). It receives its dependencies (ports) through the constructor.
- **Domain** objects **are not exposed** to the outside: adapters use their own transfer objects (schemas, ORM models, messages) and convert them using explicit mappers.
- SQLAlchemy **ORM models** are distinct from domain entities.
- The **composition root** (`infrastructure/bootstrap`) is the only place where adapters are instantiated and injected into use cases. Each executable (API, worker, job) has its entry point there.

Example of a generic port, an aggregate port and a use case (the adapter is shown in section 10.4):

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

Methods that override a port (`@override`) do not repeat the docstring: the contract is documented once, in the port.

### Commands and queries

It is recommended to organise the application layer into **commands** and **queries** (command-query separation):

| | Command | Query |
|---|---|---|
| Intent | Change the state of the system | Read information |
| Name | Imperative verb + `Command` (`CreateOrderCommand`) | `Get`/`List`/`Find` + `Query` (`GetOrderQuery`) |
| Contains | The data needed for the operation | Search criteria, filters and pagination |
| Executed by | A use case: `CreateOrder.execute(command)` | A use case: `GetOrder.execute(query)` |
| Result | Nothing, or at most the identifier of the affected resource | A result object (`OrderResult`), not the domain entity |
| Effects | May modify the state, publish events and delimit the transaction | **Does not modify the state** or publish events |

Rules:

- Each command and each query has **a single use case** that executes it.
- They are **immutable objects with no logic** (`@dataclass(frozen=True)`), defined in `application/commands` and `application/queries`; results, in `application/results`.
- Inbound adapters build the command or query from the external request (schema → command) and convert the result into the response (result → schema).
- Syntactic validation of the input is done in the adapter (schemas); business rules, in the domain and the use case.
- Optionally, queries can rely on their own read ports (for example, `OrderReader`), separate from the write repositories, and even on optimised read models.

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

### Base classes and composition

To share information or behaviour between DTOs, models and entities, it is recommended to use **base classes** or **composition**, as appropriate:

| | Base class (inheritance) | Composition |
|---|---|---|
| When | **"Is a"** relationship: the types share structure or behaviour and are interchangeable (LSP) | **"Has a"** relationship, or only a subset of data or behaviour is shared |
| Examples | `Entity` (identifier and equality), the ORM `Base`, `CamelModel` (JSON), `OrderBase` (common schema fields), `SqlRepository` | A value object `Address` or `Money` as an attribute, a `Pagination` inside a query, injected collaborators (strategies) |

Rules:

- **Shallow** hierarchies (at most 2-3 levels) and base classes with **a single reason to exist**: no "catch-all" bases are created with fields unrelated to each other.
- If you only want to **reuse code** and there is no "is a" relationship, use composition.
- Subclasses are **substitutable** for their base without changing the expected behaviour (LSP).
- Base classes follow the file rules: **one type per file**, in the package of their layer. A base class from one layer is not used in another (the domain `Entity` is not the ORM `Base`).
- The fields of a class keep their declaration order; inherited members are not reordered.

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

(In the project each schema goes in its own file; they are grouped here only for the example.)

### Verification with import-linter

The dependency rules are checked automatically with `import-linter`:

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

## 5. SOLID principles

| Principle | How it is applied |
|---|---|
| **S** — Single responsibility | One class, one responsibility. One file defines a single type. One use case solves a single operation. |
| **O** — Open/closed | New behaviour is added with new implementations of a port (another adapter, another strategy), not by modifying code that already works. |
| **L** — Liskov substitution | Every adapter fulfils the contract of its port: same types, same exceptions and same preconditions. An adapter can be swapped (for example, SQL for an in-memory one in tests) without the caller noticing. |
| **I** — Interface segregation | Ports are small and specific (`OrdersRepository`, `EventPublisher`), not generic interfaces with methods the client does not use. |
| **D** — Dependency inversion | Use cases depend on ports (abstractions), not on concrete adapters. Dependencies are injected through the constructor; there is no global state, singletons or service locators. |

## 6. Code style and quality

- **PEP 8** and **`black` formatting** (88 columns). Formatting is not debated in reviews: `black` decides.
- **Names** (PEP 8): `snake_case` for modules, functions, methods and variables; `PascalCase` for types; `UPPER_SNAKE_CASE` for constants. `Error` suffix for exceptions.
- **Typing**: type annotations are mandatory on all functions and methods, checked with `mypy` in strict mode. Modern syntax is used (`X | None`, `list[str]`).
- **Documentation**: public types, properties and methods are documented in English (see "Code documentation").
- **Traces**: methods leave log traces with different severities (section 10.7).
- **Imports** are absolute, sorted by `ruff` (standard library, third-party, project).
- **Immutability**: value objects and commands are immutable (`@dataclass(frozen=True)`).
- **Exceptions**: domain exceptions inherit from a base project exception; bare `except:` is not used and errors are not silenced.
- `print` is not used: `logging` is used.
- **Generated code** (for example, gRPC `*_pb2.py`) is not edited by hand and is excluded from `black`, `ruff`, `mypy` and `import-linter`.

### Language of the code

Everything that is part of the source code is written **in English**:

- **Identifiers and files**: names of modules, classes, functions, methods, variables, constants, directories and files.
- **Comments and docstrings**.
- **Exceptions and errors**: the messages of exceptions (domain, application and infrastructure), of validation errors and of the API error responses (`detail`).
- **Log messages** (section 10.7).
- **Tests**: test names (`test_cancels_pending_order`), test data and comments.
- **Database and messaging**: names of tables, columns, indexes and constraints, Alembic migration messages, and names of queues, exchanges and routing keys.
- **Configuration**: names of environment variables and configuration keys.

The backend does not generate texts for the end user: error responses carry technical messages in English and it is the client (for example, a frontend) that shows the user the text in their language.

### Code documentation

- All **public classes, properties and methods** (and public functions) have a docstring **in English** (PEP 257), in **Google** style.
- **Classes**: describe their responsibility; constructor arguments are documented in the class docstring (`Args:`). `__init__` and the other special methods do not have their own docstring.
- **Properties**: a one-line description on the `getter`.
- **Public methods and functions**: summary line in the imperative (*"Add an item to the order."*) and, where applicable, the `Args:`, `Returns:` and `Raises:` sections.
- Methods that override a port or a base class (`@override`) inherit their documentation.
- Non-public members (`_x`) are documented only if their logic is not obvious.
- Docstrings are kept **up to date** with the code: a change in behaviour or signature updates its documentation in the same PR.
- `ruff` checks it with the `D` rules (Google convention).

## 7. Files and classes

### One file, one type

A file may contain only the **definition of one type**: a class, an enumeration, an abstract class, a `Protocol`, a `TypedDict`, a `NewType`, an exception, etc.

- The file name is the name of the type in `snake_case`.
- **Exceptions** are also types: one exception per file.
- Files that only contain functions or constants do not define types and may group several of them.
- A private helper type that only makes sense inside another type **also goes in its own file**.
- No tool in the recommended stack checks this rule: it is reviewed in the PR, and an **architecture test** (`tests/architecture`) is recommended that walks the files with `ast` and fails if any of them defines more than one type.

### Order of class members

The members of a class are always organised as follows:

1. **Class attributes and constants** (and, in `dataclass` and Pydantic models, the fields, which keep their declaration order).
2. **`__init__`** and then the remaining **special methods** (`__eq__`, `__hash__`, `__repr__`…), the latter in alphabetical order.
3. **Properties** (`@property`, with its `setter` right after the `getter`).
4. **Methods** (instance methods, `@classmethod` and `@staticmethod`).

Within the properties and within the methods:

- **Alphabetical** order by name.
- **Public** ones first and then **the rest** (protected `_x` and private `__x`), also in alphabetical order. Leading underscores are ignored when sorting.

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

`ruff` does not check this rule either: it is reviewed in the PR and may be included in the architecture test.

## 8. Names exposed to the network: camelCase

Everything the application **exposes to the network** uses `camelCase`:

| Element | Example |
|---|---|
| JSON bodies of requests and responses (including errors) | `{"customerId": "…"}` |
| RabbitMQ messages and calls to external services in JSON | `{"orderId": "…"}` |
| Path parameters | `/api/v1/orders/{orderId}` |
| Query parameters (*query string*) | `?customerId=…&pageSize=20` |
| Form fields (`application/x-www-form-urlencoded`, `multipart/form-data`) | `userName` |
| Resource names in the path | `/api/v1/orderItems` |
| Custom HTTP headers (standard headers keep their name) | `correlationId` |

Rules:

- The accepted format is **`camelCase`** (`customerId`, not `customer_id`). No other formats are accepted or emitted.
- Identifiers in the code follow PEP 8 (`snake_case`): the conversion is done in the adapters by means of aliases, never by renaming the code.
- Only **matching properties are mapped**: when deserialising, keys, parameters or fields that do not correspond to a property of the target object are **ignored**, and when serialising only the properties declared in the schema are emitted. `__dict__` is never dumped and attributes are never assigned dynamically.
- Serialisation and mapping are carried out **only in the adapters** (`infrastructure`), with their own schemas. Domain entities are not serialised directly.

All schemas (JSON, query parameters and forms) inherit from a common base:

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

With this configuration, `{"customerId": "…", "unknown": 1}` is loaded ignoring `unknown`, whereas `{"customer_id": "…"}` is rejected (`populate_by_name` is not allowed). To serialise, `by_alias=True` is used (`model_dump(by_alias=True)`, `model_dump_json(by_alias=True)`); FastAPI does this by default in responses. `extra="allow"` is not used.

### Path parameters, query parameters and forms

- **Path parameters**: FastAPI does not support aliases on them, so the name of the function parameter matches the one in the path and is in `camelCase` (`{orderId}` → `orderId: UUID`). `ruff` has rule `N803` disabled in the routers to allow this.
- **Query parameters**: they are grouped in a model that inherits from `CamelModel` and received with `Annotated[Params, Query()]`; a single parameter may be declared with `Query(alias="pageSize")`.
- **Forms**: they are grouped in a model that inherits from `CamelModel` and received with `Annotated[Form, Form()]`.
- **Custom headers**: they are declared with an alias in `camelCase` (`Header(alias="correlationId")`).

```python
# infrastructure/inbound/api/v1/schemas/list_orders_params.py
from uuid import UUID

from infrastructure.serialization import CamelModel


class ListOrdersParams(CamelModel):
    """Query parameters of the list orders endpoint (``customerId``, ``pageSize``)."""

    customer_id: UUID | None = None
    page_size: int = 20
```

## 9. Configuration

Configuration is read **only through the configuration provider** (`nexora.configuration`).

- **Sources**, merged by a fixed precedence (**environment variables < JSON files < database**, whatever the order of the calls): environment variables with a project prefix (`ORDERS_`), JSON files (optional or required) and the `settings` table (see the database guide).
- **Keys** have the form `<section>:<key>` in `camelCase`. In environment variables `__` separates sections and `_` separates words: `ORDERS_SESSION__IDLE_TIME` is `session:idleTime`.
- **Types**: `get_value(key, type)` casts to `str`, `int`, `float`, `bool`, `Decimal`, `Enum` or lists of them; a missing key raises `ConfigurationNotFoundError` and an invalid value `ConfigurationTypeError`.
- **Secrets** are stored **encrypted** (AES-256-GCM) in JSON files or in the `settings` table (`is_secret`) and read with `get_secret`. Environment variables carry no secrets, with one **bootstrap exception**: the master key `CONFIG_SECRET_KEY` and the connection string of the configuration database, which are injected by the secrets manager or the environment.
- The `Settings` class (`infrastructure/config`) is **typed and immutable**, and is built **only once** at start-up (composition root) with `await ConfigurationBuilder()...build()`, reading each value with `get_value` or `get_secret`. It is injected where it is needed; **no other code reads `os.environ` or the sources**.
- Validation is **strict and fails fast**: a `ConfigurationError` while building, or a missing or invalid key while creating `Settings`, prevents the application from starting.
- Secret values are never written to logs or committed to version control. A `.env` file may be used only in local development; it is **not committed**. A `.env.example` without real values is committed.
- All settings are documented (key, source, description, type, default value and whether they are mandatory) in the project documentation.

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

## 10. Technologies

### 10.1 asyncio

- All **I/O is asynchronous**: database (`asyncpg` via SQLAlchemy), RabbitMQ (`aio-pika`), HTTP (`httpx.AsyncClient`) and gRPC (`grpc.aio`). The API endpoints, the use cases and the outbound ports are `async`.
- The event loop is never blocked: no `time.sleep`, `requests` or synchronous drivers. If running blocking or CPU-intensive code is unavoidable, `asyncio.to_thread` is used.
- Structured concurrency is done with `asyncio.TaskGroup`; waits carry a **timeout** (`asyncio.timeout`).
- `asyncio.CancelledError` is never caught without being raised again. Tasks launched in the background are stored so that they are not lost.
- Each executable starts with `asyncio.run` (or uvicorn in the API) and **shuts down gracefully** on receiving `SIGTERM`: it finishes what is in progress and releases the connections.

### 10.2 FastAPI and uvicorn

- The **routers** live in `infrastructure/inbound/api/v<version>/routers` (one per resource) and the request/response **schemas** in `infrastructure/inbound/api/v<version>/schemas`, inheriting from `CamelModel`. Each version of the API is a package (`v1`, `v2`…).
- **Paths**: all the API endpoints follow the pattern **`/api/v<version>/<path>`**, where `<version>` is the major version number (`v1`, `v2`…) and `<path>` identifies the resource. For example: `/api/v1/orders` and `/api/v1/orders/{orderId}`. The prefix is declared in the router of each resource. Resource names, path parameters, query parameters and form parameters are in `camelCase` (section 8).
- **Versioning**: an incompatible change to the contract (removed or renamed fields, changes of type or behaviour) is published in a **new version**; compatible changes (new optional fields or endpoints) are added to the current version. Previous versions are kept for as long as there are consumers and are retired with prior notice.
- The **technical endpoints** also follow the pattern and are published under the current version of the API: the health endpoint (`/api/v1/health`) and the Swagger portal (`/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`). When a new version is published, they move to the new current version.
- Endpoints are **always asynchronous** (`async def`): endpoints are not defined with a synchronous `def`, which FastAPI would run in a thread pool outside the application's asynchronous model. They are limited to: validating the input, invoking a use case and building the response. Use cases are obtained with `Depends` (also `async def`), resolved from the composition root.
- The application is created with a factory function (`create_app(settings)`); shared resources (connection pool, HTTP client, RabbitMQ channel) are opened and closed in the `lifespan`.
- Domain and application exceptions are translated into HTTP responses in centralised exception handlers.
- A health endpoint is exposed (`/api/v1/health`).
- **Swagger portal**: in **pre-production environments** (development, testing, staging…) it is recommended to have the Swagger UI portal (`/api/v1/docs`) available together with the OpenAPI specification (`/api/v1/openapi.json`); optionally, ReDoc (`/api/v1/redoc`).
- The availability of the portal is controlled by a **configuration key** (`swagger:enabled`, see section 9), which is disabled by default: it is enabled in pre-production environments and remains disabled in production, unless the project explicitly decides otherwise.
- For the portal to be useful, each endpoint declares its `summary`, its tags (`tags`), the `response_model` and the possible status codes and errors (`responses`), with schemas that describe their fields. The URL of the portal in each environment is documented in the project documentation.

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
- Start-up: `python -m infrastructure.inbound.api.main` (the entry point loads the `Settings` with `asyncio.run` before starting uvicorn).

### 10.3 gRPC

- `grpcio` is used with the asynchronous API (`grpc.aio`). Services are inbound adapters in `infrastructure/inbound/grpc_services`.
- The `.proto` files are committed alongside the code; the generated code **is not edited by hand or committed**: it is generated at build time with a documented command.
- Domain errors are translated into gRPC status codes in a single place.

### 10.4 PostgreSQL, SQLAlchemy and Alembic

- **Asynchronous SQLAlchemy 2.x**: `create_async_engine("postgresql+asyncpg://…")`, `async_sessionmaker` and `AsyncSession`.
- The **ORM models** (`infrastructure/outbound/persistence/models`, one per file, with their own `Base`) and the **mappers** to domain entities live in the infrastructure layer. The repositories implement the ports of `application`.
- All **repositories inherit from a common base class**, `SqlRepository[TEntity, TModel]`, which manages the **entity type** and the model type, receives the **session** (`AsyncSession`) and provides the common methods to **insert** (`add`), **delete** (`delete`), **query** (`get`, `list_all`) and **update** (`update`).
- Each concrete repository inherits from `SqlRepository` and from the port of its aggregate (which extends the generic `Repository` port), and only provides what is specific: the conversion between model and entity (`_to_entity`, `_to_model`, `_update_model`) and its own queries. If an aggregate must not expose some common operation, it defines a narrower port instead of extending `Repository`.
- Repositories contain no business logic.
- **One session per use case or request** is used. The transaction is delimited in the use case through the `UnitOfWork` port, implemented in infrastructure.
- With the `nexora` framework, the **engine and the sessions** come from `Database` (built with `DatabaseOptions`, whose connection string is read from the configuration and never appears in logs or errors) and the **transaction** from `UnitOfWork`: `async with UnitOfWork(database) as unit:` opens a session, commits if the block ends well and rolls back if it fails, and the repositories of the block share `unit.session`.
- Queries always use bound parameters; SQL is never built by concatenating strings.
- **Alembic** manages all schema changes, in the `migrations/` directory at the root (asynchronous template: `alembic init -t async migrations`). With the framework, `target_metadata` is `BaseModel.metadata` of `nexora.persistence`.
- `migrations/env.py` obtains the database URL from `Settings`, not from `alembic.ini`.
- Autogenerated migrations are **reviewed by hand** before being merged. A migration that has already been merged **is not modified**: a new one is created.
- In CI the migrations are run against an ephemeral PostgreSQL.

Base class and concrete repository:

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

- `aio-pika` is used with a robust connection (`connect_robust`), which reconnects automatically.
- The **consumers** (workers) are inbound adapters in `infrastructure/inbound/workers`; the **publishers** are outbound adapters (they implement a port such as `EventPublisher`) in `infrastructure/outbound/messaging`.
- **Durable** queues and exchanges and **persistent** messages; publishers wait for confirmation (*publisher confirms*).
- **Manual acknowledgement** (`ack`) only after the message has been processed successfully. Messages that cannot be processed go to a **dead-letter queue** and are not requeued indefinitely.
- Consumers are **idempotent**: processing the same message twice does not produce duplicate effects.
- The message body is JSON in `camelCase` (section 8). To maintain consistency between the database and messages, the *transactional outbox* pattern is recommended.

### 10.6 HTTP clients

- `httpx.AsyncClient` is used, created once per application (in the `lifespan` or the composition root) and reused.
- Every call carries an **explicit timeout**. Retries, with *backoff*, only on idempotent operations.
- Each integration is encapsulated in an outbound adapter (`infrastructure/outbound/http_clients`) that implements a port and translates HTTP errors into application exceptions.

### 10.7 Logging

Configuration:

- The standard `logging` module is used, with one logger per module declared at module level: `logger = logging.getLogger(__name__)`. It is used in **all layers**, including the domain (`logging` is part of the standard library).
- Logging is **configured only once**, at the entry point (`logging.config.dictConfig`). The level is taken from a configuration key (`logLevel`, `INFO` by default); the format may be text locally and JSON in deployed environments.
- Messages **in English**, with deferred formatting and `key=value` pairs (`logger.info("Order cancelled: id=%s", order_id)`), never with f-strings.
- Each request or message carries a **correlation identifier**, propagated with `contextvars`.
- Secrets, credentials and personal data are **not logged**. Identifiers are logged, not whole objects.

Traces in methods:

Methods with behaviour (business rules, control flow, I/O) leave **log traces with different severities**, so that from the logs it is possible to reconstruct **where the execution goes through, which business rules are applied and what result is obtained**. Properties, special methods and trivial methods (accessors or one-line delegations) are exempt.

| Severity | What is logged | Example |
|---|---|---|
| `DEBUG` | **Execution flow**: entry to a method with its relevant identifiers and parameters, branches and decisions, intermediate steps and calculated values | `Adding item to order: id=%s sku=%s` |
| `INFO` | **Business milestones and results**: business rule applied successfully, state change, operation completed | `Order cancelled: id=%s` |
| `WARNING` | **Abnormal but controlled situations**: business rule violated or request rejected, retries, use of default values or of alternative mechanisms | `Business rule violated (order must be pending): id=%s status=%s` |
| `ERROR` | **Failure of an operation**: unexpected exception or integration error, with the exception traceback (`logger.exception`) | `Payment gateway call failed: orderId=%s` |
| `CRITICAL` | **The application cannot continue**: start-up failure or loss of an essential resource | `Database unavailable, shutting down` |

What must be deducible from the traces:

- **Where the execution goes through**: which method and which branch are executed (the logger identifies the module and the message, the action).
- **Which business rule is executed**: the rule is named in the message, whether it is satisfied or violated.
- **Result**: what has been returned, decided or modified.
- **Context**: the identifiers of the entities involved.

Rules:

- The **flow** is traced at `DEBUG` and the **milestones and results** at `INFO`; in deployed environments the default level is `INFO`, and `DEBUG` is enabled with the configuration key `logLevel`, without changing the code.
- The arguments of the traces do not perform costly calculations; if necessary, they are guarded with `logger.isEnabledFor(logging.DEBUG)`.
- Expected exceptions (business rules) are logged as `WARNING` **where they are detected**; the centralised handlers of the inbound adapters only log unexpected exceptions as `ERROR`. The same exception is not logged and re-raised in several layers.
- There is no automatic check that every method has traces: it is verified in the PR review.

### 10.8 Security

- **Authentication**: delegated to an external identity provider (OIDC); the application does not store passwords. The API **validates the JWT on every request** with `PyJWT`: signature with the provider's public keys (JWKS), issuer (`iss`), audience (`aud`), expiry (`exp`) and algorithms fixed in the configuration; an invalid token gets a `401` with no details. Key download is asynchronous (`httpx.AsyncClient`) and the issuer, audience and keys URL come from the configuration.
- **Deny by default**: routers are registered with an authentication dependency (`include_router(..., dependencies=[Depends(authenticate)])`); only the public endpoints (health) are registered without it.
- **Authorization (RBAC)**: the inbound adapter converts the token roles into **permissions** (`orders:cancel`) and builds a `Principal` (an immutable application-layer object with no framework dependencies) that travels in the command or query. The use case **requires the permission** and **checks object ownership**: that the resource belongs to the caller or that the caller holds the corresponding `:any` permission. If the resource does not exist or is not accessible, the response is the same (`404`).
- **Inputs and outputs**: schemas with maximum lengths and ranges (`max_length`, `le`), pagination with a maximum and responses with only the necessary properties. SQL only with bound parameters; no `pickle`, `eval`, `exec` or unsafe `yaml.load` on external data.
- **CORS**: explicit list of origins loaded from the configuration; never `*` with credentials.
- **Errors**: centralised handlers return generic messages and the correlation identifier, with no stack traces or internal details.
- **Secrets**: encrypted in JSON files or in the `settings` table and read with `get_secret`; never in plain environment variables (except the bootstrap exception of section 9), the code, the repository or the logs; different database accounts to run the application and to run migrations.
- **Security events** (failed authentication, denied access, permission changes) are logged with their severity and the correlation identifier, with no tokens or personal data.
- **Analysis**: the `ruff` security rules (`S`), `pip-audit` for dependencies and `gitleaks` for secrets (section 12).

## 11. Tests

- `pytest` is used with `pytest-asyncio` (`asyncio_mode = "auto"`) and `pytest-cov` to measure coverage.
- Three levels of tests are recommended:

| Level | What it tests | Recommendation |
|---|---|---|
| **Unit** | Domain and use cases (and, in infrastructure, pieces without I/O such as mappers or schemas), using fakes of the ports; no network, database or real clock. | Recommended, with a **minimum coverage of 80%** |
| **Integration** | Adapters against real, ephemeral PostgreSQL and RabbitMQ (Docker containers), and the API with `httpx.AsyncClient` over the ASGI application. | Recommended |
| **End-to-end (e2e)** | Complete flows against the running application and its real dependencies, from the entry point (HTTP, gRPC or message) to the observable result. | Recommended |

- The structure of `tests/` **mirrors the layers** for unit tests: `tests/domain`, `tests/application`, `tests/infrastructure`. Integration tests are in `tests/integration` and e2e tests in `tests/e2e`, marked with `@pytest.mark.integration` and `@pytest.mark.e2e` (for example, with a module-level `pytestmark`). Test doubles (in-memory implementations of the ports) are in `tests/fakes`, one per file.
- Tests are written as **functions** `test_<behaviour>` with the *arrange / act / assert* structure. If they are grouped in a class, one class per file.
- Tests must be **independent and repeatable**: they do not depend on execution order or on prior data.
- Tests (unit, integration and e2e) **are always run inside Docker containers**, both locally and in CI, with the same image and the same versions of Python and of the external dependencies (PostgreSQL, RabbitMQ…). Dependencies are started as ephemeral containers (for example, with Docker Compose or `testcontainers`) and destroyed afterwards; tests are not run against services installed on the machine or against shared environments.

### Running in containers

Example image and `docker-compose.test.yml` for the tests. External services are ephemeral and use the same version as in production:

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

Tests are launched with `docker compose` and, when they finish, the containers and their volumes are destroyed:

```bash
docker compose -f docker-compose.test.yml run --rm tests pytest
docker compose -f docker-compose.test.yml run --rm tests pytest -m integration --no-cov
docker compose -f docker-compose.test.yml run --rm tests pytest -m e2e --no-cov
docker compose -f docker-compose.test.yml down -v
```

e2e tests add a service with the application's own image, which `tests` depends on. The credentials in the example are fictitious and valid only for the test environment (see the security guide).

### Coverage

- Unit test coverage must be at least **80%** over the code of the three layers (`domain`, `application`, `infrastructure`); it is measured with `pytest-cov` and includes branch coverage.
- The configuration above runs only the unit tests by default (it excludes those marked `integration` and `e2e`, which need external services) and makes the run fail if coverage drops below 80% (`fail_under`).
- Integration and e2e tests are run explicitly (`pytest -m integration --no-cov`, `pytest -m e2e --no-cov`), in CI and whenever adapters or complete flows are modified; they do not count towards the coverage threshold.
- The percentage is a minimum, not a goal: tests that verify business rules and error cases take priority over those that merely walk through lines.

## 12. Verification

These checks are run locally before opening a PR and in CI; if any of them fails, the change is not merged:

```bash
.venv/bin/black --check .
.venv/bin/ruff check .
.venv/bin/mypy .
.venv/bin/lint-imports
.venv/bin/pytest
.venv/bin/pip-audit
gitleaks detect --source . --redact
```

The `pytest` run includes the unit and architecture tests and checks the minimum coverage of 80%. Integration and e2e tests, which are recommended, are run separately (see section 11).

| Tool | What it checks |
|---|---|
| `black` | Code formatting |
| `ruff` | PEP 8, imports, docstrings, common errors, annotations, asyncio and logging best practices, and security rules |
| `mypy` | Static typing (strict mode) |
| `import-linter` | Dependencies between layers and use of frameworks |
| `pytest` | Unit and architecture tests, and minimum coverage of 80% (integration and e2e tests are run with `-m integration` and `-m e2e`) |
| `pip-audit` | Dependencies with known vulnerabilities (fails on high or critical severity) |
| `gitleaks` | Secrets in the code and in the history |

## 13. Summary of restrictions

| Action | Allowed |
|---|---|
| Using the system or user Python, or installing packages globally | ❌ |
| Committing `.venv/` or `.env` files with real values | ❌ |
| `domain` or `application` importing frameworks or drivers | ❌ |
| `domain` depending on `application` or `infrastructure`, or `application` on `infrastructure` | ❌ |
| Business logic in inbound adapters | ❌ |
| API endpoints, including technical ones (health and Swagger), outside the `/api/v<version>/<path>` pattern | ❌ |
| SQL repository that does not inherit from the common base class `SqlRepository` | ❌ |
| A repository named in the singular (`OrderRepository`) or a model named in the plural (`OrdersModel`) | ❌ |
| Exposing domain entities in JSON, messages or ORM | ❌ |
| Two or more types in the same file | ❌ |
| `__init__.py` without a docstring, with logic or with wildcard imports | ❌ |
| Altering the order of class members | ❌ |
| Blocking code inside the event loop | ❌ |
| API endpoints defined with a synchronous `def` instead of `async def` | ❌ |
| Exposing to the network names (JSON, path or query parameters, forms, paths, custom headers) in a format other than `camelCase`, or mapping keys that do not match properties | ❌ |
| Reading environment variables or configuration sources outside `Settings` | ❌ |
| `print`, or logging secrets or personal data | ❌ |
| Methods with behaviour without logging traces | ❌ |
| Public classes, properties or methods without documentation, or documented in a language other than English | ❌ |
| Source code (identifiers, comments, exceptions, log messages, tests, database schema) written in a language other than English | ❌ |
| Endpoints without authentication and authorization, except explicitly declared public ones | ❌ |
| Accessing a resource by its identifier without checking that it belongs to the caller | ❌ |
| Secrets in the code, the repository or the logs, or CORS with `*` and credentials | ❌ |
| Returning stack traces or internal details in error responses | ❌ |
| Merging changes without passing `black`, `ruff`, `mypy`, `import-linter`, `pytest`, `pip-audit` and `gitleaks` | ❌ |
| Running tests outside Docker containers (on the local machine or against shared services) | ❌ |

## 14. Quick checklist

**When creating a project**
- [ ] Virtual environment `.venv/` at the root, ignored by git.
- [ ] `pyproject.toml` with dependencies, `requires-python` and tool configuration.
- [ ] Directories `domain/`, `application/`, `infrastructure/` and `tests/` at the root, all with `__init__.py`.
- [ ] `import-linter` contracts configured.
- [ ] `.env.example` (bootstrap and non-secret variables) and `Settings` built with `ConfigurationBuilder`.

**Before opening a PR**
- [ ] `black`, `ruff`, `mypy`, `lint-imports`, `pytest`, `pip-audit` and `gitleaks` pass.
- [ ] One type per file and `__init__.py` updated (`__all__` sorted).
- [ ] Class member order respected (special, properties, methods; alphabetical, public first).
- [ ] Dependencies between layers correct; use cases depend on ports.
- [ ] Use cases modelled with commands and queries; queries do not modify state.
- [ ] Repositories inherit from `SqlRepository`; DTOs, models and entities reuse information with base classes or composition.
- [ ] Repositories are named in the plural (`OrdersRepository`) and models in the singular (`OrderModel`).
- [ ] Everything exposed to the network (JSON, path and query parameters, forms, paths) in `camelCase`, with its own schemas in the adapters.
- [ ] API: all endpoints (and their dependencies) are `async def`.
- [ ] API: paths follow the `/api/v<version>/<path>` pattern; an incompatible change creates a new version.
- [ ] API: the Swagger portal is enabled by environment variable and is available in pre-production environments.
- [ ] No direct reads of `os.environ`, no blocking in the event loop, no secrets in logs.
- [ ] Methods with behaviour have `DEBUG`/`INFO`/`WARNING`/`ERROR` traces that make it possible to follow the flow, the business rules applied and the results.
- [ ] Public classes, properties and methods documented in English (Google-style docstrings).
- [ ] Source code, comments, exceptions, logs, tests and database schema written in English.
- [ ] Security: authenticated and authorized endpoints (permission and object ownership), inputs validated with limits and generic errors.
- [ ] New or updated unit tests, with total coverage ≥ 80%.
- [ ] Tests run in Docker containers (application and dependencies), locally and in CI.
- [ ] Integration and e2e tests added or updated when the change affects adapters or complete flows (recommended).
