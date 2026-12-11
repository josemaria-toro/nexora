# Guía de diseño de interfaz (UI)

Esta guía define el sistema de diseño de las interfaces web: fuente e iconos, tokens, paleta de colores para tema claro y oscuro, rejilla por resolución, catálogo de componentes y las instrucciones para diseñarlos e implementarlos.

> [English version](english.md)

> **Ejemplo visual interactivo:** [`example/index.html`](example/index.html) — renderiza todos los componentes, la paleta, la tipografía, los iconos y la rejilla, con tema claro/oscuro. Ábrelo directamente en el navegador (no requiere servidor ni conexión: fuentes e iconos están incluidos en `example/fonts/`). Este documento define las reglas; el HTML es la referencia visual y debe mantenerse sincronizado. La página de ejemplo está escrita en inglés.

## 1. Resumen

Todo proyecto de interfaz debe cumplir:

- **Fuente**: Montserrat, autoalojada; **iconos**: Google Material Icons, autoalojados (ver §2).
- **Color**: 6 colores base más 4 semánticos (éxito, info, aviso, error), con tema claro y oscuro y contraste WCAG 2.0 AA.
- **Rejilla**: 4 / 8 / 12 columnas según la resolución (móvil / tablet / escritorio).
- **Pila recomendada**: React + Tailwind (tokens semánticos), primitivos accesibles sin estilo (Radix UI o equivalente), Recharts, React Hook Form + Zod, TanStack Table. RTL mediante propiedades lógicas (`ms-`/`me-`, `rtl:rotate-180`).

Principios:

1. **Tokens semánticos únicos**: color, espaciado, radio y alturas de control se centralizan; ningún módulo inventa reglas visuales locales.
2. **Una acción primaria por zona de decisión**; el resto son secondary / outline / soft / destructive.
3. **Estados de primera clase**: loading, empty, filtered-empty y error pertenecen al componente (tabla, gráfico, formulario), no a la página.
4. **Composición antes que creación**: primitivo → composición compartida → componente de dominio (último recurso).
5. **Datos desacoplados**: las páginas importan un contrato de repositorio tipado (mock hoy, REST/GraphQL mañana).
6. **Accesibilidad y RTL de serie**: skip link, `aria-*`, foco visible, propiedades lógicas.

## 2. Fuente e iconos (autocontenidos)

### 2.1 Fuente por defecto: **Montserrat**

Debe servirse **desde el propio sitio** (sin `fonts.googleapis.com` en producción) para evitar dependencias externas, bloqueos de privacidad (RGPD) y fallos sin conexión.

**Descarga / referencia oficial (Google Fonts)**

| Formato | URL |
|---|---|
| Página de la familia (descarga ZIP con TTF estáticos y variable) | https://fonts.google.com/specimen/Montserrat |
| **TTF** variable (todos los pesos 100–900) | https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf |
| **TTF** cursiva variable | https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat-Italic%5Bwght%5D.ttf |
| Repositorio de la familia (todas las variantes) | https://github.com/google/fonts/tree/main/ofl/montserrat |
| **WOFF2** latin (variable 100–900) | https://fonts.gstatic.com/s/montserrat/v31/JTUSjIg1_i6t8kCHKm459Wlhyw.woff2 |
| **WOFF2** latin-ext (variable) | https://fonts.gstatic.com/s/montserrat/v31/JTUSjIg1_i6t8kCHKm459Wdhyzbi.woff2 |
| **WOFF** 400 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCtr6Hw5aXw.woff |
| **WOFF** 500 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCtZ6Hw5aXw.woff |
| **WOFF** 600 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCu173w5aXw.woff |
| **WOFF** 700 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCuM73w5aXw.woff |
| CSS de referencia (devuelve WOFF2 según navegador) | https://fonts.googleapis.com/css2?family=Montserrat:wght@100..900&display=swap |

Notas:
- Los hashes de `fonts.gstatic.com` y el número de versión (`v31`) **cambian con las actualizaciones**; para obtener las URL vigentes abre el CSS de referencia con un navegador (WOFF2) o con un User-Agent antiguo, p. ej. IE11 (WOFF), y copia las `url(...)` que devuelva. Los TTF de GitHub son estables.
- Los WOFF de gstatic son subconjuntos *latin* estáticos por peso; el WOFF2 variable cubre todos los pesos con un solo archivo.
- Licencia: SIL Open Font License 1.1 (uso comercial y autoalojado permitido).
- Los archivos ya descargados están en `example/fonts/`.

