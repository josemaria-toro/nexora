# Guía de modelado de base de datos

Esta guía define cómo se diseña y se nombra el modelo de datos de una aplicación, independientemente del motor de base de datos: convenciones de nomenclatura, tipos de datos, claves, restricciones, relaciones, normalización y columnas de auditoría.

> [English version](english.md)

## 1. Resumen

El modelo de datos forma parte del contrato de la aplicación: sobrevive al código que lo usa y es costoso de cambiar. Se diseña de forma deliberada y sigue estas reglas. Están escritas para bases de datos relacionales y son independientes del motor; cuando una regla requiere una característica específica del motor, se usa un equivalente y la decisión se documenta en el proyecto.

Alcance de esta guía: **modelado y nomenclatura**. No se cubren las migraciones, los índices y el rendimiento, ni la operación (copias de seguridad, réplicas, monitorización).

Reglas de oro:

1. Todos los objetos del modelo (tablas, columnas, restricciones, índices) se nombran **en inglés**, en `snake_case` y según la sección 2.
2. Toda tabla tiene **clave primaria**, y es un **UUID v7** generado por la aplicación (sección 3).
3. **La integridad la garantiza la base de datos**: se declaran tipos, `NOT NULL`, `UNIQUE`, `CHECK` y claves foráneas, no se deja solo en la aplicación (sección 5).
4. Las columnas son **`NOT NULL` por defecto**; se permite `NULL` solo cuando "desconocido" o "no aplicable" es un estado real (sección 4.3).
5. Toda tabla tiene las columnas de auditoría `created_at` y `updated_at`, en **UTC** (sección 6).
6. Las filas se **borran físicamente** por defecto; el borrado lógico es una excepción explícita (sección 7).
7. El modelo se **normaliza hasta la tercera forma normal**; desnormalizar es una decisión documentada (sección 8).
8. Las entidades de dominio y las tablas son **cosas distintas**: el modelo se diseña para el almacenamiento y el mapeo vive en el adaptador de persistencia. Los nombres de red (`camelCase`) nunca llegan a la base de datos.
9. Los datos personales y sensibles se identifican en el modelo (sección 9).

## 2. Convenciones de nomenclatura

| Elemento | Convención | Ejemplo |
|---|---|---|
| Tablas | `snake_case`, sustantivo en **plural** | `orders`, `order_items` |
| Columnas | `snake_case`, sustantivo en **singular** | `customer_id`, `total_cents` |
| Clave primaria | `id` | `id` |
| Columna de clave foránea | `<tabla_referenciada_en_singular>_id` | `customer_id`, `order_id` |
| Booleanos | prefijo `is_` o `has_` | `is_active`, `has_discount` |
| Instantes | sufijo `_at` | `created_at`, `paid_at` |
| Fechas (sin hora) | sufijo `_on` | `born_on`, `due_on` |
| Importes en unidades menores | sufijo `_cents` (o la unidad menor) | `total_cents` |
| Tablas de enlace (muchos a muchos) | ambas tablas, en orden alfabético | `products_tags` |
| Esquemas | `snake_case`, por contexto delimitado cuando se usan | `billing` |

Las restricciones y los índices tienen **nombres explícitos y predecibles**; no se confía en los nombres generados por el motor.

| Objeto | Patrón | Ejemplo |
|---|---|---|
| Clave primaria | `pk_<tabla>` | `pk_orders` |
| Clave foránea | `fk_<tabla>_<columna>` | `fk_order_items_order_id` |
| Restricción única | `uq_<tabla>_<columnas>` | `uq_customers_email` |
| Restricción de comprobación | `ck_<tabla>_<regla>` | `ck_orders_total_cents_positive` |
| Índice | `ix_<tabla>_<columnas>` | `ix_orders_customer_id` |

Reglas:

