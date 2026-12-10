# User Interface Design Guide (UI)

This guide defines the design system for web interfaces: font and icons, tokens, color palette for light and dark themes, grid by resolution, component catalog, and the instructions to design and implement them.

> [Spanish version](spanish.md)

> **Interactive visual example:** [`example/index.html`](example/index.html) — renders all components, the palette, typography, icons, and the grid, with a light/dark theme switch. Open it directly in the browser (no server or connection required: fonts and icons are bundled in `example/fonts/`). This document defines the rules; the HTML is the visual reference and must be kept in sync.

## 1. Summary

Every interface project must meet the following:

- **Font**: Montserrat, self-hosted; **icons**: Google Material Icons, self-hosted (see §2).
- **Color**: 6 base colors plus 4 semantic ones (success, info, warning, error), with light and dark themes and WCAG 2.0 AA contrast.
- **Grid**: 4 / 8 / 12 columns depending on resolution (mobile / tablet / desktop).
- **Recommended stack**: React + Tailwind (semantic tokens), unstyled accessible primitives (Radix UI or equivalent), Recharts, React Hook Form + Zod, TanStack Table. RTL through logical properties (`ms-`/`me-`, `rtl:rotate-180`).

Principles:

1. **Single semantic tokens**: color, spacing, radius, and control heights are centralized; no module invents local visual rules.
2. **One primary action per decision area**; the rest are secondary / outline / soft / destructive.
3. **First-class states**: loading, empty, filtered-empty, and error belong to the component (table, chart, form), not to the page.
4. **Composition before creation**: primitive → shared composition → domain component (last resort).
5. **Decoupled data**: pages import a typed repository contract (mock today, REST/GraphQL tomorrow).
6. **Accessibility and RTL built in**: skip link, `aria-*`, visible focus, logical properties.

## 2. Font and icons (self-contained)

### 2.1 Default font: **Montserrat**

It must be served **from the site itself** (no `fonts.googleapis.com` in production) to avoid external dependencies, privacy blocking (GDPR), and failures when offline.

**Official download / reference (Google Fonts)**

| Format | URL |
|---|---|
| Family page (ZIP download with static and variable TTFs) | https://fonts.google.com/specimen/Montserrat |
| Variable **TTF** (all weights 100–900) | https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat%5Bwght%5D.ttf |
| Variable italic **TTF** | https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/Montserrat-Italic%5Bwght%5D.ttf |
| Family repository (all variants) | https://github.com/google/fonts/tree/main/ofl/montserrat |
| **WOFF2** latin (variable 100–900) | https://fonts.gstatic.com/s/montserrat/v31/JTUSjIg1_i6t8kCHKm459Wlhyw.woff2 |
| **WOFF2** latin-ext (variable) | https://fonts.gstatic.com/s/montserrat/v31/JTUSjIg1_i6t8kCHKm459Wdhyzbi.woff2 |
| **WOFF** 400 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCtr6Hw5aXw.woff |
| **WOFF** 500 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCtZ6Hw5aXw.woff |
| **WOFF** 600 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCu173w5aXw.woff |
| **WOFF** 700 | https://fonts.gstatic.com/s/montserrat/v31/JTUHjIg1_i6t8kCHKm4532VJOt5-QNFgpCuM73w5aXw.woff |
| Reference CSS (returns WOFF2 depending on the browser) | https://fonts.googleapis.com/css2?family=Montserrat:wght@100..900&display=swap |

Notes:
- The `fonts.gstatic.com` hashes and the version number (`v31`) **change with updates**; to get the current URLs, open the reference CSS with a browser (WOFF2) or with an old User-Agent, e.g. IE11 (WOFF), and copy the `url(...)` values it returns. The GitHub TTFs are stable.
- The gstatic WOFF files are static *latin* subsets per weight; the variable WOFF2 covers all weights in a single file.
- License: SIL Open Font License 1.1 (commercial use and self-hosting allowed).
- The already downloaded files are in `example/fonts/`.

**Implementation (local `@font-face`)**