**Implementación (`@font-face` local)**

```css
@font-face{font-family:'Montserrat';font-weight:100 900;font-display:swap;
  src:url(fonts/Montserrat-latin-variable.woff2) format('woff2');
  unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Montserrat';font-weight:100 900;font-display:swap;
  src:url(fonts/Montserrat-latin-ext-variable.woff2) format('woff2');
  unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1E00-1E9F,U+20A0-20AB,U+20AD-20C0,U+2C60-2C7F,U+A720-A7FF}
/* Respaldo por formato */
@font-face{font-family:'Montserrat Static';font-weight:400;src:url(fonts/Montserrat-400.woff) format('woff')}
@font-face{font-family:'Montserrat TTF';font-weight:100 900;src:url(fonts/Montserrat-Variable.ttf) format('truetype')}
:root{--font:'Montserrat','Montserrat Static','Montserrat TTF',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
body{font-family:var(--font)}
```

Reglas: precargar el WOFF2 *latin* (`<link rel="preload" as="font" type="font/woff2" crossorigin>`); `font-display:swap`; pesos usados 400, 500, 600, 700. Montserrat es una fuente ancha: títulos de máx. 2 líneas en móvil y tamaño mínimo 12 px.

### 2.2 Iconos: **Google Material Icons** (icon font)

Fuente de iconos oficial de Google, también autoalojada. Los iconos se escriben como texto (ligaduras): `<span class="mi" aria-hidden="true">home</span>`.

| Formato | URL |
|---|---|
| Catálogo de iconos (buscar nombres) | https://fonts.google.com/icons |
| Guía oficial de uso | https://developers.google.com/fonts/docs/material_icons |
| CSS de referencia | https://fonts.googleapis.com/icon?family=Material+Icons |
| **WOFF2** | https://fonts.gstatic.com/s/materialicons/v145/flUhRq6tzZclQEJ-Vdg-IuiaDsNc.woff2 |
| **WOFF** | https://fonts.gstatic.com/s/materialicons/v145/flUhRq6tzZclQEJ-Vdg-IuiaDsNa.woff |
| **TTF** | https://raw.githubusercontent.com/google/material-design-icons/master/font/MaterialIcons-Regular.ttf |
| Repositorio (también variantes Outlined, Round, Sharp, Two-Tone) | https://github.com/google/material-design-icons/tree/master/font |
| Material Symbols (sucesora, fuente variable con peso/relleno) | https://fonts.google.com/icons?icon.set=Material+Symbols · https://github.com/google/material-design-icons/tree/master/variablefont |

Licencia: Apache 2.0. La versión de `v145` de gstatic cambiará con el tiempo; el TTF de GitHub es estable.

```css
@font-face{font-family:'Material Icons';font-weight:400;font-display:block;
  src:url(fonts/MaterialIcons-Regular.woff2) format('woff2'),
      url(fonts/MaterialIcons-Regular.woff) format('woff'),
      url(fonts/MaterialIcons-Regular.ttf) format('truetype')}
.mi{font-family:'Material Icons';font-weight:400;font-style:normal;font-size:var(--icon,18px);line-height:1;
  letter-spacing:normal;text-transform:none;display:inline-block;white-space:nowrap;word-wrap:normal;
  direction:ltr;font-feature-settings:'liga';-webkit-font-smoothing:antialiased}
```

Reglas:
- Tamaños: **16 / 18 / 20 px** (24 px en tiles y cuadrículas); color heredado (`currentColor`), contraste ≥ 3:1.
- Decorativos con `aria-hidden="true"`; un botón de solo icono lleva `aria-label`.
- `font-display:block` evita mostrar el texto de la ligadura mientras carga; precargar el WOFF2.
- Iconos con significado direccional (flechas, chevrons) se espejan en RTL.
- Un solo estilo de icono (Filled) en todo el producto; no mezclar familias.

## 3. Tokens base

### 3.1 Tipografía — familia Montserrat (ver §2.1)

