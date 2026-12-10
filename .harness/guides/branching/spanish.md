# Guía de branching para desarrollo

Esta guía define cómo se organizan las ramas, cómo se integran los cambios, cómo se versiona y cómo se escriben los mensajes de commit y de PR.

> [English version](english.md)

## 1. Resumen

| Rama | Tipo | Origen | Destino | Entorno | Vida |
|---|---|---|---|---|---|
| `main` | Permanente | — | — | Producción | Permanente |
| `develop` | Permanente | — | `main` (vía `release/*`) | Desarrollo | Permanente |
| `feature/*` | Temporal | `develop` | `develop` | — | Corta |
| `bug/*` | Temporal | `develop` | `develop` | — | Corta |
| `chore/*` | Temporal | `develop` | `develop` | — | Corta |
| `release/*` | Temporal | `develop` | `main` **y** `develop` | — | Corta |
| `hotfix/*` | Temporal | `main` | `main` **y** `develop` | — | Muy corta |

Reglas de oro:

1. `main` refleja **siempre** lo desplegado en producción.
2. `develop` refleja **siempre** lo desplegado en el entorno de desarrollo.
3. `main` solo acepta cambios desde una rama `release/*` (creada desde `develop`) o desde una rama `hotfix/*`. Nunca se hace merge directo de `develop` a `main`.
4. Nadie hace commits directos sobre `main` ni `develop`: todo entra mediante merge (o PR si hay remoto).
5. **Antes de cada merge a `develop` o `main`, la rama que se incorpora debe estar sincronizada con el estado actual de la rama destino** (ver [sección 5.4](#54-sincronización-previa-al-merge)).
6. Toda rama temporal se **elimina** en cuanto se incorpora.
7. Cada merge a `main` genera una etiqueta `v<major>.<minor>.<revision>`.
8. Commits y PRs siguen *Conventional Commits*.
9. Por convención, **todo lo que se escribe en el repositorio y en el remoto va en inglés**: nombres de ramas, mensajes de commit, títulos y descripciones de PR, mensajes de etiquetas, etc. (ver [sección 6.1](#61-idioma)).

## 2. Diagrama del flujo

```mermaid
gitGraph
    commit id: "init" tag: "v1.0.0"
    branch develop
    checkout develop
    commit id: "chore: setup"
    branch feature/login
    checkout feature/login
    commit id: "feat: login"
    commit id: "test: login"
    checkout develop
    merge feature/login
    branch bug/validation
    checkout bug/validation
    commit id: "fix: validation"
    checkout develop
    merge bug/validation
    branch release/1-1-0
    checkout release/1-1-0
    commit id: "docs: changelog v1.1.0"
    checkout main
    merge release/1-1-0 tag: "v1.1.0"
    checkout develop
    merge release/1-1-0
    checkout main
    branch hotfix/payment
    checkout hotfix/payment
    commit id: "fix: payment"
    commit id: "docs: changelog v1.1.1"
    checkout main
    merge hotfix/payment tag: "v1.1.1"
    checkout develop
    merge hotfix/payment
```

## 3. Ramas permanentes

### `main`
- Contiene el código en producción.
- Solo recibe merges de `release/*` o de `hotfix/*`. Nunca directamente de `develop`.
- Cada merge se etiqueta (ver [sección 7](#7-versionado-y-etiquetas)).
- Se recomienda protegerla en el remoto: sin push directo, PR obligatorio, y restricción del origen del PR a `release/*` o `hotfix/*`.

### `develop`
- Contiene el código desplegado en el entorno de desarrollo.
- Recibe merges de `feature/*`, `bug/*`, `chore/*`, `release/*` y `hotfix/*`.
- Debe mantenerse siempre en estado desplegable: no se integra código que rompa la compilación o los tests.
- También se recomienda protegerla: sin push directo y PR obligatorio.

## 4. Ramas temporales

### Nomenclatura

```
<type>/<description-in-kebab-case>
<type>/<ticket>-<description-in-kebab-case>   # si se usa gestor de tareas
```

La descripción se escribe **en inglés** (ver [sección 6.1](#61-idioma)). Ejemplos: `feature/login-with-oauth`, `bug/PROJ-123-email-validation-error`, `chore/update-dependencies`, `release/1-2-0`, `hotfix/payment-failure`.

En las ramas `release/*` la descripción es la versión que se va a publicar, con guiones en lugar de puntos (`release/1-2-0` para `v1.2.0`), porque los nombres de rama solo admiten ASCII en minúscula, números y guiones.

### Tipos

| Rama | Uso | Origen | Se incorpora a | Tipo de commit habitual |
|---|---|---|---|---|
| `feature/*` | Nueva funcionalidad | `develop` | `develop` | `feat` |
| `bug/*` | Corrección de errores detectados en desarrollo | `develop` | `develop` | `fix` |
| `chore/*` | Mantenimiento: dependencias, configuración, refactors, documentación, CI… | `develop` | `develop` | `chore`, `refactor`, `docs`, `build`, `ci`… |
| `release/*` | Preparación de una versión para producción: actualización de versión, registro de cambios y documentación | `develop` | `main` y `develop` | `docs`, `chore` |
| `hotfix/*` | Corrección urgente de un error en producción | `main` | `main` y `develop` | `fix` |

Recomendaciones:

- Ramas pequeñas y de corta duración: cuanto más viven, más difícil es integrarlas.
- Una rama, un propósito.
- Mientras la rama esté abierta, traer a menudo los cambios de su rama base (`git merge develop`) para resolver conflictos pronto. En `release/*` y `hotfix/*` no se trae `develop` hasta después de integrarlas en `main` (ver [sección 5.4](#54-sincronización-previa-al-merge)).
- Es **obligatorio** sincronizar la rama con su destino justo antes del merge (ver [sección 5.4](#54-sincronización-previa-al-merge)).

## 5. Flujo de trabajo

### 5.1 `feature`, `bug` y `chore` (hacia `develop`)

```bash
# 1. Crear la rama desde develop actualizado
git switch develop
git pull                                  # solo si hay remoto
git switch -c feature/login-with-oauth

# 2. Trabajar y commitear (Conventional Commits)
git commit -m "feat(auth): add OAuth login"

# 3. Sincronizar con develop (OBLIGATORIO antes del merge, ver 5.4)
git fetch                                 # solo si hay remoto
git merge develop                         # (con remoto: git merge origin/develop)
#     Resolver conflictos, ejecutar tests y comprobar que todo sigue funcionando

# 4a. Con remoto: subir y abrir PR hacia develop
git push -u origin feature/login-with-oauth
#     (PR con título en formato Conventional Commit)

# 4b. Sin remoto: merge local
git switch develop
git merge --no-ff feature/login-with-oauth

# 5. Eliminar la rama temporal
git branch -d feature/login-with-oauth
git push origin --delete feature/login-with-oauth   # solo si hay remoto
```

> Se recomienda `--no-ff` para conservar siempre un commit de merge y mantener visible en el historial qué cambios pertenecían a cada rama. Con remoto, configurar el PR para que use "Create a merge commit" y activar el borrado automático de la rama al hacer merge.

### 5.2 `release` (de `develop` a `main`)

`develop` no se fusiona directamente en `main`: el paso a producción se hace siempre a través de una rama temporal `release/*`, creada desde `develop`. En esta rama se actualizan la versión, el registro de cambios, la documentación, etc.

Solo se hace cuando `develop` está validado y listo para producción. La rama de release contiene lo que había en `develop` al crearla: lo que se incorpore a `develop` después irá en la siguiente release.

```bash
# 1. Crear la rama de release desde develop actualizado
git switch develop
git pull                                  # solo si hay remoto
git switch -c release/1-2-0               # versión v1.2.0 (ver sección 7)

# 2. Actualizar versión, registro de cambios, documentación, etc.
git commit -m "docs(changelog): add v1.2.0 entry"

# 3. Sincronizar con main (OBLIGATORIO antes del merge, ver 5.4)
git fetch                                 # solo si hay remoto
git merge main                            # (con remoto: git merge origin/main)
#     Normalmente responde "Already up to date": los hotfixes y releases anteriores ya están en develop.

# 4a. Con remoto: subir y abrir PR release/1-2-0 → main
git push -u origin release/1-2-0
#     (título del PR: chore(release): v1.2.0)

# 4b. Sin remoto: merge local
git switch main
git merge --no-ff release/1-2-0 -m "chore(release): v1.2.0"

# 5. Etiquetar el merge en main
git tag -a v1.2.0 -m "Release v1.2.0"

# 6. Sincronizar con develop, DESPUÉS de haber integrado en main (ver 5.4)
git switch release/1-2-0
git merge develop                         # (con remoto: git merge origin/develop)
#     Resolver aquí los conflictos y validar

# 7. Incorporar también a develop
git switch develop
git merge --no-ff release/1-2-0

# 8. Eliminar la rama temporal
git branch -d release/1-2-0

# 9. Publicar (solo si hay remoto)
git push origin main develop --follow-tags
git push origin --delete release/1-2-0
```

Con remoto se abren **dos PRs** desde `release/*`: uno hacia `main` y otro hacia `develop`. La rama solo se elimina cuando ambos están integrados.

> ⚠️ **Orden importante:** igual que en un hotfix, `develop` puede haber recibido trabajo no liberado después de crear la rama de release. Por eso la rama se sincroniza con `main` **antes** de integrarse en `main` y con `develop` **solo después**; si se hiciera al revés, ese trabajo llegaría a producción dentro de la release.

`develop` **no se elimina** (es permanente).

### 5.3 `hotfix` (hacia `main` y `develop`)

```bash
# 1. Crear la rama desde main
git switch main
git pull                                  # solo si hay remoto
git switch -c hotfix/payment-failure

# 2. Corregir y commitear
git commit -m "fix(payments): prevent duplicate charge"

# 3. Actualizar versión, registro de cambios, documentación, etc. en la propia rama
git commit -m "docs(changelog): add v1.2.1 entry"

# 4. Sincronizar con main (OBLIGATORIO antes del merge, ver 5.4)
git fetch                                 # solo si hay remoto
git merge main                            # (con remoto: git merge origin/main)

# 5. Incorporar a main y etiquetar (incrementa la revisión)
git switch main
git merge --no-ff hotfix/payment-failure
git tag -a v1.2.1 -m "Hotfix v1.2.1"

# 6. Sincronizar con develop, DESPUÉS de haber integrado en main (ver 5.4)
git switch hotfix/payment-failure
git merge develop                         # (con remoto: git merge origin/develop)
#     Resolver aquí los conflictos y validar

# 7. Incorporar también a develop
git switch develop
git merge --no-ff hotfix/payment-failure

# 8. Eliminar la rama temporal
git branch -d hotfix/payment-failure

# 9. Publicar (solo si hay remoto)
git push origin main develop --follow-tags
git push origin --delete hotfix/payment-failure
```

Con remoto se abren **dos PRs** desde `hotfix/*`: uno hacia `main` y otro hacia `develop`. La rama solo se elimina cuando ambos están integrados.

> ⚠️ **Orden importante:** `develop` contiene trabajo aún no liberado. Por eso el hotfix se sincroniza con `main` **antes** de integrarse en `main` y con `develop` **solo después**; si se hiciera al revés, el código no liberado de `develop` llegaría a producción dentro del hotfix. Con remoto, el segundo PR (hacia `develop`) se prepara una vez integrado el primero.

### 5.4 Sincronización previa al merge

**Antes de cada merge a `develop` o a `main`, la rama que se incorpora debe contener todo lo que ya existe en la rama destino.** Así los conflictos se resuelven y validan en la rama de trabajo, no en la rama permanente, y se evita integrar código probado contra una base desactualizada.

| Merge | Qué se sincroniza | Cómo |
|---|---|---|
| `feature/*`, `bug/*`, `chore/*` → `develop` | La rama temporal con `develop` | `git merge develop` en la rama temporal |
| `release/*` → `main` | La rama de release con `main` | `git merge main` en la rama de release (normalmente no-op, porque los hotfixes y releases anteriores ya están en `develop`) |
| `release/*` → `develop` | La rama de release con `develop`, **tras** integrarla en `main` | `git merge develop` en la rama de release |
| `hotfix/*` → `main` | El hotfix con `main` | `git merge main` en el hotfix |
| `hotfix/*` → `develop` | El hotfix con `develop`, **tras** integrarlo en `main` | `git merge develop` en el hotfix |

Procedimiento:

1. Actualizar las referencias: `git fetch` (con remoto, sincronizar contra `origin/<rama>`).
2. Traer la rama destino a la rama de trabajo con `git merge <destino>`.
3. Resolver los conflictos, si los hay, y completar el merge.
4. Ejecutar de nuevo compilación y tests.
5. Solo entonces, hacer el merge (o solicitar/aceptar el PR).

Cómo comprobar que la rama está sincronizada (no debe devolver commits):

```bash
git log <rama-de-trabajo>..<destino> --oneline    # p. ej. git log HEAD..origin/develop --oneline
```

Si la rama destino recibe nuevos commits mientras el PR está abierto, hay que **volver a sincronizar** antes de hacer el merge.

Con remoto, esta norma se refuerza en la protección de `main` y `develop` activando *"Require branches to be up to date before merging"* (o equivalente) junto con la exigencia de PR y checks verdes.

## 6. Conventional Commits

### Formato

```
<type>[(optional scope)][!]: <description>

[optional body]

[optional footer(s)]
```

- Descripción **en inglés**, en imperativo (*add*, *fix*, *remove*…), minúscula, sin punto final y de ~72 caracteres como máximo.
- Un cambio incompatible se marca con `!` tras el tipo/ámbito y/o con el pie `BREAKING CHANGE: <explicación>`.
- Las referencias a tareas van en el pie: `Refs: PROJ-123`, `Closes #45`.

### Tipos permitidos

| Tipo | Uso | Impacto en versión |
|---|---|---|
| `feat` | Nueva funcionalidad | minor |
| `fix` | Corrección de un error | revisión (patch) |
| `perf` | Mejora de rendimiento | revisión (patch) |
| `refactor` | Cambio de código sin alterar el comportamiento | — |
| `docs` | Documentación | — |
| `style` | Formato (espacios, comas…), sin cambios de lógica | — |
| `test` | Añadir o corregir tests | — |
| `build` | Sistema de build o dependencias | — |
| `ci` | Configuración de integración continua | — |
| `chore` | Otras tareas de mantenimiento | — |
| `revert` | Revierte un commit anterior | según el caso |

Cualquier tipo con `!` o `BREAKING CHANGE` implica incremento **major**.

### Ejemplos

```
feat(auth): add OAuth login
fix(payments): prevent duplicate charge on retry
chore: update development dependencies
refactor(api)!: rename /users endpoint to /accounts

BREAKING CHANGE: the /users endpoint no longer exists, use /accounts.
```

### Pull Requests (si hay remoto)

- **Título**: en inglés y en formato Conventional Commit (`feat(auth): add OAuth login`). Será el mensaje del commit de merge.
- **Descripción**: en inglés; qué cambia y por qué, cómo probarlo, y referencias a tareas.
- Los PRs de una rama `release/*` (hacia `main` y hacia `develop`) usan `chore(release): v<x.y.z>`; los de hotfix, `fix(<scope>): <description>`.

### 6.1 Idioma

Por convención, todo el texto que forma parte del historial del repositorio o del remoto se escribe **en inglés**:

| Elemento | Ejemplo |
|---|---|
| Nombres de ramas | `feature/login-with-oauth` |
| Mensajes de commit (descripción, cuerpo y pie) | `feat(auth): add OAuth login` |
| Ámbitos (*scope*) de commit | `fix(payments): …` |
| Títulos y descripciones de PR | `fix(payments): prevent duplicate charge` |
| Mensajes de merge | `chore(release): v1.2.0` |
| Mensajes de etiquetas | `Release v1.2.0` |
| Comentarios de revisión en PRs | *Please add a test for the retry case* |

Notas:

- Los **tipos** de Conventional Commits (`feat`, `fix`…) y las palabras clave (`BREAKING CHANGE`, `Refs`, `Closes`) ya son inglés y no se traducen.
- Los nombres de ramas usan solo caracteres ASCII en minúscula, números y guiones: sin tildes, ñ ni espacios.

### 6.2 Autoría e identidad de git

**Autoría y atribución**

- Toda autoría y atribución se realiza al **usuario identificado**, la persona responsable del cambio: autor y *committer* de los commits, autor de las etiquetas anotadas y autor de los pull requests.
- **No se atribuye nada a agentes de IA** (asistentes, bots de generación de código, etc.): ni como autor o *committer*, ni como coautor (`Co-Authored-By:`), ni mediante pies o firmas del tipo «Generated with…» en los mensajes de commit, las descripciones de PR o los mensajes de etiqueta.
- Un agente de IA puede preparar los cambios, pero los commits se realizan con la identidad del usuario, que es quien responde de ellos.

**Identidad de git local**

- La identidad (`user.name` y `user.email`) se configura **a nivel local del espacio de trabajo** (el repositorio), nunca a nivel global. **No se hace uso de la identidad global** (`~/.gitconfig`) ni de la del sistema, aunque exista.
- Antes del primer commit se comprueba que la identidad procede de la configuración local y, si no está definida, se configura con los datos del usuario (se le piden si no se conocen; no se inventan ni se toman de la configuración global).
- No se modifica la configuración global de git.

```bash
git config --local user.name "<name>"
git config --local user.email "<email>"

git config --show-origin --get user.name     # el origen debe ser el .git/config del repositorio
git config --show-origin --get user.email    # el origen debe ser el .git/config del repositorio
```

## 7. Versionado y etiquetas

Se sigue [SemVer](https://semver.org/lang/es/): `v<major>.<minor>.<revision>`.

| Componente | Cuándo se incrementa | Ejemplo |
|---|---|---|
| `major` | Cambios incompatibles con versiones anteriores (`!` / `BREAKING CHANGE`) | `v1.4.2` → `v2.0.0` |
| `minor` | Nueva funcionalidad compatible (`feat`) | `v1.4.2` → `v1.5.0` |
| `revision` | Correcciones compatibles (`fix`, `perf`) y hotfixes | `v1.4.2` → `v1.4.3` |

Reglas:

- Se crea **una etiqueta por cada merge a `main`**, sobre el commit de merge.
- En una release (`release/*`) se aplica el incremento **más alto** de los commits incluidos desde la última etiqueta. Si solo hay `chore`, `docs`, `refactor`, etc., se incrementa la revisión.
- La versión se decide al crear la rama `release/*` o `hotfix/*` y se refleja en ella (registro de cambios, documentación y ficheros de versión del proyecto) **antes** del merge a `main`.
- Al incrementar `major`, `minor` y `revision` se ponen a 0; al incrementar `minor`, `revision` se pone a 0.
- Un hotfix incrementa siempre la **revisión**, salvo que el arreglo rompa compatibilidad (muy excepcional).
- Las etiquetas son **anotadas** (`git tag -a`) y **nunca se mueven ni se reescriben** una vez publicadas.
- Ver la última versión: `git describe --tags --abbrev=0`.

## 8. Eliminación de ramas

Tras incorporar una rama temporal:

```bash
git branch -d <rama>                      # local (falla si no está mergeada: es una protección)
git push origin --delete <rama>           # remoto
git fetch --prune                         # limpiar referencias remotas obsoletas
```

No se usa `git branch -D` salvo que se descarte el trabajo de forma deliberada.

## 9. Resumen de restricciones

| Acción | Permitida |
|---|---|
| Commit directo en `main` o `develop` | ❌ |
| Merge a `main` desde `release/*` | ✅ |
| Merge a `main` desde `hotfix/*` | ✅ |
| Merge a `main` directamente desde `develop` | ❌ |
| Merge a `main` desde `feature/*`, `bug/*`, `chore/*` | ❌ |
| Merge a `develop` desde `feature/*`, `bug/*`, `chore/*`, `release/*`, `hotfix/*` | ✅ |
| Crear `feature/*`, `bug/*`, `chore/*`, `release/*` desde `main` | ❌ (siempre desde `develop`) |
| Crear `hotfix/*` desde `develop` | ❌ (siempre desde `main`) |
| Merge a `develop` o `main` sin haber sincronizado antes la rama con el destino | ❌ |
| Mantener una rama temporal tras su merge | ❌ |
| Merge a `main` sin etiqueta | ❌ |
| Merge a `main` sin haber actualizado antes versión, registro de cambios y documentación en la rama `release/*` o `hotfix/*` | ❌ |
| Commit o título de PR fuera de Conventional Commits | ❌ |
| Nombres de ramas, commits, PRs o etiquetas en un idioma distinto del inglés | ❌ |
| Atribuir commits, PRs o etiquetas a agentes de IA (autor, coautor o firmas) | ❌ |
| Usar la identidad global de git en lugar de una identidad local del repositorio | ❌ |

## 10. Checklist rápida

**Antes de integrar una rama temporal**
- [ ] Parte de la rama correcta (`develop`, o `main` si es hotfix).
- [ ] Está sincronizada con la rama destino (`develop` o `main`) inmediatamente antes del merge: `git log HEAD..<destino>` no devuelve commits.
- [ ] Los conflictos se han resuelto en la rama de trabajo y tras la sincronización compila y pasan los tests.
- [ ] Release y hotfix: sincronizados con `main` antes de integrarlos en `main`, y con `develop` solo después.
- [ ] Los commits siguen Conventional Commits.
- [ ] Nombre de la rama, commits y PR (título y descripción) están escritos en inglés.
- [ ] Los commits están atribuidos al usuario identificado, sin agentes de IA como autor, coautor ni en firmas.
- [ ] La identidad de git es local del repositorio (`git config --show-origin` apunta a `.git/config`).

**Al integrar en `main`**
- [ ] El origen es `release/*` o `hotfix/*`.
- [ ] `main` no tiene ningún cambio que falte en el origen (`git log <origen>..main` vacío).
- [ ] Se ha calculado la versión siguiente según SemVer.
- [ ] La versión, el registro de cambios y la documentación están actualizados en la propia rama `release/*` o `hotfix/*`.
- [ ] Se ha creado la etiqueta `v<major>.<minor>.<revision>`.
- [ ] La rama `release/*` o `hotfix/*` también se ha integrado en `develop`.

**Después**
- [ ] La rama temporal está eliminada (local y remoto).