```css
@font-face{font-family:'Montserrat';font-weight:100 900;font-display:swap;
  src:url(fonts/Montserrat-latin-variable.woff2) format('woff2');
  unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Montserrat';font-weight:100 900;font-display:swap;
  src:url(fonts/Montserrat-latin-ext-variable.woff2) format('woff2');
  unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1E00-1E9F,U+20A0-20AB,U+20AD-20C0,U+2C60-2C7F,U+A720-A7FF}
/* Fallback by format */
@font-face{font-family:'Montserrat Static';font-weight:400;src:url(fonts/Montserrat-400.woff) format('woff')}
@font-face{font-family:'Montserrat TTF';font-weight:100 900;src:url(fonts/Montserrat-Variable.ttf) format('truetype')}
:root{--font:'Montserrat','Montserrat Static','Montserrat TTF',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
body{font-family:var(--font)}
```

Rules: preload the *latin* WOFF2 (`<link rel="preload" as="font" type="font/woff2" crossorigin>`); `font-display:swap`; weights used are 400, 500, 600, 700. Montserrat is a wide font: titles of at most 2 lines on mobile and a minimum size of 12 px.

### 2.2 Icons: **Google Material Icons** (icon font)

Google's official icon font, also self-hosted. Icons are written as text (ligatures): `<span class="mi" aria-hidden="true">home</span>`.

| Format | URL |
|---|---|
| Icon catalog (search names) | https://fonts.google.com/icons |
| Official usage guide | https://developers.google.com/fonts/docs/material_icons |
| Reference CSS | https://fonts.googleapis.com/icon?family=Material+Icons |
| **WOFF2** | https://fonts.gstatic.com/s/materialicons/v145/flUhRq6tzZclQEJ-Vdg-IuiaDsNc.woff2 |
| **WOFF** | https://fonts.gstatic.com/s/materialicons/v145/flUhRq6tzZclQEJ-Vdg-IuiaDsNa.woff |
| **TTF** | https://raw.githubusercontent.com/google/material-design-icons/master/font/MaterialIcons-Regular.ttf |
| Repository (also Outlined, Round, Sharp, Two-Tone variants) | https://github.com/google/material-design-icons/tree/master/font |
| Material Symbols (successor, variable font with weight/fill) | https://fonts.google.com/icons?icon.set=Material+Symbols · https://github.com/google/material-design-icons/tree/master/variablefont |

License: Apache 2.0. The gstatic `v145` version will change over time; the GitHub TTF is stable.

```css
@font-face{font-family:'Material Icons';font-weight:400;font-display:block;
  src:url(fonts/MaterialIcons-Regular.woff2) format('woff2'),
      url(fonts/MaterialIcons-Regular.woff) format('woff'),
      url(fonts/MaterialIcons-Regular.ttf) format('truetype')}
.mi{font-family:'Material Icons';font-weight:400;font-style:normal;font-size:var(--icon,18px);line-height:1;
  letter-spacing:normal;text-transform:none;display:inline-block;white-space:nowrap;word-wrap:normal;
  direction:ltr;font-feature-settings:'liga';-webkit-font-smoothing:antialiased}
```

Rules:
- Sizes: **16 / 18 / 20 px** (24 px in tiles and grids); inherited color (`currentColor`), contrast ≥ 3:1.
- Decorative icons with `aria-hidden="true"`; an icon-only button carries `aria-label`.
- `font-display:block` avoids showing the ligature text while loading; preload the WOFF2.
- Icons with directional meaning (arrows, chevrons) are mirrored in RTL.
- A single icon style (Filled) across the whole product; do not mix families.

## 3. Base tokens

### 3.1 Typography — Montserrat family (see §2.1)