| Rol | Tamaño / interlineado · peso | Clases Tailwind |
|---|---|---|
| Título de página | 24/32 · 700 | `text-2xl font-bold leading-8 tracking-tight` |
| Heading | 20/28 · 600 | `text-xl font-semibold leading-7 tracking-tight` |
| Título de sección | 18/26 · 600 | `text-lg font-semibold tracking-tight` |
| Título de card | 16/24 · 600 | `text-base font-semibold leading-6` |
| Cuerpo enfatizado | 15/22 · 500 | `text-[0.9375rem] font-medium` |
| Cuerpo por defecto | 14/20 · 400 | `text-sm leading-5` |
| Metadatos compactos | 13/18 · 400–600 | `text-compact` (token propio) |
| Eyebrow / micro label | 12/16 · 600, MAYÚSCULAS | `text-xs font-semibold uppercase tracking-wider` |
| KPI | 28–32 / 36–40 · 700 | — |

Interlineado y tamaños pensados para Montserrat (fuente ancha). Letter-spacing: cuerpo 0, heading −0.01em, display −0.02em, etiquetas en mayúscula +0.04em. El 12 px se reserva para micro-labels; metadatos normales usan 13–14 px.

### 3.2 Espaciado, radio, alturas

- Escala de espaciado (px): **4, 8, 12, 16, 20, 24, 32, 40, 48**.
- Radio base: **10 px** (`--radius: .625rem`); excepciones semánticas: badge píldora y avatar redondo.
- Padding de contenido de página: **16 / 20 / 24** (móvil / tablet / escritorio).
- Gap entre secciones: **20 / 24 / 32** (compacto / defecto / amplio).
- Padding de card: **20 (móvil) / 24 (escritorio)**.
- Alturas de control: **36 / 40 / 44** (small / default / large).
- Iconos (Material Icons): **16 / 18 / 20**.
- Contenedor de página: `mx-auto w-full max-w-screen-2xl flex flex-col gap-6`.

### 3.3 Tonos semánticos

`primary · success · info · warning · destructive · neutral` — cada uno con su par `*-foreground`. Se usan en Button, Badge, Alert, Progress, Metric Card, Timeline y gráficos.

## 4. Paleta propuesta: 6 colores + 4 semánticos (WCAG 2.0 AA)

Colección de **6 colores base** (mismo rol en ambos temas, distinto valor) y, aparte, 4 colores de estado. Todos los valores se verificaron con la fórmula de luminancia relativa WCAG 2.0.

**Criterios aplicados**
- Texto normal ≥ **4.5:1**; texto grande (≥ 18 pt o 14 pt negrita) ≥ 3:1 (SC 1.4.3).
- Para bordes de controles de formulario, iconos funcionales y anillo de foco se exige además ≥ **3:1** (buena práctica de WCAG 2.1 SC 1.4.11; se adopta aunque se pida 2.0).
- Nunca comunicar estado **solo con color**: acompañar con icono + texto (SC 1.4.1).

### 4.1 Los 6 colores base

| # | Rol | Uso | Claro | Oscuro |
|---|---|---|---|---|
| 1 | **Primary** | Acción principal, enlaces, foco, selección | `#1D4ED8` | `#7CA7FF` |
| 2 | **Secondary** | Acciones secundarias, etiquetas de apoyo, serie 2 de gráficos | `#0F766E` | `#2DD4BF` |
| 3 | **Accent** | Destacados, promociones, serie 3 de gráficos | `#A21CAF` | `#E879F9` |
| 4 | **Neutral** | Iconos, texto secundario fuerte, serie neutra | `#334155` | `#CBD5E1` |
| 5 | **Surface / Background** | Fondo de página (`bg`) y de cards (`surface`) | bg `#F8FAFC` · surface `#FFFFFF` | bg `#0B1220` · surface `#131C2E` |
| 6 | **Ink (texto)** | Texto principal y títulos | `#0F172A` | `#F1F5F9` |

Derivados obligatorios (no cuentan como colores adicionales):

| Token | Claro | Oscuro | Notas |
|---|---|---|---|
| `muted-foreground` | `#475569` | `#A8B3C5` | Texto secundario |
| `border` (decorativo, cards/divisores) | `#CBD5E1` | `#3B4A63` | Solo separadores; no es el borde de un control |
| `border-strong` (controles, inputs) | `#64748B` | `#7486A3` | ≥ 3:1 |
| `ring` (foco, 2 px + offset 2) | = primary | = primary | ≥ 3:1 |
| `on-primary/secondary/accent` | `#FFFFFF` | `#0B1220` | Texto sobre relleno |