- Solo letras ASCII minúsculas, dígitos y guiones bajos: **sin** acentos, espacios, identificadores entrecomillados ni mayúsculas.
- **No se usan palabras reservadas** del motor como nombres (`user`, `order`, `group`, `table`): el plural de las tablas evita la mayoría (`users`, `orders`); en columnas se elige un nombre más específico.
- Los nombres son **palabras completas**, sin abreviaturas sin explicar (`customer`, no `cust`). Abreviaturas estándar admitidas: `id`, `url`, `uuid`.
- El **mismo concepto tiene el mismo nombre** en todas las tablas (`customer_id` es siempre `customer_id`, nunca `client_id` en otra).
- Los nombres no incluyen el tipo de dato (`name`, no `str_name`) ni el prefijo de la tabla (`name`, no `customer_name` dentro de `customers`).
- Los nombres describen el **significado de negocio**, no el uso de una sola pantalla o informe.
- Los nombres son **estables**: se renombran solo ante un cambio real de significado.
- El **modelo ORM** que mapea una tabla se nombra en **singular** (`Order` u `OrderModel` para `orders`) y el **repositorio** que la lee y la escribe en **plural** (`OrdersRepository`), como la tabla (ver la guía de Python).
- Los nombres en la base de datos siguen su convención (`snake_case`); los nombres expuestos a la red son `camelCase`. La conversión se hace en los adaptadores, nunca nombrando columnas en `camelCase`.

## 3. Claves primarias

- Toda tabla tiene una clave primaria de una sola columna llamada `id`, de tipo **UUID**.
- El identificador es un **UUID versión 7** (ordenado por tiempo), que mantiene las inserciones prácticamente secuenciales en los índices y no expone secuencias predecibles.
- Lo **genera la aplicación** (el dominio crea la entidad con su identificador), nunca la base de datos, de modo que el identificador existe antes de persistir y el dominio no depende del almacenamiento. Puede existir un valor por defecto en la base de datos solo como red de seguridad para inserciones manuales o de herramientas.
- El tipo es el **tipo UUID nativo** del motor, no una columna de texto. Si el motor no lo tiene, se usa un tipo binario de 16 bytes.
- Los identificadores son **opacos**: no se infiere significado de ellos y no son un control de seguridad (las comprobaciones de acceso se siguen haciendo, ver la guía de seguridad).
- Las **claves naturales** (email, identificador fiscal, SKU) no se usan como claves primarias: se declaran como restricciones `UNIQUE`.
- Las **claves primarias compuestas** solo se usan en tablas de enlace puras (muchos a muchos); una tabla con atributos o ciclo de vida propio tiene su propio `id`.

## 4. Tipos de datos y nulabilidad

### 4.1 Elección de tipos

Se usa el **tipo más específico** que represente el dato; no se usa texto para todo.

| Dato | Tipo | Notas |
|---|---|---|
| Identificador | UUID | Sección 3 |
| Texto corto con límite de negocio | Texto acotado (`varchar(n)`) o texto con `CHECK` de longitud | El límite es el de negocio, no un número arbitrario |
| Texto libre | Texto sin límite | |
| Entero | `smallint`, `integer` o `bigint` | El más pequeño que cubra el rango con seguridad |
| Dinero | **Entero en unidades menores** (`total_cents`) más una columna de código de moneda si varía | Nunca coma flotante |
| Decimales exactos | `numeric(p, s)` | Precisión y escala explícitas |
| Medidas aproximadas | Coma flotante | Solo para datos científicos o estadísticos, nunca para dinero |
| Booleano | Booleano nativo | No `0/1` ni `'S'/'N'` |
| Instante en el tiempo | Timestamp **con zona horaria**, guardado en UTC | Sección 6 |
| Fecha de calendario | Fecha | Sin parte horaria |
| Duración | Intervalo o entero con la unidad explícita en el nombre (`timeout_seconds`) | |
| Datos estructurados y variables | JSON (forma binaria si está disponible) | Sección 4.4 |
| Contenido binario | No se guarda en la base de datos por defecto | El fichero vive en un almacenamiento de objetos y la tabla guarda su referencia |

### 4.2 Enumerados y valores de referencia