| Role | Size / line height · weight | Tailwind classes |
|---|---|---|
| Page title | 24/32 · 700 | `text-2xl font-bold leading-8 tracking-tight` |
| Heading | 20/28 · 600 | `text-xl font-semibold leading-7 tracking-tight` |
| Section title | 18/26 · 600 | `text-lg font-semibold tracking-tight` |
| Card title | 16/24 · 600 | `text-base font-semibold leading-6` |
| Emphasized body | 15/22 · 500 | `text-[0.9375rem] font-medium` |
| Default body | 14/20 · 400 | `text-sm leading-5` |
| Compact metadata | 13/18 · 400–600 | `text-compact` (custom token) |
| Eyebrow / micro label | 12/16 · 600, UPPERCASE | `text-xs font-semibold uppercase tracking-wider` |
| KPI | 28–32 / 36–40 · 700 | — |

Line heights and sizes are tuned for Montserrat (a wide font). Letter-spacing: body 0, heading −0.01em, display −0.02em, uppercase labels +0.04em. 12 px is reserved for micro-labels; normal metadata uses 13–14 px.

### 3.2 Spacing, radius, heights

- Spacing scale (px): **4, 8, 12, 16, 20, 24, 32, 40, 48**.
- Base radius: **10 px** (`--radius: .625rem`); semantic exceptions: pill badge and round avatar.
- Page content padding: **16 / 20 / 24** (mobile / tablet / desktop).
- Gap between sections: **20 / 24 / 32** (compact / default / spacious).
- Card padding: **20 (mobile) / 24 (desktop)**.
- Control heights: **36 / 40 / 44** (small / default / large).
- Icons (Material Icons): **16 / 18 / 20**.
- Page container: `mx-auto w-full max-w-screen-2xl flex flex-col gap-6`.

### 3.3 Semantic tones

`primary · success · info · warning · destructive · neutral` — each with its `*-foreground` pair. They are used in Button, Badge, Alert, Progress, Metric Card, Timeline, and charts.

## 4. Proposed palette: 6 colors + 4 semantic (WCAG 2.0 AA)

A collection of **6 base colors** (same role in both themes, different value) and, separately, 4 status colors. All values were verified with the WCAG 2.0 relative luminance formula.

**Criteria applied**
- Normal text ≥ **4.5:1**; large text (≥ 18 pt or 14 pt bold) ≥ 3:1 (SC 1.4.3).
- Form control borders, functional icons, and the focus ring additionally require ≥ **3:1** (WCAG 2.1 SC 1.4.11 best practice; adopted even though 2.0 is requested).
- Never convey status **by color alone**: accompany it with an icon + text (SC 1.4.1).

### 4.1 The 6 base colors

| # | Role | Use | Light | Dark |
|---|---|---|---|---|
| 1 | **Primary** | Main action, links, focus, selection | `#1D4ED8` | `#7CA7FF` |
| 2 | **Secondary** | Secondary actions, supporting labels, chart series 2 | `#0F766E` | `#2DD4BF` |
| 3 | **Accent** | Highlights, promotions, chart series 3 | `#A21CAF` | `#E879F9` |
| 4 | **Neutral** | Icons, strong secondary text, neutral series | `#334155` | `#CBD5E1` |
| 5 | **Surface / Background** | Page background (`bg`) and card background (`surface`) | bg `#F8FAFC` · surface `#FFFFFF` | bg `#0B1220` · surface `#131C2E` |
| 6 | **Ink (text)** | Main text and titles | `#0F172A` | `#F1F5F9` |

Mandatory derivatives (they do not count as additional colors):

| Token | Light | Dark | Notes |
|---|---|---|---|
| `muted-foreground` | `#475569` | `#A8B3C5` | Secondary text |
| `border` (decorative, cards/dividers) | `#CBD5E1` | `#3B4A63` | Separators only; not a control border |
| `border-strong` (controls, inputs) | `#64748B` | `#7486A3` | ≥ 3:1 |
| `ring` (focus, 2 px + offset 2) | = primary | = primary | ≥ 3:1 |
| `on-primary/secondary/accent` | `#FFFFFF` | `#0B1220` | Text on filled backgrounds |

### 4.2 Semantic colors (additional)

| State | Light (background/text on white) | Dark | Use |
|---|---|---|---|
| **Success** | `#15803D` | `#4ADE80` | Saved, active, paid |
| **Info** | `#0369A1` | `#38BDF8` | Processing, help |
| **Warning** | `#B45309` (text/icon) · soft background `#FEF3C7` + text `#78350F` | `#FBBF24` | Pending, review |
| **Error / Destructive** | `#B91C1C` | `#F87171` | Failure, delete |

