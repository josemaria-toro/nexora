# Guía de documentación de proyectos

Esta guía define qué documentación debe tener cada proyecto, dónde se guarda, qué contiene como mínimo y cómo se mantiene actualizada.

> [English version](english.md)

## 1. Resumen

Cada proyecto dispone de **un documento de proyecto**, disponible en **inglés y en español**, que contiene como mínimo estas secciones:

| # | Sección | Para qué sirve |
|---|---|---|
| 1 | Contexto y objetivos | Entender por qué existe el proyecto y qué debe conseguir |
| 2 | Diagrama de arquitectura | Ver el sistema completo y su entorno de un vistazo |
| 3 | Diagrama de componentes | Conocer las piezas internas y cómo se relacionan |
| 4 | Diagrama de clases | Conocer el modelo de dominio y las clases principales |
| 5 | Ejemplos de uso | Empezar a usar el proyecto rápidamente |
| 6 | Configuraciones | Saber qué se puede configurar y cómo |
| 7 | Casos de uso y diagramas de secuencia | Entender el comportamiento paso a paso |
| 8 | Integración con otros sistemas | Conocer las dependencias externas y los contratos |
| 9 | Entornos disponibles | Saber dónde está desplegado cada entorno y cómo acceder |
| 10 | Generación de artefactos | Poder construir el proyecto de forma reproducible |
| 11 | Despliegue | Poder desplegar, verificar y revertir |
| 12 | Registro de cambios | Conocer qué ha cambiado en cada versión |

Reglas de oro:

1. Todo proyecto tiene su documento de proyecto desde el primer commit de `main`/`develop`.
2. El documento existe en **inglés y español** y ambas versiones se mantienen **sincronizadas**.
3. Los diagramas se escriben **como código** (Mermaid), no como imágenes.
4. La documentación se actualiza **en el mismo PR** que el cambio que la afecta.
5. Nunca se incluyen secretos (contraseñas, tokens, claves) en la documentación.
6. Cada release (merge a `main`) actualiza el registro de cambios con la versión de la etiqueta correspondiente.

Convenciones que esta guía da por supuestas en los proyectos:

- Existen dos ramas permanentes: `main` (versión desplegada en producción) y `develop` (versión desplegada en desarrollo). Los cambios entran en `develop` mediante merge o PR desde ramas temporales `feature/*`, `bug/*` y `chore/*`; `main` solo recibe cambios de ramas `release/*` (creadas desde `develop`) o `hotfix/*` (creadas desde `main`), nunca directamente de `develop`, y ambas se incorporan también a `develop`. Las ramas temporales se eliminan al integrarse.
- Cada merge a `main` genera una etiqueta SemVer `v<major>.<minor>.<revision>`.
- Los commits y los PRs siguen *Conventional Commits* y, junto con los nombres de rama (solo ASCII en minúscula, números y guiones) y los mensajes de etiquetas, se escriben en inglés.

## 2. Ubicación, nombre e idiomas

```
<repository>/
├── README.md                  # breve: qué es el proyecto + enlaces a la documentación
└── docs/
    ├── project.en.md          # documento de proyecto (inglés)
    └── project.es.md          # documento de proyecto (español)
```

- `README.md` contiene como máximo el nombre, una descripción de un párrafo, el comando para empezar y enlaces a `docs/project.en.md` y `docs/project.es.md`. No duplica contenido del documento de proyecto.
- Los nombres de fichero van en inglés, en minúscula y con sufijo de idioma (`.en.md`, `.es.md`).
- Ambas versiones tienen **la misma estructura de secciones y el mismo orden**, de modo que se pueden comparar fácilmente.
- Cada versión enlaza a la otra al inicio del documento.
- **Si hay discrepancia, la versión en inglés es la de referencia.** Es la misma lengua que, por convención, se usa en ramas, commits y PRs.
- Los identificadores (nombres de clases, componentes, claves de configuración, endpoints, comandos) **no se traducen** en ninguna versión; solo se traduce el texto explicativo.
- Si el proyecto necesita más detalle (runbooks, ADRs, contratos de API extensos), puede añadir más ficheros bajo `docs/`, pero el documento de proyecto sigue siendo el punto de entrada y los enlaza.

## 3. Cabecera del documento

Todo documento de proyecto empieza con un título y una tabla de metadatos:

| Campo | Contenido |
|---|---|
| Proyecto | Nombre |
| Responsable | Equipo o persona de contacto |
| Repositorio | URL |
| Estado | `En desarrollo`, `Producción`, `Obsoleto`… |
| Última versión | Última etiqueta publicada (`v1.2.0`) |
| Última actualización | Fecha (ISO 8601: `AAAA-MM-DD`) |

## 4. Contenido mínimo por sección

### 4.1 Contexto y objetivos

Contenido mínimo:

- **Contexto**: problema o necesidad de negocio que origina el proyecto.
- **Objetivos**: qué debe conseguir, preferiblemente medibles.
- **Alcance**: qué incluye y qué **no** incluye.
- **Usuarios y actores**: quién lo usa o interactúa con él.
- **Glosario**: términos de dominio o siglas que no sean obvias.
- **Restricciones y supuestos**: técnicas, legales, de plazos, etc.

### 4.2 Diagrama de arquitectura

Vista de **alto nivel** del sistema en su entorno: usuarios, el proyecto como unidad, sus almacenes de datos principales y los sistemas externos con los que se comunica.

- Un diagrama general, más una breve descripción en texto de cada elemento y de las decisiones de arquitectura relevantes (estilo, tecnologías clave, motivos).
- Indicar el sentido y el protocolo de las comunicaciones.
- Se recomienda usar los niveles 1 (contexto) y 2 (contenedores) del [modelo C4](https://c4model.com/) como referencia conceptual.

Ejemplo:

```mermaid
flowchart LR
    user([Usuario]) --> web[Aplicación web]
    web -->|HTTPS / JSON| api[Orders API]
    api --> db[(PostgreSQL)]
    api --> broker{{Message broker}}
    api -.->|HTTPS| pay[Pasarela de pagos]
```

### 4.3 Diagrama de componentes

Vista **interna** de cada unidad desplegable relevante: módulos o componentes, sus responsabilidades y las dependencias entre ellos.

- Un diagrama por unidad desplegable (o uno con subgrafos si es pequeño).
- Una tabla o lista con la responsabilidad de cada componente.
- Indicar qué componentes hablan con sistemas externos o almacenes de datos.

Ejemplo:

```mermaid
flowchart TB
    subgraph api["Orders API"]
        controller[OrderController] --> service[OrderService]
        service --> repository[OrdersRepository]
        service --> client[PaymentClient]
    end
    repository --> db[(PostgreSQL)]
    client --> pay[Pasarela de pagos]
```

### 4.4 Diagrama de clases

Modelo de **dominio** y clases principales: atributos y métodos relevantes, y relaciones (asociación, composición, herencia, dependencia) con su cardinalidad.

- No hace falta diagramar todas las clases: solo las del dominio y las que ayudan a entender el diseño.
- Si el sistema es grande, un diagrama por módulo o contexto delimitado.
- Si el proyecto no es orientado a objetos, usar el equivalente (modelo de datos, tipos, entidades) y decirlo explícitamente.

Ejemplo:

```mermaid
classDiagram
    class Order {
        +UUID id
        +OrderStatus status
        +addItem(item) void
        +total() Money
    }
    class OrderItem {
        +String sku
        +int quantity
    }
    class OrderStatus {
        <<enumeration>>
        PENDING
        PAID
        CANCELLED
    }
    Order "1" *-- "*" OrderItem : contains
    Order --> OrderStatus
```

### 4.5 Ejemplos de uso

Ejemplos **reales y ejecutables** que permitan empezar rápido:

- Cómo arrancar el proyecto en local (requisitos y comandos).
- Ejemplos representativos según el tipo de proyecto: llamadas a la API (petición y respuesta), comandos de CLI con su salida, o uso de la librería en código.
- Cada ejemplo indica claramente qué hace y qué resultado se espera.
- Los ejemplos deben **probarse** cuando cambien las interfaces. Usar datos ficticios, nunca datos reales.

### 4.6 Configuraciones

Referencia completa de la configuración del proyecto, en forma de tabla:

| Clave | Descripción | Tipo | Valor por defecto | Obligatoria | Origen |
|---|---|---|---|---|---|
| `database:url` | URL de conexión a la base de datos | string | — | Sí | Entorno (`ORDERS_DATABASE__URL`) |
| `http:port` | Puerto de escucha | int | `8080` | No | Fichero JSON |
| `database:password` | Contraseña de la base de datos (secreto) | string | — | Sí | Base de datos (tabla `settings`, cifrada) |

- La clave es la del proveedor de configuración, con la forma `<sección>:<clave>` en `camelCase` (puede añadirse el nombre de la variable de entorno). Indicar el **origen** de cada valor (entorno, fichero JSON o base de datos, según la precedencia de la guía de Python) y en qué entornos cambia.
- Los valores **secretos no se documentan**: se indica su nombre y de dónde se obtienen (por ejemplo, "gestor de secretos, ruta `…`"), nunca su valor.
- Documentar perfiles o *feature flags* si los hay.

### 4.7 Casos de uso y diagramas de secuencia

Cada caso de uso relevante se describe con esta plantilla y se acompaña de **al menos un diagrama de secuencia**:

| Campo | Contenido |
|---|---|
| ID y nombre | `UC-01 Crear pedido` |
| Actores | Quién interviene (usuario, sistema externo…) |
| Precondiciones | Qué debe cumplirse antes |
| Flujo principal | Pasos numerados |
| Flujos alternativos y errores | Variantes y cómo se gestionan |
| Postcondiciones | Estado resultante |

Ejemplo de diagrama de secuencia:

```mermaid
sequenceDiagram
    actor User as Usuario
    participant API as Orders API
    participant DB as Base de datos
    participant Pay as Pasarela de pagos
    User->>API: POST /orders
    API->>DB: guardar pedido (PENDING)
    API->>Pay: solicitar pago
    Pay-->>API: pago confirmado
    API->>DB: actualizar pedido (PAID)
    API-->>User: 201 Created
```

Los participantes del diagrama deben coincidir con los componentes y sistemas de las secciones 2 y 3.

### 4.8 Integración con otros sistemas

Una fila por cada sistema con el que se integra el proyecto:

| Sistema | Sentido | Protocolo / formato | Autenticación | Contrato | Contacto | Comportamiento ante fallo |
|---|---|---|---|---|---|---|
| Pasarela de pagos | Saliente | HTTPS / JSON | OAuth2 client credentials | Enlace a OpenAPI | Equipo de pagos | Reintentos con *backoff*; el pedido queda `PENDING` |

- Enlazar siempre el **contrato** (OpenAPI, esquema de eventos, WSDL…) en lugar de copiarlo.
- Indicar límites relevantes (cuotas, SLAs, ventanas de mantenimiento).
- Un proyecto sin integraciones lo indica explícitamente ("Sin integraciones externas").

### 4.9 Entornos disponibles

| Entorno | Propósito | Rama / versión desplegada | URL | Acceso | Responsable |
|---|---|---|---|---|---|
| Desarrollo | Integración continua de cambios | `develop` | `https://dev.example.com` | Equipo de desarrollo | Equipo |
| Producción | Uso real | `main` (última etiqueta `v<x.y.z>`) | `https://example.com` | Usuarios finales | Equipo |

- La rama `develop` se despliega en el entorno de desarrollo y la rama `main` en producción. Si existen más entornos (pruebas, preproducción…), se documentan igualmente.
- Indicar cómo solicitar acceso, qué datos hay en cada entorno (reales, anonimizados, sintéticos) y las diferencias relevantes entre entornos.

### 4.10 Generación de artefactos

Todo lo necesario para construir el proyecto **de forma reproducible**:

- **Requisitos**: herramientas y versiones (SDK, compilador, gestor de paquetes, Docker…).
- **Pasos de construcción**: comandos exactos para compilar, ejecutar los tests y empaquetar. Las pruebas se ejecutan en contenedores Docker, por lo que se documenta el comando exacto (por ejemplo, `docker compose run`).
- **Artefactos generados**: tipo (JAR, imagen de contenedor, paquete…), nombre, y cómo se versionan. La versión de los artefactos de producción coincide con la etiqueta `v<major>.<minor>.<revision>` de `main`; los construidos desde `develop` no llevan etiqueta de release y se identifican por el commit (por ejemplo, `develop-<short-sha>`).
- **Dónde se publican**: registro o repositorio de artefactos.
- **Pipeline de CI**: qué etapas ejecuta y qué dispara cada una.
- Integridad, si aplica: firmas, *checksums*, SBOM.

### 4.11 Despliegue

Cómo se lleva un artefacto a cada entorno:

- **Proceso por entorno**: manual o automatizado, quién puede ejecutarlo y qué lo dispara (merge a `develop`, merge a `main`/etiqueta…).
- **Pasos ordenados**: incluidas migraciones de base de datos y cambios de configuración.
- **Requisitos de infraestructura** y dependencias necesarias antes de desplegar.
- **Verificación posterior**: comprobaciones de salud y pruebas de humo que confirman que el despliegue ha ido bien.
- **Reversión (*rollback*)**: cómo volver a la versión anterior y cuándo hacerlo.
- Un diagrama del pipeline de despliegue es recomendable.

### 4.12 Registro de cambios

Se sigue el formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/), con versiones [SemVer](https://semver.org/lang/es/) que coinciden con las etiquetas de `main`.

```markdown
## [Unreleased]

### Added
- Soporte de pago con tarjeta.

## [1.2.0] - 2026-12-02

### Added
- Login con OAuth.

### Fixed
- Cobro duplicado al reintentar un pago.

[Unreleased]: https://example.com/repo/compare/v1.2.0...HEAD
[1.2.0]: https://example.com/repo/compare/v1.1.0...v1.2.0
```

- Las versiones se ordenan de la más reciente a la más antigua y llevan fecha ISO 8601.
- Categorías: `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`.
- Las entradas están escritas para **personas** (qué cambia para quien usa o mantiene el proyecto), no son un volcado de `git log`.
- Los cambios incompatibles se marcan con `**BREAKING**` al inicio de la entrada.

Correspondencia con Conventional Commits:

| Commit | Categoría del registro |
|---|---|
| `feat` | `Added` |
| `fix` | `Fixed` |
| `perf`, `refactor` (si afecta a quien usa el proyecto) | `Changed` |
| `!` o `BREAKING CHANGE` | `Changed` o `Removed`, marcado `**BREAKING**` |
| Corrección de vulnerabilidades | `Security` |
| `docs`, `style`, `test`, `build`, `ci`, `chore` | Normalmente no se registran |

## 5. Diagramas como código

- Se escriben en **[Mermaid](https://mermaid.js.org/)** dentro de bloques ```` ```mermaid ````, que GitHub, GitLab y la mayoría de visores de Markdown renderizan directamente.
- Ventajas: se versionan, se revisan en el PR y se comparan en el diff.
- Tipos a usar: `flowchart` (arquitectura y componentes), `classDiagram` (clases) y `sequenceDiagram` (secuencias).
- Si se necesita otra herramienta (PlantUML, draw.io, etc.), el **fichero fuente** se versiona junto a la imagen exportada, y la imagen no se actualiza sin actualizar la fuente.
- Cada diagrama lleva un título o un párrafo introductorio y no se deja sin explicación.
- Mantenerlos legibles: un diagrama debe caber en una pantalla; si crece, se divide.
- Los textos de los diagramas se traducen en cada versión del documento; los identificadores no.

## 6. Mantenimiento

### Cuándo se actualiza

| Cambio | Secciones a revisar |
|---|---|
| Nueva funcionalidad o caso de uso | 4, 5, 7 y, si procede, 2, 3 y 8 |
| Cambio de modelo o clases | 4 |
| Cambio de componentes o arquitectura | 2 y 3 |
| Nueva clave o cambio de configuración | 6 |
| Nueva integración o cambio de contrato | 8 y 7 |
| Nuevo entorno o cambio de acceso | 9 |
| Cambio de herramientas, build o pipeline | 10 y 11 |
| Cualquier cambio visible para usuarios | 12 (`Unreleased`) |

### Flujo con las ramas

- La documentación se modifica **en la misma rama y el mismo PR** (o merge, si no hay remoto) que el cambio de código, y ambos idiomas a la vez.
- Los cambios que solo afectan a la documentación van en una rama `chore/*` (por ejemplo, `chore/update-architecture-diagram`) desde `develop`, como cualquier otra rama temporal.
- Cada PR con cambios visibles añade su entrada en `## [Unreleased]` del registro de cambios.
- **Release (`develop` → `main`)**: el paso a producción se hace siempre desde una rama temporal `release/<x-y-z>` creada desde `develop` (por ejemplo, `release/1-2-0` para `v1.2.0`; los nombres de rama no admiten puntos). **En esa rama** se actualizan la versión y el registro de cambios (se renombra `Unreleased` a la nueva versión con su fecha y se añade un nuevo `Unreleased` vacío), la cabecera y los enlaces del documento, el resto de la documentación afectada y cualquier fichero que declare la versión del proyecto. La rama se incorpora a `main` (donde se crea la etiqueta `v<x.y.z>`) y también a `develop`, de modo que ambas ramas conservan el registro de cambios actualizado. La versión se calcula con SemVer según los commits incluidos desde la última etiqueta.
- **Hotfix**: la documentación, el registro de cambios y la versión se actualizan en la propia rama `hotfix/*` (con la nueva versión de revisión), y la rama se incorpora a `main` y a `develop`. Al sincronizarla con `develop` se resuelve el posible conflicto, dejando `Unreleased` arriba y la entrada del hotfix debajo.
- Los mensajes de commit de documentación usan el tipo `docs` (por ejemplo, `docs(changelog): add v1.2.0 entry`).

### Revisión en el PR

- [ ] Los cambios que afectan a la documentación la actualizan en el mismo PR.
- [ ] Las versiones en inglés y en español tienen el mismo contenido y estructura.
- [ ] Los diagramas se renderizan correctamente y reflejan el código.
- [ ] Los ejemplos de uso siguen funcionando.
- [ ] No hay secretos ni datos reales en la documentación.
- [ ] El registro de cambios incluye el cambio, si es visible para quien usa el proyecto.

## 7. Resumen de restricciones

| Acción | Permitida |
|---|---|
| Proyecto sin documento de proyecto | ❌ |
| Documento en un solo idioma | ❌ |
| Cambiar el código sin actualizar la documentación afectada | ❌ |
| Actualizar un idioma sin actualizar el otro | ❌ |
| Diagramas solo como imagen, sin fuente | ❌ |
| Incluir secretos o datos reales en la documentación | ❌ |
| Merge a `main` sin actualizar el registro de cambios | ❌ |
| Traducir identificadores (clases, claves, comandos) | ❌ |

## 8. Plantilla

Copiar en `docs/project.es.md` y `docs/project.en.md` (en este último, con los títulos traducidos según la versión en inglés de esta guía).

````markdown
# <Nombre del proyecto>

> English version: [project.en.md](project.en.md)

| Campo | Contenido |
|---|---|
| Proyecto | <nombre> |
| Responsable | <equipo o contacto> |
| Repositorio | <url> |
| Estado | <En desarrollo / Producción / Obsoleto> |
| Última versión | <vX.Y.Z> |
| Última actualización | <AAAA-MM-DD> |

## 1. Contexto y objetivos

### Contexto
### Objetivos
### Alcance
### Usuarios y actores
### Glosario
### Restricciones y supuestos

## 2. Diagrama de arquitectura

```mermaid
flowchart LR
    user([Usuario]) --> system[Sistema]
```

## 3. Diagrama de componentes

```mermaid
flowchart TB
    a[Componente A] --> b[Componente B]
```

| Componente | Responsabilidad |
|---|---|
| | |

## 4. Diagrama de clases

```mermaid
classDiagram
    class Entity
```

## 5. Ejemplos de uso

## 6. Configuración

| Clave | Descripción | Tipo | Valor por defecto | Obligatoria | Origen |
|---|---|---|---|---|---|
| | | | | | |

## 7. Casos de uso

### UC-01 <Nombre>

| Campo | Contenido |
|---|---|
| Actores | |
| Precondiciones | |
| Flujo principal | |
| Flujos alternativos y errores | |
| Postcondiciones | |

```mermaid
sequenceDiagram
    actor User as Usuario
    participant S as Sistema
    User->>S: petición
    S-->>User: respuesta
```

## 8. Integración con otros sistemas

| Sistema | Sentido | Protocolo / formato | Autenticación | Contrato | Contacto | Comportamiento ante fallo |
|---|---|---|---|---|---|---|
| | | | | | | |

## 9. Entornos disponibles

| Entorno | Propósito | Rama / versión desplegada | URL | Acceso | Responsable |
|---|---|---|---|---|---|
| Desarrollo | | `develop` | | | |
| Producción | | `main` | | | |

## 10. Generación de artefactos

### Requisitos
### Pasos de construcción
### Artefactos generados
### Pipeline de CI

## 11. Despliegue

### Proceso por entorno
### Pasos
### Verificación posterior
### Reversión (rollback)

## 12. Registro de cambios

## [Unreleased]

### Added
- 

[Unreleased]: <url>/compare/<última-etiqueta>...HEAD
````