- Un conjunto de valores **cerrado y estable** se modela como texto con una restricción `CHECK` que lista los valores, o como tipo enumerado nativo si el motor permite cambiarlo de forma segura. Los valores están en inglés, en `UPPER_SNAKE_CASE` (`PENDING`, `PAID`) y coinciden con el dominio.
- Un conjunto que **cambia sin necesidad de versión** (o tiene atributos propios: etiqueta, orden, indicador de activo) es una **tabla de referencia**, y la columna que lo referencia es una clave foránea hacia ella.
- No se usan códigos numéricos con significado oculto (`status = 3`).

### 4.3 Nulabilidad

- Las columnas se declaran **`NOT NULL`** salvo que exista una razón documentada.
- `NULL` significa "desconocido" o "no aplicable", nunca una cadena vacía, un cero o un valor centinela (`'N/A'`, `-1`, `1900-01-01`). No se usan cadenas vacías para indicar ausencia.
- Cuando un grupo de columnas solo tiene sentido en conjunto (por ejemplo, `paid_at` y `payment_reference`), una restricción `CHECK` garantiza que estén ambas presentes o ambas ausentes.
- Una columna opcional en muchas filas y con atributos propios es candidata a tener su propia tabla.

### 4.4 Datos semiestructurados (JSON)

- Las columnas JSON son una **excepción**, usada para datos cuya estructura es realmente variable o pertenece a un tercero (por ejemplo, un payload original guardado por trazabilidad).
- Los datos que se **consultan, filtran, combinan o restringen** se modelan como columnas, no escondidos dentro de un JSON.
- Una columna JSON documenta la estructura que contiene, y su contenido lo valida la aplicación antes de guardarlo.

## 5. Integridad: restricciones y relaciones

La base de datos es la **última línea de defensa** de la integridad de los datos; la aplicación valida primero, pero el modelo no depende de ello.

### 5.1 Restricciones

| Restricción | Regla |
|---|---|
| `PRIMARY KEY` | Siempre, en todas las tablas (sección 3) |
| `NOT NULL` | Por defecto (sección 4.3) |
| `UNIQUE` | Para todo valor único de negocio (email, código, un registro activo por propietario…) y para toda clave natural |
| `CHECK` | Para rangos de valores, conjuntos permitidos, importes positivos y relaciones entre columnas de la misma fila |
| `FOREIGN KEY` | Para toda relación entre tablas, siempre declarada |

- Toda restricción tiene un nombre explícito (sección 2).
- La unicidad que depende de una condición (por ejemplo, "una suscripción activa por cliente") se expresa con una **restricción única condicional** cuando el motor lo permite, no solo en el código.
- Las reglas que no se pueden expresar como restricciones (invariantes entre tablas) se documentan en el modelo y se aplican en la capa de aplicación.

### 5.2 Relaciones

- Toda relación es una **clave foránea declarada**; no se admiten relaciones "lógicas" sin restricción, salvo entre bases de datos o servicios distintos, donde se documenta.
- La columna de la clave foránea tiene el mismo tipo que la clave primaria referenciada, y es `NOT NULL` cuando la relación es obligatoria.
- El **comportamiento al borrar** es explícito y se elige deliberadamente para cada clave foránea:

| Comportamiento | Cuándo |
|---|---|
| `RESTRICT` / sin acción (**por defecto**) | El padre no se puede borrar mientras tenga hijos |
| `CASCADE` | El hijo no tiene sentido sin el padre y forma parte del mismo agregado (`order_items` de un `order`) |
| `SET NULL` | La relación es opcional y el hijo debe sobrevivir al padre |

- `CASCADE` no se usa entre agregados ni para datos grandes con propietario independiente.
- **Uno a muchos**: la clave foránea está en la tabla del lado "muchos".
- **Uno a uno**: la clave foránea lleva una restricción `UNIQUE` (o comparte la clave primaria).
- **Muchos a muchos**: una **tabla de enlace** con las dos claves foráneas; su clave primaria es el par de ambas, o un `id` propio cuando el enlace tiene atributos o ciclo de vida propios.
- Las **jerarquías** (árboles) usan una clave foránea autorreferenciada (`parent_id`), documentando cómo se evitan los ciclos.
- Las **relaciones polimórficas** (un `target_type` más un `target_id` que apunta a tablas distintas) se evitan porque ninguna clave foránea puede protegerlas; en su lugar se usa una clave foránea por destino (con un `CHECK` que exija que exactamente una esté informada) o una tabla de enlace por destino.