In the dark theme the text on a semantic fill is `#0B1220`; in light it is `#FFFFFF`.

### 4.3 Verified contrasts

**Light theme** (over `bg #F8FAFC` / `surface #FFFFFF`)

| Pair | Ratio |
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
| White text on primary / secondary / accent | 6.7 / 5.5 / 6.3 |
| White text on success / info / warning / error | 5.0 / 5.9 / 5.0 / 6.5 |
| `#78350F` on `#FEF3C7` (warning alert) | 8.1 |
| `border-strong #64748B` on surface / bg | 4.8 / 4.6 |

**Dark theme** (over `bg #0B1220` / `surface #131C2E`)

| Pair | Ratio |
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
| `#0B1220` on primary / secondary / accent | 7.9 / 10.1 / 7.6 |
| `border-strong #7486A3` on surface / bg | 4.6 / 5.1 |

> ⚠️ The decorative `border` (1.4–1.9:1) does **not** meet 3:1: use it only on dividers and card borders, never as the only indicator of an input's boundary. Every new value must be revalidated before entering the tokens.

### 4.4 Implementation (CSS variables + Tailwind)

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

**Theme mechanics:** an inline script in `<head>` that reads `localStorage` (`theme`: `light | dark | system`), applies the `dark`/`light` class on `<html>` and `color-scheme` **before first paint** (avoids flicker). Always replicate it with "system" as the default option.

**Charts:** 5 series colors (`chart-1…5`), aligned across themes. With 5 series, do not rely on color: add patterns/markers and direct labels or a text legend.

## 5. Grid model by resolution (proposal)

Based on the Tailwind breakpoints (`sm 640 · md 768 · lg 1024 · xl 1280 · 2xl 1536`) and content paddings of 16/20/24. It can be seen live in the "Grid" section of [`example/index.html`](example/index.html).

| Device | Range | Breakpoint | Columns | Gutter | Content margin | Max content width | Navigation |
|---|---|---|---|---|---|---|---|
| Mobile | < 640 | base | **4** | 16 | 16 | fluid | Drawer (sheet) + topbar |
| Large mobile / portrait tablet | 640–767 | `sm` | **4** (cards in 2 cols) | 16 | 16 | fluid | Drawer |
| Tablet | 768–1023 | `md` | **8** | 20 | 20 | fluid | Drawer or mini sidebar |
| Laptop | 1024–1279 | `lg` | **12** | 20 | 24 | fluid | Fixed sidebar (standard/compact) |
| Desktop | 1280–1535 | `xl` | **12** | 24 | 24 | fluid | Standard sidebar |
| Wide desktop | ≥ 1536 | `2xl` | **12** | 24 | 24 | **1536 centered** (`max-w-screen-2xl`) | Standard sidebar |

**Reflow patterns**

| Pattern | Mobile | Tablet (`md`) | `lg` | `xl` |
|---|---|---|---|---|
| KPI / Metric cards | 1 col | `sm:grid-cols-2` | 2 | `xl:grid-cols-4` |
| Content cards in 2 blocks | 1 | 1 | 1–2 | `xl:grid-cols-2` (`grid gap-5 xl:grid-cols-2`) |
| Forms | 1 col | `md:grid-cols-2` | 2 | 2 (max. 3) |
| Data table | **Responsive cards** with key fields and actions | Table with hideable columns | Full table | Full table |
| Charts | Full width, fixed height | 1–2 per row | 2 | 2–3 |

Rules: 20 px gap between cards (`gap-5`); 24 px between sections (`gap-6`); no horizontal page scroll (the table turns into cards, not overflow); touch targets ≥ 44×44 px on mobile (*large* control); full reflow at 320 px width and 200 % zoom (SC 1.4.4 / 1.4.10).

