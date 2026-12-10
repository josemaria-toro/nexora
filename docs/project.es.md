# nexora

> English version: [project.en.md](project.en.md)

| Campo | Contenido |
|---|---|
| Proyecto | nexora |
| Responsable | José María Toro |
| Repositorio | https://github.com/josemaria-toro/nexora |
| Estado | En desarrollo |
| Última versión | Ninguna publicada todavía |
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

El comportamiento de cada componente se describe en su especificación de OpenSpec (`openspec/specs/`); esta sección se completa con las clases principales a medida que se archivan las especificaciones.

```mermaid
classDiagram
    class BaseError
    class ConfigurationBuilder
    class ConfigurationProvider
    class Database
    class UnitOfWork
    ConfigurationBuilder --> ConfigurationProvider : builds
    UnitOfWork --> Database : uses
```

## 5. Ejemplos de uso

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

Los ejemplos de cada componente se añaden junto con su documentación.

## 6. Configuración

El framework no lee configuración por sí mismo; cada producto construye sus ajustes con `nexora.configuration`. Las claves que usan los componentes se documentan en sus especificaciones.

| Clave | Descripción | Tipo | Valor por defecto | Obligatoria | Origen |
|---|---|---|---|---|---|
| — | El framework no define claves propias | — | — | — | — |

## 7. Casos de uso

### UC-01 Construir la configuración de un producto

| Campo | Contenido |
|---|---|
| Actores | Desarrollador de producto |
| Precondiciones | El producto define el prefijo de sus variables de entorno y sus fuentes |
| Flujo principal | 1. Crear un `ConfigurationBuilder`. 2. Añadir las fuentes. 3. Construir el proveedor. 4. Leer valores con `get_value` o `get_secret`. |
| Flujos alternativos y errores | Una clave inexistente lanza un error de no encontrado; un valor inválido lanza un error de conversión de tipo |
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
```

### Artefactos generados
Un wheel de Python llamado `nexora-<versión>`. Las versiones de producción coinciden con la etiqueta `v<major>.<minor>.<revision>` de `main`.

### Pipeline de CI
Sin definir todavía.

## 11. Despliegue

La librería se publica como wheel; no hay despliegue en ejecución. La reversión consiste en fijar la versión anterior en el producto que la consume.

## 12. Registro de cambios

## [Unreleased]

### Added
- Estructura inicial del proyecto: guías, configuración de OpenSpec, formularios de issues y empaquetado.

[Unreleased]: https://github.com/josemaria-toro/nexora/commits/develop