### 4.2 Colores semánticos (adicionales)

| Estado | Claro (fondo/texto sobre blanco) | Oscuro | Uso |
|---|---|---|---|
| **Success** | `#15803D` | `#4ADE80` | Guardado, activo, pagado |
| **Info** | `#0369A1` | `#38BDF8` | Procesando, ayuda |
| **Warning** | `#B45309` (texto/icono) · fondo suave `#FEF3C7` + texto `#78350F` | `#FBBF24` | Pendiente, revisión |
| **Error / Destructive** | `#B91C1C` | `#F87171` | Fallo, borrar |

En tema oscuro el texto sobre relleno semántico es `#0B1220`; en claro es `#FFFFFF`.

### 4.3 Contrastes verificados

**Tema claro** (sobre `bg #F8FAFC` / `surface #FFFFFF`)

| Par | Ratio |
|---|---|
| Ink `#0F172A` | 17.1 / 17.9 |
| Muted `#475569` | 7.2 / 7.6 |
| Primary `#1D4ED8` | 6.4 / 6.7 |
| Secondary `#0F766E` | 5.2 / 5.5 |
| Accent `#A21CAF` | 6.0 / 6.3 |
| Neutral `#334155` | 9.9 / 10.4 |
| Success `#15803D` | 4.8 / 5.0 |
| Info `#0369A1` | 5.7 / 5.9 |
| Warning `#B45309` | 4.8 / 5.0 |
| Error `#B91C1C` | 6.2 / 6.5 |
| Texto blanco sobre primary / secondary / accent | 6.7 / 5.5 / 6.3 |
| Texto blanco sobre success / info / warning / error | 5.0 / 5.9 / 5.0 / 6.5 |
| `#78350F` sobre `#FEF3C7` (alerta warning) | 8.1 |
| `border-strong #64748B` sobre surface / bg | 4.8 / 4.6 |

**Tema oscuro** (sobre `bg #0B1220` / `surface #131C2E`)

| Par | Ratio |
|---|---|
| Ink `#F1F5F9` | 17.1 / 15.5 |
| Muted `#A8B3C5` | 8.8 / 8.0 |
| Primary `#7CA7FF` | 7.9 / 7.2 |
| Secondary `#2DD4BF` | 10.1 / 9.2 |
| Accent `#E879F9` | 7.6 / 6.9 |
| Neutral `#CBD5E1` | 12.6 / 11.5 |
| Success `#4ADE80` | 10.7 / 9.8 |
| Info `#38BDF8` | 8.7 / 8.0 |
| Warning `#FBBF24` | 11.2 / 10.2 |
| Error `#F87171` | 6.8 / 6.2 |
| `#0B1220` sobre primary / secondary / accent | 7.9 / 10.1 / 7.6 |
| `border-strong #7486A3` sobre surface / bg | 4.6 / 5.1 |

> ⚠️ `border` decorativo (1.4–1.9:1) **no** cumple 3:1: úsalo solo en divisores y bordes de card, nunca como único indicador del límite de un input. Todo valor nuevo debe revalidarse antes de entrar en los tokens.

### 4.4 Implementación (CSS variables + Tailwind)

```css
:root {
  --radius: .625rem;
  --background: #F8FAFC;   --foreground: #0F172A;
  --card: #FFFFFF;         --card-foreground: #0F172A;
  --primary: #1D4ED8;      --primary-foreground: #FFFFFF;
  --secondary: #0F766E;    --secondary-foreground: #FFFFFF;
  --accent: #A21CAF;       --accent-foreground: #FFFFFF;
  --neutral: #334155;
  --muted-foreground: #475569;
  --border: #CBD5E1;       --input: #64748B;   --ring: #1D4ED8;
  --success: #15803D; --info: #0369A1; --warning: #B45309; --destructive: #B91C1C;
  --warning-soft: #FEF3C7; --warning-soft-foreground: #78350F;
  --on-solid: #FFFFFF;
  --chart-1: var(--primary); --chart-2: var(--secondary); --chart-3: var(--accent);
  --chart-4: var(--warning); --chart-5: var(--neutral);
}
.dark {
  --background: #0B1220;   --foreground: #F1F5F9;
  --card: #131C2E;         --card-foreground: #F1F5F9;
  --primary: #7CA7FF;      --primary-foreground: #0B1220;
  --secondary: #2DD4BF;    --secondary-foreground: #0B1220;
  --accent: #E879F9;       --accent-foreground: #0B1220;
  --neutral: #CBD5E1;
  --muted-foreground: #A8B3C5;
  --border: #3B4A63;       --input: #7486A3;   --ring: #7CA7FF;
  --success: #4ADE80; --info: #38BDF8; --warning: #FBBF24; --destructive: #F87171;
  --on-solid: #0B1220;
}
```