## 6. Columnas de auditoría y tiempo

Toda tabla tiene:

| Columna | Tipo | Significado |
|---|---|---|
| `created_at` | Timestamp con zona horaria, `NOT NULL` | Cuándo se creó la fila |
| `updated_at` | Timestamp con zona horaria, `NOT NULL` | Cuándo se modificó por última vez; igual a `created_at` al insertar |

- **Los instantes se guardan en UTC.** La conversión a la zona horaria del usuario es un asunto de presentación.
- Los valores los establece la **aplicación** (con un reloj inyectable, para que sea testeable), no el cliente; la base de datos puede ofrecer un valor por defecto como red de seguridad.
- Las tablas de enlace puras, las tablas de eventos de solo inserción y las tablas de referencia cargadas por migraciones pueden omitir `updated_at`, y la excepción se documenta.
- Cuando importa **quién** hizo un cambio, la tabla añade `created_by` y `updated_by` con el identificador del sujeto (el `sub` del llamante). Son identificadores, no nombres ni emails.
- Cuando importa el **historial de cambios** (normativa, disputas), se usa una tabla de historial o auditoría específica, de solo inserción, en lugar de sobrecargar la tabla principal; registra qué cambió, cuándo y quién.
- Las fechas y horas de negocio (`paid_at`, `shipped_at`) son columnas separadas con su propio significado; nunca sustituyen a las columnas de auditoría.

## 7. Borrado

- **El borrado físico es el comportamiento por defecto**: una fila borrada desaparece, lo que mantiene simples las consultas, la unicidad y los índices y permite atender el derecho de supresión.
- El **borrado lógico** (`deleted_at`, timestamp con zona horaria, `NULL` mientras está activa) se usa **solo** cuando el negocio o una normativa exige conservar el registro, y la excepción se documenta en el proyecto. En ese caso:
  - Las restricciones de unicidad se hacen condicionales a `deleted_at IS NULL`.
  - Las consultas y relaciones deben tener en cuenta las filas borradas, y el adaptador de persistencia aplica el filtro en un único lugar.
  - Se define un periodo de retención tras el cual la fila se borra físicamente o se anonimiza.
- No se usan indicadores booleanos como `is_deleted` para el borrado; el timestamp dice cuándo.
- Un estado como `CANCELLED` es **estado de negocio**, no borrado, y se modela como un estado.
- Los datos que deben conservarse por histórico pero ya no son necesarios operativamente se **archivan** en una tabla o almacén separado, no se marcan en la tabla principal.

## 8. Normalización

- Los modelos se diseñan hasta la **tercera forma normal (3FN)**: cada hecho se guarda una vez, en la tabla cuya clave lo identifica; sin grupos repetidos y sin columnas que dependan de otras columnas no clave.
- Nunca se guardan listas en una sola columna (valores separados por comas, identificadores empaquetados); se usa una tabla hija o de enlace.
- La **desnormalización** (datos duplicados o precalculados) solo se permite por una razón documentada, normalmente una necesidad de rendimiento medida o una **instantánea histórica** (por ejemplo, el precio unitario copiado en `order_items` porque el precio del catálogo cambiará después). Cada columna desnormalizada documenta su origen y quién la mantiene coherente.
- Los **valores derivados** (totales, contadores) se calculan al leer por defecto; si se almacenan, se documenta y se prueba la regla que los mantiene correctos.
- Los **objetos de valor** que siempre viajan juntos (por ejemplo, una dirección) se modelan como un grupo de columnas con un prefijo común en la tabla propietaria, o como su propia tabla si se comparten o tienen ciclo de vida; la elección se documenta.

## 9. Datos personales y sensibles