**Layout Engine (shell switcher):** a single content tree supports several switchable shells: *Vertical/Horizontal*, *Standard/Compact/Mini* (sidebar width), *Boxed/Full* (content width), *Sticky/Fixed* (header). Pages must be *layout-agnostic*; the shell changes navigation, sidebar, width, and header around the same route.

## 6. Component catalog

Target inventory of the system. The most reused will be: Button, Card, Badge, Page Header, Input, Progress, Select, Dialog, Chart Container, Chart Tooltip, and Label; prioritize them in design and testing.

| Family (folder) | No. | Components |
|---|---|---|
| **UI primitives** (`ui`) | 29 | Accordion, Alert, Avatar, Badge, Breadcrumb, Button, Card, Checkbox, Command, Dialog, Input, Label, Native Select, Pagination, Popover, Progress, Radio Group, Select, Sheet, Switch, Tabs, Textarea, Tooltip… |
| **Compositions** (`shared`) | 12 | Activity Timeline, Empty State, Entity Avatar, Field, Metric Card, Page Header, Quick Action Card, Route Loading, Status badge, Stepper/Workflow steps, Usage progress, Workspace metrics |
| **Forms** (`forms`) | 4 | Form, Form Section, Form Actions, File Upload |
| **Data tables** (`data-table`) | 6 | Data Table, Column Header, Toolbar, View Options, Pagination, State Gallery |
| **Charts** (`charts`) | 6 | Chart Card, Chart Container, Chart Legend, Chart Series Legend, Chart States, Chart Tooltip |
| **Application shell** (`layout`) | 22 | Dashboard Shell, Desktop Sidebar, Mobile drawer, Brand, Global Search, Command Center Dialog, Command Result Row, App Launcher, Notifications, Profile menu, Fullscreen Toggle, Breadcrumbs, Layout/Menu builder… |
| **Providers** | 3 | Locale, Presentation, Theme |
| **Accessibility** | 1 | Skip Link |

## 7. Design and implementation specification per component

**Visual reference of each block** (`example/index.html`): colors `#colors` · typography `#typography` · icons `#icons` · grid `#grid` · buttons, badges, and alerts `#actions` · forms `#forms` · cards, timeline, progress, empty/loading `#cards` · tabs, accordion, popover, sheet, dialog `#disclosure` · breadcrumb, pagination, command menu `#navigation` · table `#table` · charts `#charts` · shell `#shell`.

Rules common to **all**: 10 px radius (except badge/avatar), visible focus with a 2 px `ring` + offset, states `hover / focus-visible / active / disabled / loading`, tokens (no loose hex values), logical properties for RTL, correct `aria-*`, interface text at 13–14 px.

### 7.1 Tokens and primitives

**Button** — variants `primary | secondary | outline | soft | destructive` (+ ghost for pagination/icons). Heights 36/40/44 with the same radius, focus, disabled, and loading. Optional icon on the left (16–18 px, `gap-2`). One primary per decision area. Icon-only button: `aria-label` mandatory.

**Badge** — variants `primary, success, info, warning, destructive, neutral`; pill shape. Always text (not just a colored dot). Standard status map: Active→success, Pending→warning, Processing→info, Failed→destructive, Archived→neutral.

**Card** — `Card > CardHeader(Title + Description) > CardContent > CardFooter`. `card` background, `border` border, padding 20/24. Title 16/24 · 600.

**Alert** — variants `success | warning | destructive | info`: icon (16 px, tone color) + title + description. Soft background, text with contrast ≥ 4.5:1 (use the `warning-soft` pair). `role="alert"` only for errors/urgent messages; `role="status"` for the rest.

**Field + Form controls** — `Field(label, htmlFor, description, error, required)`: `grid gap-2`; label above; `aria-hidden` asterisk in `text-destructive`; error message (13 px, 500, destructive) **replaces** the description; link with `aria-describedby` and `aria-invalid`. Controls: Input, Textarea, Select (Radix) and Native Select, Checkbox, Radio Group, Switch. 40 px height, `input` border (`border-strong`). Checkbox/Switch inside a `rounded-lg border p-4` block with title + help.