**Mecánica del tema:** script inline en `<head>` que lee `localStorage` (`theme`: `light | dark | system`), aplica clase `dark`/`light` en `<html>` y `color-scheme` **antes del primer pintado** (evita parpadeo). Replicar siempre con opción "system" por defecto.

**Gráficos:** 5 colores de serie (`chart-1…5`), alineados entre temas. Con 5 series no depender del color: añadir patrones/marcadores y etiquetas directas o leyenda con texto.

## 5. Modelo de rejilla por resolución (propuesta)

Basada en los breakpoints Tailwind (`sm 640 · md 768 · lg 1024 · xl 1280 · 2xl 1536`) y paddings de contenido de 16/20/24. Se puede ver en vivo en la sección «Grid» de [`example/index.html`](example/index.html).

| Dispositivo | Rango | Breakpoint | Columnas | Gutter | Margen de contenido | Ancho máx. contenido | Navegación |
|---|---|---|---|---|---|---|---|
| Móvil | < 640 | base | **4** | 16 | 16 | fluido | Drawer (sheet) + topbar |
| Móvil grande / tablet vertical | 640–767 | `sm` | **4** (cards en 2 col) | 16 | 16 | fluido | Drawer |
| Tablet | 768–1023 | `md` | **8** | 20 | 20 | fluido | Drawer o sidebar mini |
| Portátil | 1024–1279 | `lg` | **12** | 20 | 24 | fluido | Sidebar fija (estándar/compacta) |
| Escritorio | 1280–1535 | `xl` | **12** | 24 | 24 | fluido | Sidebar estándar |
| Escritorio ancho | ≥ 1536 | `2xl` | **12** | 24 | 24 | **1536 centrado** (`max-w-screen-2xl`) | Sidebar estándar |

**Patrones de reflow**

| Patrón | Móvil | Tablet (`md`) | `lg` | `xl` |
|---|---|---|---|---|
| KPI / Metric cards | 1 col | `sm:grid-cols-2` | 2 | `xl:grid-cols-4` |
| Cards de contenido en 2 bloques | 1 | 1 | 1–2 | `xl:grid-cols-2` (`grid gap-5 xl:grid-cols-2`) |
| Formularios | 1 col | `md:grid-cols-2` | 2 | 2 (máx. 3) |
| Tabla de datos | **Cards responsive** con campos clave y acciones | Tabla con columnas ocultables | Tabla completa | Tabla completa |
| Gráficos | Ancho completo, altura fija | 1–2 por fila | 2 | 2–3 |

Reglas: gap entre cards 20 px (`gap-5`); entre secciones 24 px (`gap-6`); sin scroll horizontal de página (la tabla se convierte en cards, no en overflow); zonas táctiles ≥ 44×44 px en móvil (control *large*); reflow completo a 320 px de ancho y zoom 200 % (SC 1.4.4 / 1.4.10).

**Layout Engine (conmutador de shell):** un mismo árbol de contenido admite varios shells conmutables: *Vertical/Horizontal*, *Standard/Compact/Mini* (ancho de sidebar), *Boxed/Full* (ancho de contenido), *Sticky/Fixed* (cabecera). Las páginas deben ser *layout-agnostic*; el shell cambia navegación, sidebar, ancho y cabecera alrededor de la misma ruta.

## 6. Catálogo de componentes

Inventario objetivo del sistema. Los más reutilizados serán: Button, Card, Badge, Page Header, Input, Progress, Select, Dialog, Chart Container, Chart Tooltip y Label; priorízalos en el diseño y las pruebas.