- El modelo identifica qué columnas contienen datos **personales** o **sensibles** según la clasificación de la guía de seguridad, documentándolo en la sección del modelo de datos del documento del proyecto o en un comentario de columna.
- Solo se modelan los datos **necesarios para la finalidad**; no se añaden columnas especulativas.
- Las columnas sensibles cifradas a nivel de aplicación se nombran de forma que quede claro (`tax_number_encrypted`) y se almacenan en un tipo binario o de texto dimensionado para el texto cifrado.
- Las contraseñas no se modelan (la identidad se delega en el proveedor de identidad, ver la guía de seguridad); solo se guarda el identificador de sujeto del proveedor.
- Los datos personales tienen una **retención** definida y una forma de borrarse o anonimizarse (sección 7).
- Las bases de datos de pruebas y desarrollo usan datos ficticios o anonimizados (ver la guía de seguridad).

## 10. Documentación del modelo

- El documento del proyecto (ver la guía de documentación) incluye el **modelo de datos** en su sección de diagrama de clases (sección 4 del documento del proyecto): un diagrama entidad-relación en **Mermaid** (`erDiagram`) con las tablas, claves y relaciones, y una breve descripción de cada tabla.
- Cada tabla y cada columna no evidente tiene un **comentario** en la base de datos o, si el motor no los admite, en el documento del proyecto: su propósito, unidades (`total_cents`: unidad menor de la moneda), el significado de `NULL` y los valores permitidos.
- Las excepciones a esta guía (borrado lógico, desnormalización, columnas JSON, ausencia de columnas de auditoría) se documentan junto a la tabla a la que afectan, con su motivo.
- El modelo se mantiene sincronizado con el código: un cambio en el modelo actualiza el diagrama en la misma PR (ver la guía de documentación).

```mermaid
erDiagram
    customers ||--o{ orders : places
    orders ||--|{ order_items : contains
    customers {
        uuid id PK
        text email UK
        timestamptz created_at
        timestamptz updated_at
    }
    orders {
        uuid id PK
        uuid customer_id FK
        text status
        bigint total_cents
        timestamptz created_at
        timestamptz updated_at
    }
    order_items {
        uuid id PK
        uuid order_id FK
        text sku
        integer quantity
        bigint unit_price_cents
        timestamptz created_at
        timestamptz updated_at
    }
```

Ejemplo de una tabla que sigue esta guía (SQL genérico; los tipos se adaptan al motor):

```sql
CREATE TABLE orders (
    id            uuid        NOT NULL,
    customer_id   uuid        NOT NULL,
    status        text        NOT NULL,
    total_cents   bigint      NOT NULL,
    paid_at       timestamptz,
    created_at    timestamptz NOT NULL,
    updated_at    timestamptz NOT NULL,
    CONSTRAINT pk_orders PRIMARY KEY (id),
    CONSTRAINT fk_orders_customer_id FOREIGN KEY (customer_id)
        REFERENCES customers (id) ON DELETE RESTRICT,
    CONSTRAINT ck_orders_status CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    CONSTRAINT ck_orders_total_cents_positive CHECK (total_cents >= 0),
    CONSTRAINT ck_orders_paid_at_status CHECK ((status = 'PAID') = (paid_at IS NOT NULL))
);
```

### 10.1 Tabla de configuración (`settings`)

El proveedor de configuración (ver la guía de Python) lee los ajustes guardados en la base de datos de una tabla llamada `settings`. Sigue esta guía, por lo que tiene un `id` UUID v7 generado por la aplicación, la clave natural `key` como `UNIQUE` y las columnas de auditoría. El proveedor solo lee `key`, `value` e `is_secret`; el resto de columnas son para la aplicación que mantiene las filas. La tabla vive en el esquema `public`, el esquema por defecto de PostgreSQL, que es el que declara el modelo de ajustes del framework.

```sql
CREATE TABLE settings (
    id          uuid        NOT NULL,
    key         text        NOT NULL,
    value       text        NOT NULL,
    is_secret   boolean     NOT NULL DEFAULT false,
    created_at  timestamptz NOT NULL,
    updated_at  timestamptz NOT NULL,
    CONSTRAINT pk_settings PRIMARY KEY (id),
    CONSTRAINT uq_settings_key UNIQUE (key)
);

COMMENT ON TABLE settings IS 'Ajustes de la aplicación leídos por el proveedor de configuración.';
COMMENT ON COLUMN settings.key IS 'Clave del ajuste con la forma sección:clave (por ejemplo, session:idleTime).';
COMMENT ON COLUMN settings.value IS 'Valor como texto; base64(nonce + texto cifrado) cuando is_secret es true.';
COMMENT ON COLUMN settings.is_secret IS 'True cuando el valor está cifrado con la clave maestra.';
```

