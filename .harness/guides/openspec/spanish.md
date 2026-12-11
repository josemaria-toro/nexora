# Guía de desarrollo con OpenSpec

Esta guía define cómo se usa [OpenSpec](https://github.com/Fission-AI/OpenSpec) para especificar, diseñar, implementar y archivar los cambios de una aplicación: fases del flujo, conformidad del usuario, límites de las especificaciones, gestión de preguntas abiertas y deuda (registrada como tickets), e integración con git.

> [English version](english.md)

## 1. Resumen

El uso de **OpenSpec** (desarrollo guiado por especificaciones) es **recomendado** para el desarrollo de aplicaciones. Cuando se usa, todo cambio sigue el flujo y las reglas de esta guía.

Convenciones asumidas (esta guía no depende de ninguna otra, pero las da por supuestas):

- El repositorio tiene una rama `main` (producción) y una rama `develop` (desarrollo). Los cambios se desarrollan en ramas temporales con prefijo `feature/`, `bug/` o `chore/` (parten de `develop` y se integran en `develop`) o `hotfix/` (parte de `main` y se integra en `main` y en `develop`).
- Los nombres de ramas, commits y PRs se escriben **en inglés**; los mensajes de commit siguen **Conventional Commits**.
- Antes de integrar una rama en su destino, se **sincroniza** con él.
- Si existe un remoto, la integración se hace mediante pull request (PR); si no, con un merge local.

### Terminología

| Término | En esta guía |
|---|---|
| **Especificación** (*change*) | Un cambio propuesto en `openspec/changes/<change-name>/`: contiene `proposal.md`, `design.md`, `tasks.md` y los ficheros de deltas. Es la unidad de trabajo del flujo. |
| **Delta** | Cada operación sobre un requisito dentro de los ficheros `specs/<capability>/spec.md` de una especificación: un requisito **añadido** (`ADDED`), **modificado** (`MODIFIED`), **eliminado** (`REMOVED`) o **renombrado** (`RENAMED`). |
| **Especificación vigente** (*spec*) | El comportamiento actual del sistema, en `openspec/specs/<capability>/spec.md`. Al archivar una especificación, sus deltas se integran aquí. |
| **Pregunta abierta** | Duda sin resolver sobre requisitos, alcance o diseño, registrada en la sección `Open Questions` de `design.md`. |
| **Deuda técnica / funcional** | Trabajo o decisiones aplazados, registrados como un **ticket** en el gestor de incidencias del proyecto (tipo *Debt*, etiqueta `debt`). Nunca se registra en ficheros del repositorio. |

### Fases del flujo

| # | Fase | Objetivo | Resultado |
|---|---|---|---|
| 1 | **Explorar** | Entender el problema, el contexto y las opciones; cerrar los requisitos conversando con el usuario | Alcance acordado (sin ficheros) |
| 2 | **Diseñar** | Elaborar la especificación: propuesta, diseño, tareas y deltas | Especificación aceptada por el usuario |
| 3 | **Implementar** | Realizar las tareas de la especificación | Implementación aceptada por el usuario |
| 4 | **Archivar** | Integrar los deltas en las especificaciones vigentes y cerrar el cambio | Especificación archivada y lista para integrar |

Reglas de oro:

1. Solo puede haber **una especificación abierta** a la vez en el proyecto.
2. Una especificación **no puede tener más de 10 deltas**; si OpenSpec genera más, se avisa al usuario y es él quien decide (sección 4).
3. Para **pasar de una fase a la siguiente** se requiere la **conformidad del usuario**.
4. **No se puede pasar a implementar ni a archivar con preguntas abiertas**: se resuelven o se pasan a la deuda técnica o funcional (un ticket), que no bloquea el cambio de fase.
5. Al empezar, se **pregunta al usuario el idioma** en el que quiere ser respondido (inglés o español); las especificaciones y los diseños se escriben siempre **en inglés**.
6. En **cada exploración** se **ofrece al usuario** explorar un ticket de deuda o un tema nuevo.
7. Cada especificación se trabaja en **su propia rama**, creada al terminar la fase de exploración.
8. Hay **tres commits** por especificación: al aceptarse la propuesta, al aceptarse la implementación y al archivarla.
9. Tras archivar, se **solicita al usuario** que integre la rama (PR si existe remoto); no se integra por cuenta propia.

```mermaid
stateDiagram-v2
    state "Explorar" as Explore
    state "Diseñar" as Design
    state "Implementar" as Implement
    state "Archivar" as Archive
    [*] --> Explore: idioma acordado
    Explore --> Design: conformidad y rama creada
    Design --> Implement: conformidad, sin preguntas abiertas y commit 1
    Implement --> Archive: conformidad, sin preguntas abiertas y commit 2
    Implement --> Design: cambia el diseño
    Archive --> [*]: commit 3 y merge solicitado al usuario
```

## 2. Instalación y estructura

- Se usa **OpenSpec 2.x**. La instalación con npm requiere Node.js 22.20 o superior (`npm install -g @fission-ai/openspec@latest`); existe también un instalador independiente que no requiere Node.js.
- El proyecto se inicializa **una vez** con la integración de Claude Code:

```bash
openspec init --tools claude
```

- `openspec init` crea `openspec/` y los *skills* de OpenSpec para Claude Code (`.claude/skills/`). Se **versionan** tanto `openspec/` como los skills, para que todo el equipo trabaje igual.
- Tras actualizar OpenSpec se ejecuta `openspec update` y se revisan los cambios en el repositorio.

Estructura de `openspec/`:

```
openspec/
├── config.yaml                       # configuración de OpenSpec (esquema spec-driven)
├── specs/                            # especificaciones vigentes (fuente de verdad)
│   └── <capability>/
│       └── spec.md
└── changes/                          # especificaciones abiertas (como máximo una)
    ├── <change-name>/
    │   ├── proposal.md               # por qué y qué cambia
    │   ├── design.md                 # decisiones, riesgos y preguntas abiertas
    │   ├── tasks.md                  # tareas de implementación
    │   └── specs/
    │       └── <capability>/
    │           └── spec.md           # deltas (ADDED / MODIFIED / REMOVED / RENAMED)
    └── archive/                      # especificaciones archivadas
        └── <YYYY-MM-DD>-<change-name>/
```

## 3. Flujo de trabajo

Las fases se apoyan en los *skills* de OpenSpec para Claude Code:

| Fase | Skill de OpenSpec | Comprobaciones principales |
|---|---|---|
| Explorar | `openspec-explore` | No hay ninguna especificación abierta; tema elegido por el usuario (ticket de deuda abierto o nuevo) |
| Diseñar | `openspec-propose` (y `openspec-update-change` para revisarla) | `openspec validate <change-name> --strict`, límite de 10 deltas |
| Implementar | `openspec-apply-change` | Tareas completadas y verificaciones del proyecto |
| Archivar | `openspec-archive-change` | `openspec validate <change-name> --strict`, sin preguntas abiertas |

### 3.1 Inicio: idioma

Antes de empezar la exploración se **pregunta al usuario en qué idioma quiere ser respondido**: inglés o español. Toda la conversación se mantiene en ese idioma. Los artefactos (propuesta, diseño, tareas, deltas, tickets de deuda, ramas, commits y PRs) se escriben en **inglés**, sea cual sea el idioma de la conversación.

### 3.2 Fase 1: explorar

- Se comprueba que **no hay ninguna especificación abierta** (`openspec list --changes` no muestra ninguna). Si la hay, se cierra antes (sección 4).
- **En cada exploración**, antes de empezar, se **solicita al usuario** qué tema quiere explorar. Se le presentan los tickets de deuda abiertos (etiqueta `debt`, por ejemplo `gh issue list --label debt --state open`) con su número, tipo y título, y se le ofrece elegir uno de ellos o explorar **un tema nuevo**. Si no hay tickets de deuda abiertos, solo se le pregunta por el tema nuevo.
- Se conversa con el usuario para cerrar los requisitos: objetivo, alcance, usuarios, integraciones, restricciones y alternativas. Se analiza el código y las especificaciones vigentes (`openspec/specs/`) y se aclaran las ambigüedades en lugar de suponerlas.
- Esta fase **no crea ni modifica ficheros** del proyecto: las preguntas pendientes y las ideas se mantienen en la conversación hasta que existe la rama.
- Las preguntas abiertas **no bloquean** el paso a la fase de diseño.

**Paso a diseño** — con la **conformidad del usuario** se da por finalizada la exploración y entonces:

1. Se acuerda el nombre de la especificación (`<change-name>`, sección 7).
2. Se sincroniza la rama base y se **crea la rama** de la especificación (sección 7).
3. Se registra en la nueva rama lo pendiente de la exploración (preguntas abiertas en `design.md` y, si los hay, los tickets de deuda creados, sección 5).

### 3.3 Fase 2: diseñar

- Con `openspec-propose` se crea `openspec/changes/<change-name>/` con la propuesta (`proposal.md`), el diseño (`design.md`), las tareas (`tasks.md`) y los **deltas** de las especificaciones afectadas. En esta fase **no se escribe código**.
- Se comprueba la especificación:
  - `openspec validate <change-name> --strict` debe pasar sin errores.
  - **Número de deltas**: se cuentan con `openspec show <change-name> --deltas-only` (sección 4). Si hay más de 10, se detiene el trabajo y se avisa al usuario.
- Se revisa la especificación con el usuario; los cambios que pida se aplican con `openspec-update-change` y se vuelve a validar.
- Las dudas que surjan se anotan en la sección `Open Questions` de `design.md` (sección 5).

**Paso a implementar** — se requiere:

1. La especificación **valida** y cumple el límite de deltas (o el usuario ha decidido cómo proceder).
2. **Ninguna pregunta abierta** (todas resueltas o pasadas a deuda, sección 5).
3. La **conformidad del usuario** a la propuesta.

Con la propuesta aceptada se realiza el **commit 1** (sección 7) y se pasa a implementar.

### 3.4 Fase 3: implementar

- Con `openspec-apply-change` se implementan las tareas de `tasks.md` en el orden definido, marcando cada una (`- [x]`) al terminarla. El código sigue las guías de desarrollo del proyecto y se escriben los tests correspondientes.
- Si durante la implementación **cambia el diseño** (un requisito nuevo o distinto, una decisión que no se sostiene), se vuelve a la fase de diseño: se actualiza la especificación, se valida, se comprueba de nuevo el límite de deltas y se pide **nueva conformidad** al usuario antes de continuar.
- Las dudas nuevas se anotan en `Open Questions` (sección 5).
- Al terminar, se ejecutan las **verificaciones del proyecto** (formato, lint, tipado, tests y compilación) y se comprueba que todas las tareas están completadas. Las pruebas se ejecutan **sobre contenedores Docker**, siguiendo la guía de desarrollo del proyecto.

**Paso a archivar** — se requiere:

1. Todas las tareas completadas y las verificaciones del proyecto superadas.
2. **Ninguna pregunta abierta** (todas resueltas o pasadas a deuda).
3. La **conformidad del usuario** a la implementación.

Con la implementación aceptada se realiza el **commit 2** (sección 7) y se pasa a archivar.

### 3.5 Fase 4: archivar

1. Se valida de nuevo la especificación (`openspec validate <change-name> --strict`).
2. Con `openspec-archive-change` (equivale a `openspec archive <change-name> --yes`) los deltas se **integran en `openspec/specs/`** y la especificación se mueve a `openspec/changes/archive/<YYYY-MM-DD>-<change-name>/`. No se usan `--skip-specs` ni `--no-validate`.
3. Se revisa el resultado: las especificaciones vigentes reflejan el comportamiento implementado y `openspec list --changes` ya no muestra ninguna especificación abierta.
4. Se realiza el **commit 3** (sección 7).
5. Se **solicita al usuario** que integre la rama en su destino (sección 7).

## 4. Reglas de las especificaciones

### Una sola especificación abierta

- En `openspec/changes/` (sin contar `archive/`) hay **como máximo una** especificación abierta en todo el proyecto. Se comprueba con `openspec list --changes`.
- Antes de crear una nueva especificación, la anterior debe estar **archivada** (y su rama integrada o pendiente de integrar por el usuario).
- Una especificación abandonada se cierra con la **conformidad del usuario** eliminando su directorio en `openspec/changes/` y su rama; no se deja abierta.
- Cada especificación vive en **una rama propia** y cada rama contiene **una sola especificación**.

### Máximo de 10 deltas

- Una especificación contiene **como máximo 10 deltas** (sección 1, «Terminología»). El límite mantiene los cambios pequeños, revisables y fáciles de integrar.
- El número de deltas se comprueba **cuando OpenSpec ha elaborado la especificación** (fase de diseño) y tras cada revisión de la misma. Se cuentan con `openspec show <change-name> --deltas-only`.
- Si hay **más de 10**, se **avisa al usuario** indicando el número y la lista de deltas, y no se continúa hasta que decida entre:

| Opción | Qué ocurre |
|---|---|
| **Continuar** | Se mantiene la especificación tal cual. La excepción queda anotada en `design.md` (sección `Decisions`: número de deltas y aceptación del usuario). |
| **Redefinir** la especificación | Se reduce o se divide el alcance. Lo que queda fuera se aborda en especificaciones posteriores, una a una. |
| **Pasar deltas a deuda** | Los deltas elegidos se eliminan de la especificación y se registran como tickets de deuda funcional o técnica (sección 5). |

## 5. Preguntas abiertas y deuda

### Preguntas abiertas

- Toda pregunta sin resolver se registra en la sección `Open Questions` de `design.md`, con su contexto y las opciones conocidas, **en inglés**.
- Una pregunta se **resuelve** cuando el usuario decide: se actualiza la especificación con la decisión y se elimina la pregunta (la decisión se recoge en `Decisions`).
- **No se puede pasar a implementar ni a archivar** con preguntas abiertas. Para desbloquear el cambio de fase, cada pregunta se resuelve o se **pasa a deuda**.
- Una pregunta pasada a deuda se elimina de `Open Questions` y se registra como ticket de deuda (ver más abajo), cuyo número se anota en `Decisions`. **Los tickets de deuda no bloquean** el cambio de fase.

### Tickets de deuda

La deuda **no se registra en el repositorio**: cada elemento de deuda es un **ticket** en el gestor de incidencias del proyecto (en GitHub, un issue creado con el formulario *Debt*, que aplica la etiqueta `debt`). Si el proyecto no dispone de gestor de incidencias, se avisa al usuario y es él quien decide cómo proceder; la deuda no se registra en ficheros como sustituto.

| Tipo | Qué registra | Ejemplos |
|---|---|---|
| **Funcional** | Comportamiento o decisiones de negocio **aplazados**: requisitos que se dejan fuera del alcance, preguntas funcionales sin respuesta, deltas que se aplazan | «Soportar devoluciones parciales», «Definir el plazo máximo de cancelación» |
| **Técnica** | Trabajo técnico **aplazado**: atajos de implementación, refactorizaciones, huecos de tests, mejoras de rendimiento o de infraestructura | «Extraer el cálculo de impuestos a un servicio de dominio», «Añadir tests de integración del adaptador X» |

Reglas:

- Los tickets están **en inglés** y su título sigue el formato Conventional Commits (`chore: extract tax calculation into a domain service`).
- Cada ticket contiene:

| Campo | Contenido |
|---|---|
| Kind | `Technical` o `Functional` |
| Description | Qué se aplaza y por qué; si procede, la pregunta original y las opciones conocidas |
| Origin | Nombre de la especificación en la que surgió (`<change-name>`) |

- El **número** del ticket es su identificador (`#123`). La fecha y el estado los aporta el gestor.
- El ticket se crea **cuando el usuario acuerda pasar una pregunta o un delta a deuda**, y su número se anota en la sección `Decisions` de `design.md` (por ejemplo, «Deferred to #123»).
- Los tickets abiertos son la deuda **pendiente**: cuando una especificación resuelve una deuda, el ticket se **cierra**, y cuando se descarta se cierra con un comentario que explica el motivo. Su historia queda en el gestor y en la especificación archivada.
- Cuando una exploración parte de un ticket de deuda, la propuesta (`proposal.md`) cita su número y el commit de archivado (commit 3) lo cierra con el pie `Closes #<número>`. Si el gestor no lo cierra al integrar la rama (por ejemplo, porque el destino no es la rama por defecto), se solicita al usuario que lo cierre.
- Si se pasa un **delta** a deuda, se elimina de la especificación y se describe con suficiente detalle en el ticket para poder retomarlo después como una nueva especificación.

## 6. Idioma

| Qué | Idioma |
|---|---|
| Conversación con el usuario | El elegido por el usuario al empezar: **inglés** o **español** |
| `proposal.md`, `design.md`, `tasks.md` y deltas | **Inglés** |
| Tickets de deuda | **Inglés** |
| Nombres de especificaciones, ramas, commits y PRs | **Inglés** |

- El idioma de la conversación se pregunta **siempre al empezar** una nueva especificación; no se da por supuesto aunque el usuario escriba en uno de los dos idiomas.
- Si el usuario cambia de idioma durante el trabajo, solo cambia el idioma de las respuestas, nunca el de los artefactos.

## 7. Ramas, commits y merge

### Rama de la especificación

- Al finalizar la fase de exploración (con la conformidad del usuario) se crea **una rama por especificación**, después de sincronizar la rama base con su remoto.
- Nombre: `<type>/<change-name>`, donde `<type>` es `feature`, `bug`, `chore` o `hotfix` según la naturaleza del cambio y `<change-name>` es el **nombre de la especificación**: inglés, minúsculas, ASCII y palabras separadas por guiones, empezando por un verbo (`add-order-cancellation`).
- Rama base y destino: `develop` para `feature`, `bug` y `chore`; `main` para `hotfix` (que además se incorpora a `develop`).
- El directorio `openspec/changes/<change-name>/` y la rama tienen el **mismo nombre**.

### Commits

Se realizan **tres commits** por especificación, con **Conventional Commits** y mensaje en inglés. Solo se hace commit cuando el usuario ha dado su conformidad:

| # | Cuándo | Contenido | Mensaje (ejemplo) |
|---|---|---|---|
| 1 | La **propuesta** (fase de diseño) ha sido aceptada por el usuario | `openspec/changes/<change-name>/` completo | `docs(openspec): propose order cancellation` |
| 2 | La **implementación** ha sido aceptada por el usuario | Código, tests, documentación afectada, `tasks.md` completado y los ajustes de la especificación si el diseño cambió | `feat(orders): add order cancellation` |
| 3 | La especificación se ha **archivado** | Deltas integrados en `openspec/specs/`, especificación movida a `openspec/changes/archive/`; el pie cierra los tickets de deuda resueltos por la especificación (`Closes #123`) | `chore(openspec): archive add-order-cancellation` |

- El tipo del commit 2 (`feat`, `fix`, `refactor`, `chore`…) corresponde a la naturaleza del cambio. El cuerpo o el pie puede referenciar la especificación (`Refs: openspec/changes/<change-name>`).
- Cada commit deja el repositorio en un estado consistente: la especificación valida y, en los commits 2 y 3, las verificaciones del proyecto pasan.

### Merge

- Tras el commit 3 se **solicita al usuario** que integre la rama en su destino. Con **remoto**, mediante un **pull request** cuyo título sigue Conventional Commits y cuya descripción resume la especificación; sin remoto, con un merge local.
- La rama debe estar **sincronizada con el destino** antes de integrarse.
- No se integra ni se elimina la rama sin que lo haga o lo confirme el usuario. Una vez integrada, la rama temporal se elimina y se puede abrir la siguiente especificación.

## 8. Formato de los artefactos

Todos los artefactos están en inglés.

**`proposal.md`** — por qué y qué cambia:

```markdown
## Why
Customers cannot cancel an order once it has been placed, which generates support tickets.

## What Changes
- Customers can cancel an order while it is pending.
- A cancelled order can no longer be modified.

## Impact
- Capabilities: `orders`
- Affected code: order use cases and the orders API
```

**`design.md`** — decisiones, riesgos y preguntas abiertas:

```markdown
## Context
Orders are created and paid through the orders API; there is currently no way to revert them.

## Goals / Non-Goals
- Goal: allow cancelling pending orders.
- Non-goal: refunds of paid orders.

## Decisions
- Cancellation is a command handled by a dedicated use case.
- Deltas: 3 (within the limit of 10).

## Risks / Trade-offs
- Orders being paid while they are cancelled: the status check is made inside the transaction.

## Open Questions
- Should the customer be notified by email? (Options: yes / no / configurable)
```

**`tasks.md`** — tareas de implementación, con casillas:

```markdown
## 1. Domain
- [ ] 1.1 Add the `cancel` operation to the order
- [ ] 1.2 Reject cancelling orders that are not pending

## 2. API
- [ ] 2.1 Add the cancellation endpoint
- [ ] 2.2 Add unit and integration tests
```

**Deltas** (`specs/<capability>/spec.md`) — cada requisito lleva al menos un escenario:

```markdown
## ADDED Requirements

### Requirement: Order cancellation
The system SHALL allow a customer to cancel an order while it is pending.

#### Scenario: Cancel a pending order
- **WHEN** the customer cancels an order whose status is `PENDING`
- **THEN** the order status becomes `CANCELLED`

## MODIFIED Requirements

### Requirement: Order modification
The system SHALL NOT allow modifying an order that is paid or cancelled.

#### Scenario: Modify a cancelled order
- **WHEN** the customer tries to add an item to a cancelled order
- **THEN** the system rejects the request
```

Reglas:

- Los requisitos se redactan con **SHALL** o **MUST** y los escenarios con **WHEN** y **THEN**.
- Cada requisito añadido o modificado cuenta como **un delta**; este ejemplo tiene 2.
- Una especificación describe **comportamiento observable**, no detalles de implementación; estos van en `design.md`.

## 9. Verificación

| Momento | Comprobación |
|---|---|
| Antes de crear una especificación | `openspec list --changes` no muestra ninguna especificación abierta |
| Al terminar el diseño | `openspec validate <change-name> --strict` sin errores; deltas ≤ 10 (`openspec show <change-name> --deltas-only`) o decisión del usuario |
| Antes de implementar | `Open Questions` vacía; conformidad del usuario; commit 1 realizado |
| Antes de archivar | Tareas completadas; verificaciones del proyecto superadas; `Open Questions` vacía; conformidad del usuario; commit 2 realizado |
| Tras archivar | `openspec list --changes` no muestra especificaciones abiertas; `openspec/specs/` actualizado; commit 3 realizado |
| Antes de integrar | Rama sincronizada con el destino; merge o PR solicitado al usuario |

## 10. Resumen de restricciones

| Acción | Permitida |
|---|---|
| Tener más de una especificación abierta en el proyecto | ❌ |
| Más de una especificación por rama, o trabajar una especificación fuera de su rama | ❌ |
| Una especificación con más de 10 deltas sin que el usuario lo haya decidido | ❌ |
| Pasar de una fase a la siguiente sin la conformidad del usuario | ❌ |
| Pasar a implementar o a archivar con preguntas abiertas | ❌ |
| Pasar preguntas o deltas a deuda para desbloquear el cambio de fase | ✅ |
| Escribir código durante las fases de exploración y de diseño | ❌ |
| Crear o modificar ficheros durante la exploración | ❌ |
| Empezar sin preguntar al usuario el idioma de respuesta | ❌ |
| Empezar una exploración sin ofrecer al usuario un tema de la deuda o uno nuevo | ❌ |
| Escribir especificaciones, diseños, deuda, ramas, commits o PRs en un idioma distinto del inglés | ❌ |
| Hacer commit sin la conformidad del usuario, o hacer más o menos de los tres commits del flujo | ❌ |
| Archivar con `--skip-specs` o `--no-validate` | ❌ |
| Registrar la deuda en ficheros del repositorio en lugar de en un ticket | ❌ |
| Dejar abierto un ticket de deuda resuelto o descartado, o cerrar uno que sigue pendiente | ❌ |
| Integrar la rama en su destino sin que lo haga o lo confirme el usuario | ❌ |

## 11. Checklist rápida

**Al empezar**
- [ ] OpenSpec 2.x instalado y proyecto inicializado (`openspec init --tools claude`); `openspec/` y los skills versionados.
- [ ] Idioma de respuesta preguntado al usuario (inglés o español).
- [ ] No hay ninguna especificación abierta (`openspec list --changes`).

**Explorar**
- [ ] Ofrecido al usuario explorar un ticket de deuda abierto o un tema nuevo.
- [ ] Requisitos cerrados conversando con el usuario, sin crear ficheros.
- [ ] Conformidad del usuario para pasar a diseñar.
- [ ] Rama `<type>/<change-name>` creada desde la rama base sincronizada.

**Diseñar**
- [ ] `proposal.md`, `design.md`, `tasks.md` y deltas en inglés.
- [ ] `openspec validate <change-name> --strict` sin errores.
- [ ] Deltas ≤ 10, o el usuario ha decidido (continuar, redefinir o pasar a deuda).
- [ ] Sin preguntas abiertas (resueltas o pasadas a tickets de deuda).
- [ ] Conformidad del usuario a la propuesta y **commit 1**.

**Implementar**
- [ ] Tareas completadas (`- [x]`) siguiendo las guías de desarrollo del proyecto.
- [ ] Verificaciones del proyecto superadas.
- [ ] Sin preguntas abiertas; si el diseño cambió, nueva conformidad.
- [ ] Conformidad del usuario a la implementación y **commit 2**.

**Archivar**
- [ ] Especificación archivada (`openspec-archive-change`): deltas integrados en `openspec/specs/`.
- [ ] Tickets de deuda resueltos por la especificación cerrados (`Closes #<número>`), los descartados cerrados con un comentario, y **commit 3** realizado.
- [ ] Merge solicitado al usuario (PR si existe remoto), con la rama sincronizada con el destino.