| Familia (carpeta) | Nº | Componentes |
|---|---|---|
| **UI primitives** (`ui`) | 29 | Accordion, Alert, Avatar, Badge, Breadcrumb, Button, Card, Checkbox, Command, Dialog, Input, Label, Native Select, Pagination, Popover, Progress, Radio Group, Select, Sheet, Switch, Tabs, Textarea, Tooltip… |
| **Compositions** (`shared`) | 12 | Activity Timeline, Empty State, Entity Avatar, Field, Metric Card, Page Header, Quick Action Card, Route Loading, Status badge, Stepper/Workflow steps, Usage progress, Workspace metrics |
| **Forms** (`forms`) | 4 | Form, Form Section, Form Actions, File Upload |
| **Data tables** (`data-table`) | 6 | Data Table, Column Header, Toolbar, View Options, Pagination, State Gallery |
| **Charts** (`charts`) | 6 | Chart Card, Chart Container, Chart Legend, Chart Series Legend, Chart States, Chart Tooltip |
| **Application shell** (`layout`) | 22 | Dashboard Shell, Desktop Sidebar, Mobile drawer, Brand, Global Search, Command Center Dialog, Command Result Row, App Launcher, Notifications, Profile menu, Fullscreen Toggle, Breadcrumbs, Layout/Menu builder… |
| **Providers** | 3 | Locale, Presentation, Theme |
| **Accessibility** | 1 | Skip Link |

## 7. Especificación de diseño e implementación por componente

**Referencia visual de cada bloque** (`example/index.html`): colores `#colors` · tipografía `#typography` · iconos `#icons` · rejilla `#grid` · botones, badges y alertas `#actions` · formularios `#forms` · tarjetas, timeline, progreso, vacío/carga `#cards` · tabs, accordion, popover, sheet, dialog `#disclosure` · breadcrumb, paginación, command menu `#navigation` · tabla `#table` · gráficos `#charts` · shell `#shell`.

Reglas comunes a **todos**: radio 10 px (salvo badge/avatar), foco visible con `ring` 2 px + offset, estados `hover / focus-visible / active / disabled / loading`, tokens (no hex sueltos), propiedades lógicas para RTL, `aria-*` correcto, textos de interfaz en 13–14 px.

### 7.1 Tokens y primitivos

**Button** — variantes `primary | secondary | outline | soft | destructive` (+ ghost para paginación/iconos). Alturas 36/40/44 con el mismo radio, foco, disabled y loading. Icono opcional a la izquierda (16–18 px, `gap-2`). Una primary por zona de decisión. Botón solo-icono: `aria-label` obligatorio.

**Badge** — variantes `primary, success, info, warning, destructive, neutral`; forma píldora. Siempre texto (no solo punto de color). Mapa de estado estándar: Active→success, Pending→warning, Processing→info, Failed→destructive, Archived→neutral.

**Card** — `Card > CardHeader(Title + Description) > CardContent > CardFooter`. Fondo `card`, borde `border`, padding 20/24. Título 16/24 · 600.

**Alert** — variantes `success | warning | destructive | info`: icono (16 px, color del tono) + título + descripción. Fondo suave, texto con contraste ≥ 4.5:1 (usar par `warning-soft`). `role="alert"` solo para errores/urgentes; `role="status"` para el resto.

**Field + Form controls** — `Field(label, htmlFor, description, error, required)`: `grid gap-2`; label arriba; asterisco `aria-hidden` en `text-destructive`; mensaje de error (13 px, 500, destructive) **sustituye** a la descripción; vincular con `aria-describedby` y `aria-invalid`. Controles: Input, Textarea, Select (Radix) y Native Select, Checkbox, Radio Group, Switch. Alto 40 px, borde `input` (`border-strong`). Checkbox/Switch dentro de bloque `rounded-lg border p-4` con título + ayuda.

**Estado vacío (Empty State)** — contenedor `min-h-56`, borde discontinuo, icono 20 px en cuadro `primary/10`, título 16 · 600, texto `max-w-md` 14 px muted, acción opcional.

**Eyebrow + Page Header** — eyebrow 12 px mayúsculas, título 24 · 700, descripción, slot de acciones a la derecha (en móvil bajan debajo).

### 7.2 Composiciones y política de reutilización

**Política de reutilización**: 1) usar un primitivo, 2) reutilizar una composición, 3) crear UI de dominio al final. Incluye: Metric Card, Quick Action Card, Activity Timeline, Stepper (`complete | current | upcoming`), Tabs de navegación (`overview/forms/tables/charts`), Progress (valor 72 %), Status badge y Empty State.