Excepción documentada: los nombres de columna `key` y `value` los fija el proveedor; no son palabras reservadas en PostgreSQL, por lo que se aceptan. Los valores marcados con `is_secret` se guardan **cifrados** (ver la guía de seguridad) y nunca en claro.

## 11. Resumen de restricciones

| Acción | Permitido |
|---|---|
| Nombres en un idioma distinto del inglés, o que no estén en `snake_case`, o con acentos, espacios o identificadores entrecomillados | ❌ |
| Nombrar columnas en `camelCase` para coincidir con el contrato de red | ❌ |
| Usar palabras reservadas como nombres, o abreviaturas sin explicar | ❌ |
| Depender de nombres generados por el motor para restricciones e índices | ❌ |
| Una tabla sin clave primaria | ❌ |
| Una clave primaria distinta de un UUID v7 llamado `id`, o un identificador generado solo por la base de datos | ❌ |
| Claves naturales como claves primarias | ❌ |
| Dinero en coma flotante, o fechas e instantes guardados como texto | ❌ |
| Instantes guardados en una zona horaria local o sin zona horaria | ❌ |
| Columnas que admiten nulos por defecto, o cadenas vacías y valores centinela para indicar ausencia | ❌ |
| Relaciones sin clave foránea declarada (salvo las documentadas entre bases de datos distintas) | ❌ |
| `CASCADE` entre agregados | ❌ |
| Relaciones polimórficas `target_type` + `target_id` | ❌ |
| Listas guardadas en una sola columna | ❌ |
| Datos consultados o restringidos escondidos dentro de un JSON | ❌ |
| Una tabla sin `created_at` y `updated_at` (salvo excepciones documentadas) | ❌ |
| Borrado lógico sin una razón de negocio o legal documentada, o indicadores `is_deleted` | ❌ |
| Guardar contraseñas, o datos sensibles no identificados como tales en el modelo | ❌ |
| Guardar ficheros binarios en la base de datos por defecto | ❌ |
| Desnormalización sin documentar, o un cambio de modelo sin actualizar su documentación | ❌ |

## 12. Lista de comprobación rápida

**Al diseñar o cambiar el modelo**
- [ ] Las tablas están en `snake_case` y en plural, las columnas en `snake_case` y en singular, todo en inglés y con nombres coherentes entre tablas.
- [ ] Toda tabla tiene una clave primaria UUID v7 llamada `id`, generada por la aplicación.
- [ ] Los tipos son los más específicos; el dinero es entero en unidades menores; los instantes son timestamps con zona horaria en UTC.
- [ ] Las columnas son `NOT NULL` salvo que `NULL` tenga un significado documentado.
- [ ] Los valores únicos de negocio tienen `UNIQUE`; las reglas sobre una sola fila tienen `CHECK`; toda relación tiene una `FOREIGN KEY`.
- [ ] Las restricciones y los índices tienen nombres explícitos según los patrones de la sección 2.
- [ ] El comportamiento al borrar de cada clave foránea se elige deliberadamente (`RESTRICT` por defecto).
- [ ] Toda tabla tiene `created_at` y `updated_at` (o una excepción documentada).
- [ ] El borrado es físico, o la excepción de borrado lógico está documentada con su periodo de retención.
- [ ] El modelo está en 3FN; cualquier desnormalización, columna JSON o excepción está documentada con su motivo.
- [ ] Las columnas personales y sensibles están identificadas; solo se modelan los datos necesarios.
- [ ] El diagrama entidad-relación y los comentarios de tablas y columnas están actualizados (en los documentos en inglés y en español).
- [ ] La tabla `settings` del proveedor de configuración sigue la sección 10.1; sus secretos se guardan cifrados.