**Empty State** — `min-h-56` container, dashed border, 20 px icon in a `primary/10` square, title 16 · 600, `max-w-md` 14 px muted text, optional action.

**Eyebrow + Page Header** — 12 px uppercase eyebrow, title 24 · 700, description, actions slot on the right (on mobile they move below).

### 7.2 Compositions and reuse policy

**Reuse policy**: 1) use a primitive, 2) reuse a composition, 3) create domain UI last. Includes: Metric Card, Quick Action Card, Activity Timeline, Stepper (`complete | current | upcoming`), navigation Tabs (`overview/forms/tables/charts`), Progress (value 72 %), Status badge, and Empty State.

- **Metric Card**: 13 px muted label, KPI value 28–32 · 700, trend with semantic tone + arrow/text ("vs previous 30 days"), helper and icon in a tonal tile.
- **Activity Timeline**: list with `divide-y`, icon per tone, title 14 · 500, 13 px description, time on the right.
- **Stepper**: three states with icon/numeral and text; current step `aria-current="step"`.
- **Quick Action Card**: icon + title + short description, entirely clickable.

### 7.3 Navigation

**Breadcrumb** — `nav aria-label="breadcrumb"`, logical separators (mirrored in RTL), last item `aria-current="page"`.
**Pagination** — `nav` + list; *Previous/Next* buttons (text hidden below `sm`, arrow with `rtl:rotate-180`, `aria-label` "Go to previous/next page"); active page `aria-current="page"` in primary variant; ellipsis with `sr-only "More pages"`.
**Command menu** — `Command > Input + List > Group(heading) > Item(icon, label, Shortcut)` with separators; client-side filtering.
**Menu editor** (builder): each item can be a *Direct link*, a *Dropdown 1 col*, or a *Mega menu* (Image / Link / Header columns); tabs Vertical · Horizontal · Footer · Mobile.

### 7.4 Disclosure and overlays

- **Tabs** — segment content without changing the visual rhythm; reusable for customer/product/project detail and history. Keyboard arrows between tabs.
- **Accordion** — FAQ, filters, and dense configuration; a single trigger per row, `aria-expanded`.
- **Popover** — compact context (e.g. quick filter with preset); closes with Esc, focus returned to the trigger.
- **Sheet / Drawer** — large flows: settings, filters, detail, and mobile menu; with title, content, and an actions footer (Cancel/Save). A modal dialog traps focus.
Rule: *popover for small context, sheet for larger flows*.

### 7.5 Command menu and command center

- **Global Search / Command Dialog** (Ctrl/Cmd + K): a **single typed registry** feeds pages, resources (User, Order, Product, Invoice, Project, Support/Ticket), quick actions, favorites, and recents. Placeholder "Search pages, resources and actions…". Result = icon + title + context (`Support · High priority · Awaiting reply`).
- **Shortcuts**: Alt C (customer), Alt P (product), Alt I (invoice).
- **Favorites** in `localStorage`; **recents** with a strict limit of 6.
- **Composition of a business command center (6 blocks, in this order)**: 1 Context (title, scope, range, primary action) → 2 Health (a few KPIs with status/trend) → 3 Attention (exceptions, risks, approvals with an owner) → 4 Work (actionable queues/records) → 5 Evidence (traces, audit, policy) → 6 Handoffs (links to specialist workspaces).

### 7.6 Advanced forms