- **Metric Card**: label 13 px muted, valor KPI 28–32 · 700, tendencia con tono semántico + flecha/texto ("vs previous 30 days"), helper e icono en tile tonal.
- **Activity Timeline**: lista con `divide-y`, icono por tono, título 14 · 500, descripción 13 px, hora a la derecha.
- **Stepper**: tres estados con icono/numeral y texto; paso actual `aria-current="step"`.
- **Quick Action Card**: icono + título + descripción corta, entero clicable.

### 7.3 Navegación

**Breadcrumb** — `nav aria-label="breadcrumb"`, separadores lógicos (se invierten en RTL), último elemento `aria-current="page"`.
**Pagination** — `nav` + lista; botones *Previous/Next* (texto oculto bajo `sm`, flecha con `rtl:rotate-180`, `aria-label` "Go to previous/next page"); página activa `aria-current="page"` en variante primaria; elipsis con `sr-only "More pages"`.
**Command menu** — `Command > Input + List > Group(heading) > Item(icon, label, Shortcut)` con separadores; filtrado en cliente.
**Menu editor** (builder): cada ítem puede ser *Direct link*, *Dropdown 1 col* o *Mega menu* (columnas Image / Link / Header); pestañas Vertical · Horizontal · Footer · Mobile.

### 7.4 Divulgación y overlays

- **Tabs** — segmentan contenido sin cambiar el ritmo visual; reutilizables para detalle de cliente/producto/proyecto e historial. Flechas de teclado entre pestañas.
- **Accordion** — FAQ, filtros y configuración densa; un único trigger por fila, `aria-expanded`.
- **Popover** — contexto compacto (p. ej. filtro rápido con preset); cierre con Esc, foco devuelto al trigger.
- **Sheet / Drawer** — flujos grandes: ajustes, filtros, detalle y menú móvil; con título, contenido y footer de acciones (Cancel/Save). Dialog modal atrapa foco.
Regla: *popover para contexto pequeño, sheet para flujos mayores*.

### 7.5 Buscador de comandos y command center

- **Global Search / Command Dialog** (Ctrl/Cmd + K): un **registro único tipado** alimenta páginas, recursos (User, Order, Product, Invoice, Project, Support/Ticket), acciones rápidas, favoritos y recientes. Placeholder "Search pages, resources and actions…". Resultado = icono + título + contexto (`Support · High priority · Awaiting reply`).
- **Atajos**: Alt C (cliente), Alt P (producto), Alt I (factura).
- **Favoritos** en `localStorage`; **recientes** con límite estricto de 6.
- **Composición de un command center de negocio (6 bloques, en este orden)**: 1 Contexto (título, alcance, rango, acción primaria) → 2 Salud (pocos KPIs con estado/tendencia) → 3 Atención (excepciones, riesgos, aprobaciones con responsable) → 4 Trabajo (colas/registros accionables) → 5 Evidencia (trazas, auditoría, política) → 6 Traspasos (enlaces a espacios especialistas).

### 7.6 Formularios avanzados

Stack: **React Hook Form + Zod**; valores tipados separados de la persistencia (API-ready).
- Controles base, **fecha/hora** sin dependencia de picker pesado, **campos condicionales** (`watch`), **repeaters** con `useFieldArray`, **wizard multipaso** (Project basics → Ownership and dates → Access & notifications → resumen), **file upload** drag & drop con política de cliente y estados de rechazo (el escaneo es del backend).
- Mensajes de error por campo, contador de caracteres ("/240"), estado *dirty*, acciones `Form Actions` (Reset outline + Save primary, alineadas a la derecha en el footer).
- Estructura: `Form > FormSection(title, description) > Field…`. Validar al enviar y al salir del campo; foco al primer error y resumen accesible.

### 7.7 Tabla de datos

Un motor **headless tipado** (TanStack) con estilo Tailwind propio.
- Toolbar: búsqueda global ("Search customers…"), **3 filtros facetados**, `View Options` (visibilidad de columnas), reset.
- Cabeceras ordenables (asc/desc/ocultar) con `aria-sort`.
- Selección de filas (checkbox "Select all rows on current page"), **acciones masivas**, **expansión de fila**, **exportación CSV**, paginación ("Rows per page", primera/anterior/siguiente/última, "Page x of y").
- **Móvil: cards** con campos clave y acciones de fila.
- Estados de primera clase: *loading*, *empty* ("No records found"), *filtered-empty* ("Try adjusting your search or filters."), *error* ("Unable to load table data" + reintento). Una galería de estados (State Gallery) documenta cada uno.
- Mismo motor para Customer, Product, Invoice…; solo cambian columnas, filtros y acciones.

### 7.8 Capa de datos

Arquitectura (no UI visual): **1 Dominio** (tipos, filtros, datos de muestra de Customer/Product/Order/User) → **2 Repositorio** (búsqueda, paginación y orden con contratos tipados y async) → **3 Adaptador** (sustituir el mock por REST/GraphQL sin tocar páginas). Los componentes de página nunca importan arrays mock ni clientes de BD.

### 7.9 Gráficos

Base **Recharts** con `Chart Container` (responsive), `Chart Card`, `Chart Tooltip`, `Chart Legend / Series Legend` y `Chart States`.
Tipos documentados: Line (con objetivo), Area, Bar agrupado, Bar apilado, Bar horizontal (etiquetas largas), Pie, Donut, Radar, Radial (objetivo anual), Scatter, Composed (barras+líneas), Funnel, Sparkline (KPI sin ejes).
Reglas: máx. 5 colores semánticos (`chart-1…5`) iguales en ambos temas; tooltip y leyenda compartidos; **estados Loading (skeleton), Empty ("No chart data yet") y Error aislado ("Could not load visualization")** sin colapsar el dashboard; controles de periodo/compare/export en la cabecera del card. Accesibilidad: título + descripción textual, leyenda con texto, alternativa tabular o `aria-label` resumido, no usar solo color.

### 7.10 Composiciones de negocio

Activity Timeline, Metric Card, Quick Action Cards (Create product / Invite member / Create invoice / Add webhook), **Workspace metrics** (pares etiqueta/valor compactos: invitaciones, miembros, almacenamiento "68 GB of 100 GB", llamadas API), **Usage progress** (barra con tokens), checklist de onboarding. Todas construidas con los mismos tokens, nunca con marcado propio de página.

### 7.11 Application shell

`Dashboard Shell = Topbar + Sidebar (desktop colapsable / drawer móvil) + Content`.
- **Sidebar responsive**: expandida, compacta y drawer móvil; navegación desde un **registro único de rutas** (config separada de los datos).
- **Topbar**: breadcrumbs, búsqueda global (Ctrl/Cmd+K), app launcher (accesos rápidos), notificaciones (estado no leído, tono, vista previa; proveedor realtime compartido), menú de perfil (cuenta, preferencias, ayuda, cerrar sesión), selector de tema/idioma, pantalla completa.
- **Skip Link** como primer elemento focusable; landmarks `header`, `nav`, `main`.

### 7.12 Layout engine

Panel de configuración con **presets** (un clic aplica una configuración completa), "Fine tune" independiente (navegación Vertical/Horizontal, sidebar Standard/Compact/Mini, ancho Boxed/Full, cabecera Sticky/Fixed), vista previa en vivo, "Current layout state" y "Reset layout". Implementar como estado persistido (localStorage) que solo cambia clases del shell; las páginas no se duplican.

## 8. Checklist de implementación y QA

Antes de dar por terminado un componente o pantalla:

- [ ] Usar solo tokens (`bg-primary`, `text-muted-foreground`…); prohibido hex en componentes.
- [ ] Verificar contraste de cada nueva combinación (≥ 4.5:1 texto, ≥ 3:1 UI) en **ambos** temas.
- [ ] Foco visible en todo elemento interactivo; orden de tabulación lógico; atajos sin conflicto con lectores de pantalla.
- [ ] Todo estado (error, éxito, tendencia) = color + icono + texto.
- [ ] Formularios: label asociado, error con `aria-describedby`, `required` indicado.
- [ ] Tablas/gráficos con estados loading/empty/error y alternativa móvil/textual.
- [ ] Probar en 320, 768, 1024, 1280 y 1536 px; zoom 200 %; RTL; `prefers-color-scheme` y `prefers-reduced-motion`.
- [ ] Herramientas: axe / Lighthouse, Storybook con addon a11y, test de contraste automatizado sobre el archivo de tokens.