Stack: **React Hook Form + Zod**; typed values separated from persistence (API-ready).
- Base controls, **date/time** without a heavy picker dependency, **conditional fields** (`watch`), **repeaters** with `useFieldArray`, **multi-step wizard** (Project basics → Ownership and dates → Access & notifications → summary), drag & drop **file upload** with client policy and rejection states (scanning is the backend's job).
- Per-field error messages, character counter ("/240"), *dirty* state, `Form Actions` (Reset outline + Save primary, right-aligned in the footer).
- Structure: `Form > FormSection(title, description) > Field…`. Validate on submit and on blur; focus on the first error and an accessible summary.

### 7.7 Data table

A **typed headless** engine (TanStack) with its own Tailwind styling.
- Toolbar: global search ("Search customers…"), **3 faceted filters**, `View Options` (column visibility), reset.
- Sortable headers (asc/desc/hide) with `aria-sort`.
- Row selection (checkbox "Select all rows on current page"), **bulk actions**, **row expansion**, **CSV export**, pagination ("Rows per page", first/previous/next/last, "Page x of y").
- **Mobile: cards** with key fields and row actions.
- First-class states: *loading*, *empty* ("No records found"), *filtered-empty* ("Try adjusting your search or filters."), *error* ("Unable to load table data" + retry). A state gallery (State Gallery) documents each one.
- Same engine for Customer, Product, Invoice…; only columns, filters, and actions change.

### 7.8 Data layer

Architecture (not visual UI): **1 Domain** (types, filters, sample data for Customer/Product/Order/User) → **2 Repository** (search, pagination, and sorting with typed async contracts) → **3 Adapter** (replace the mock with REST/GraphQL without touching pages). Page components never import mock arrays or database clients.

### 7.9 Charts

Based on **Recharts** with `Chart Container` (responsive), `Chart Card`, `Chart Tooltip`, `Chart Legend / Series Legend`, and `Chart States`.
Documented types: Line (with target), Area, grouped Bar, stacked Bar, horizontal Bar (long labels), Pie, Donut, Radar, Radial (annual target), Scatter, Composed (bars+lines), Funnel, Sparkline (KPI without axes).
Rules: max. 5 semantic colors (`chart-1…5`) identical in both themes; shared tooltip and legend; **Loading (skeleton), Empty ("No chart data yet"), and isolated Error ("Could not load visualization") states** without collapsing the dashboard; period/compare/export controls in the card header. Accessibility: title + textual description, legend with text, tabular alternative or summarizing `aria-label`, do not use color alone.

### 7.10 Business compositions

Activity Timeline, Metric Card, Quick Action Cards (Create product / Invite member / Create invoice / Add webhook), **Workspace metrics** (compact label/value pairs: invitations, members, storage "68 GB of 100 GB", API calls), **Usage progress** (bar with tokens), onboarding checklist. All built with the same tokens, never with page-specific markup.

### 7.11 Application shell

`Dashboard Shell = Topbar + Sidebar (collapsible on desktop / mobile drawer) + Content`.
- **Responsive sidebar**: expanded, compact, and mobile drawer; navigation from a **single route registry** (configuration separated from data).
- **Topbar**: breadcrumbs, global search (Ctrl/Cmd+K), app launcher (quick access), notifications (unread state, tone, preview; shared realtime provider), profile menu (account, preferences, help, sign out), theme/language selector, fullscreen.
- **Skip Link** as the first focusable element; landmarks `header`, `nav`, `main`.

### 7.12 Layout engine

Configuration panel with **presets** (one click applies a complete configuration), independent "Fine tune" (navigation Vertical/Horizontal, sidebar Standard/Compact/Mini, width Boxed/Full, header Sticky/Fixed), live preview, "Current layout state", and "Reset layout". Implement it as persisted state (localStorage) that only changes shell classes; pages are not duplicated.

## 8. Implementation and QA checklist

Before considering a component or screen done:

- [ ] Use only tokens (`bg-primary`, `text-muted-foreground`…); hex values are forbidden in components.
- [ ] Verify the contrast of every new combination (≥ 4.5:1 text, ≥ 3:1 UI) in **both** themes.
- [ ] Visible focus on every interactive element; logical tab order; shortcuts that do not conflict with screen readers.
- [ ] Every state (error, success, trend) = color + icon + text.
- [ ] Forms: associated label, error with `aria-describedby`, `required` indicated.
- [ ] Tables/charts with loading/empty/error states and a mobile/textual alternative.
- [ ] Test at 320, 768, 1024, 1280, and 1536 px; 200 % zoom; RTL; `prefers-color-scheme` and `prefers-reduced-motion`.
- [ ] Tools: axe / Lighthouse, Storybook with the a11y addon, automated contrast test over the tokens file.
