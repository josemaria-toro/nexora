# React Development Guide

This guide defines how frontend applications (SPAs that consume the backend APIs) are developed in React: structure, architecture, style, technologies, and quality checks.

> [Spanish version](spanish.md)

## 1. Summary

React with TypeScript is used for developing frontend web applications. Every project must meet the following:

- **Language**: TypeScript in strict mode; no JavaScript is written in the application code.
- **Architecture**: organization by **features** (*feature-based*), with unidirectional dependencies verified automatically.
- **Components**: functions, one component per file, and named exports.
- **Interface**: *responsive* (from mobile to desktop) and compliant with **WCAG 2.0 level AA**.
- **Data**: server state is managed with TanStack Query and client state with Zustand.
- **Configuration**: loaded from environment variables, validated in a single module.
- **Names exposed to the network** (JSON, parameters, paths): `camelCase`, the same as the backend; there is no conversion layer.

### Recommended technologies

| Area | Technology | Library |
|---|---|---|
| Language | TypeScript 5 or higher | `typescript` |
| UI | React 19 or higher | `react`, `react-dom` |
| Build and development server | Vite (SPA) | `vite`, `@vitejs/plugin-react` |
| Routing | React Router (data mode) | `react-router` |
| Server state | TanStack Query | `@tanstack/react-query` |
| Client state | Zustand | `zustand` |
| HTTP client | `ky` over `fetch` | `ky` |
| API types | Generated from OpenAPI | `openapi-typescript` |
| Styles | Tailwind CSS | `tailwindcss`, `@tailwindcss/vite` |
| UI components | shadcn/ui (on top of Radix) | `clsx`, `tailwind-merge`, `class-variance-authority` |
| Internationalization | react-i18next | `i18next`, `react-i18next` |
| Configuration validation | Zod | `zod` |
| Formatting | Prettier | `prettier`, `prettier-plugin-tailwindcss` |
| Lint | ESLint | `eslint`, `typescript-eslint`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y`, `eslint-plugin-simple-import-sort` |
| Architecture rules | dependency-cruiser | `dependency-cruiser` |
| Authentication | OpenID Connect (Authorization Code with PKCE) | `oidc-client-ts` |
| Vulnerable dependencies | npm audit | `npm` |
| Secrets in the repository | gitleaks | `gitleaks` (external tool) |
| Unit and integration tests | Vitest, Testing Library, and MSW | `vitest`, `@vitest/coverage-v8`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `msw` |
| E2E tests | Playwright | `@playwright/test` |
| Automated accessibility | axe-core | `vitest-axe`, `@axe-core/playwright` |

Golden rules:

1. Each project works with **its own dependencies** (`node_modules/`) and with the Node.js version pinned in the project, never with globally installed packages.
2. The code is organized into `app`, `features`, and shared code, and **dependencies only point downward** (section 4).
3. **One file, one component.**
4. Components follow a **fixed order** of content (section 5).
5. Server data lives in **TanStack Query**; it is not copied into a client store.
6. API types are **generated** from its OpenAPI specification; they are not written by hand.
7. Everything exposed to the network uses **camelCase**, the same format as the backend.
8. Configuration comes **only from environment variables**, read in a single module.
9. Before merging any change, `prettier`, `eslint`, `tsc`, `dependency-cruiser`, `npm audit`, `gitleaks`, the tests with their minimum coverage, and the build must pass.
10. All source code (identifiers, file names, comments, code documentation, exceptions and errors, log messages, tests, and commit messages) is written **in English**; user-visible texts are not in the code but in translation files.
11. Applications are **responsive** (*mobile-first*) and comply with **WCAG 2.0 AA** (section 9.7).
12. **Unit tests** have a minimum coverage of **80%**, and integration and e2e tests are also recommended (section 10).
13. **Security**: authentication with Authorization Code and PKCE and tokens only in memory, no unsanitised `dangerouslySetInnerHTML`, no secrets in the bundle and permissions always checked in the backend as well (section 9.8).

## 2. Environment and dependencies

- Each project pins the Node.js version (current LTS) in `.nvmrc` and in `engines` of `package.json`.
- **npm** is used. The `package-lock.json` file is versioned and installed in CI with `npm ci` so that the installation is reproducible.
- Runtime dependencies go in `dependencies` and development and test tools go in `devDependencies`.
- All tools are run through the `package.json` *scripts* (or `npx`), never from global installations.
- `node_modules/`, `dist/`, `coverage/`, and `.env` files with real values are **not versioned**.

`package.json` (excerpt):

```json
{
  "engines": { "node": ">=22" },
  "scripts": {
    "dev": "vite",
    "build": "tsc --noEmit && vite build",
    "preview": "vite preview",
    "typecheck": "tsc --noEmit",
    "lint": "eslint .",
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "deps:check": "depcruise src --config .dependency-cruiser.cjs",
    "api:generate": "openapi-typescript ${OPENAPI_URL:-http://localhost:8000/api/v1/openapi.json} -o src/lib/api/schema.d.ts",
    "test": "vitest run --project unit --coverage",
    "test:integration": "vitest run --project integration",
    "test:e2e": "playwright test"
  }
}
```

`tsconfig.json` (excerpt):

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "verbatimModuleSyntax": true,
    "isolatedModules": true,
    "skipLibCheck": true,
    "noEmit": true,
    "paths": { "@/*": ["./src/*"] }
  },
  "include": ["src", "e2e", "*.config.ts"]
}
```

The `@/` alias points to `src/` and is also declared in `vite.config.ts` (`resolve.alias`). Imports between different folders use the alias; imports within the same feature are relative.

`.prettierrc.json`:

```json
{
  "singleQuote": true,
  "trailingComma": "all",
  "printWidth": 100,
  "plugins": ["prettier-plugin-tailwindcss"]
}
```

`eslint.config.js` (flat config):

```js
import js from '@eslint/js';
import jsxA11y from 'eslint-plugin-jsx-a11y';
import react from 'eslint-plugin-react';
import reactHooks from 'eslint-plugin-react-hooks';
import simpleImportSort from 'eslint-plugin-simple-import-sort';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['dist', 'coverage', 'src/lib/api/schema.d.ts'] },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  tseslint.configs.stylisticTypeChecked,
  react.configs.flat.recommended,
  react.configs.flat['jsx-runtime'],
  jsxA11y.flatConfigs.recommended,
  {
    languageOptions: {
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    settings: { react: { version: 'detect' } },
    plugins: { 'react-hooks': reactHooks, 'simple-import-sort': simpleImportSort },
    rules: {
      'react-hooks/rules-of-hooks': 'error',
      'react-hooks/exhaustive-deps': 'error',
      'simple-import-sort/imports': 'error',
      'simple-import-sort/exports': 'error',
      'no-console': 'error',
      'react/function-component-definition': [
        'error',
        { namedComponents: 'function-declaration' },
      ],
      'react/jsx-no-useless-fragment': 'error',
      'react/no-danger': 'error',
      'react/jsx-no-script-url': 'error',
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-new-func': 'error',
      '@typescript-eslint/explicit-module-boundary-types': 'error',
      'no-restricted-syntax': [
        'error',
        { selector: 'ExportDefaultDeclaration', message: 'Use named exports.' },
      ],
    },
  },
  { files: ['**/*.js'], extends: [tseslint.configs.disableTypeChecked] },
  { files: ['*.config.{js,ts}'], rules: { 'no-restricted-syntax': 'off' } },
  { files: ['src/lib/logger/**'], rules: { 'no-console': 'off' } },
);
```

Prettier formats the code; ESLint checks rules for quality, accessibility, hooks, and import sorting.

## 3. Project structure

The application code lives in `src/`. It is organized by **features** and not by technical type:

```
.
├── .dependency-cruiser.cjs
├── .env.example
├── .nvmrc
├── .prettierrc.json
├── docs/
├── e2e/                              # end-to-end tests (Playwright)
│   └── orders/
├── public/
├── src/
│   ├── app/                          # composition: providers, router, and routes
│   │   ├── App.tsx
│   │   ├── providers/
│   │   └── routes/
│   │       └── orders/
│   ├── components/                   # shared components with no business logic
│   │   ├── layout/
│   │   └── ui/                       # shadcn/ui components
│   ├── config/
│   │   └── env.ts                    # sole reader of import.meta.env
│   ├── features/
│   │   └── orders/                   # one folder per feature
│   │       ├── api/                  # API access functions and query keys
│   │       ├── components/
│   │       ├── hooks/
│   │       ├── stores/
│   │       ├── types/
│   │       ├── utils/
│   │       └── index.ts              # public API of the feature
│   ├── hooks/                        # shared hooks
│   ├── lib/                          # library integrations
│   │   ├── api/                      # HTTP client and generated schema.d.ts
│   │   ├── i18n/
│   │   ├── logger/
│   │   └── query/
│   ├── locales/                      # translations: en/ and es/, one file per namespace
│   ├── stores/                       # shared client stores
│   ├── testing/                      # test setup, MSW mocks, and utilities
│   ├── types/                        # shared types
│   ├── utils/                        # shared pure functions
│   ├── index.css
│   └── main.tsx
├── eslint.config.js
├── index.html
├── package.json
├── playwright.config.ts
├── tsconfig.json
├── vite.config.ts
└── vitest.config.ts
```

Rules:

- **Folder names**: `kebab-case` and lowercase (`order-items`).
- **File names**: components use `PascalCase` and match the component they contain (`OrderSummary` → `OrderSummary.tsx`); everything else uses `camelCase` (`useOrder.ts`, `formatMoney.ts`, `orderKeys.ts`).
- Tests are placed **next to the file they test** (`OrderSummary.test.tsx`).
- A feature only creates the folders it needs.
- Each feature exposes its **public API** in `index.ts`: an explicit, sorted list of named exports, without `export *`. It is the only file of the feature that can be imported from outside.
- `index.ts` files exist only at the root of each feature; no barrel files are created inside `components/`, `hooks/`, etc.

## 4. Feature-based architecture

The application is made up of three levels. Dependencies point **only downward**:

```mermaid
flowchart TD
    app["app (providers, router, and routes)"] --> features["features (one per feature)"]
    app --> shared["shared code (components, hooks, lib, stores, types, utils, config)"]
    features --> shared
```

| Level | Content | Can import |
|---|---|---|
| `app` | Global providers, router, routes, and screen composition | `features` (only their `index.ts`) and shared code |
| `features/<name>` | Components, hooks, API access, state, and utilities of a feature | Shared code and its own content |
| Shared | `components`, `hooks`, `lib`, `stores`, `types`, `utils`, `config` | Only other shared code |

Rules:

- Shared code **does not import** from `features` or from `app`.
- A feature **does not import** from `app` or from **another feature**. When a screen needs several features, it is composed in `app/routes`.
- From outside a feature, only its `index.ts` is imported.
- There are no circular dependencies.
- **Business logic** (rules, calculations, validations) lives in pure functions in `utils/` or in the feature's hooks, not in presentational components; components render data and delegate actions.
- The routes in `app/routes` are thin components: they read URL parameters, compose components from the features, and contain no logic of their own.

These rules are verified with **dependency-cruiser** (`.dependency-cruiser.cjs`):

```js
/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    { name: 'no-circular', severity: 'error', from: {}, to: { circular: true } },
    {
      name: 'shared-code-not-from-features-or-app',
      severity: 'error',
      from: { path: '^src/(components|hooks|lib|stores|types|utils|config)/' },
      to: { path: '^src/(features|app)/' },
    },
    {
      name: 'features-not-from-app',
      severity: 'error',
      from: { path: '^src/features/' },
      to: { path: '^src/app/' },
    },
    {
      name: 'features-independent',
      severity: 'error',
      from: { path: '^src/features/([^/]+)/' },
      to: { path: '^src/features/([^/]+)/', pathNot: '^src/features/$1/' },
    },
    {
      name: 'features-public-api-only',
      severity: 'error',
      from: { path: '^src/', pathNot: '^src/features/' },
      to: { path: '^src/features/[^/]+/', pathNot: '^src/features/[^/]+/index\\.ts$' },
    },
  ],
  options: {
    tsConfig: { fileName: 'tsconfig.json' },
    doNotFollow: { path: 'node_modules' },
  },
};
```

## 5. Components and files

### One file, one component

- Each file defines **a single exported component**. Subcomponents are extracted to their own file.
- The **props** interface (`<Component>Props`) is part of the component's file. All other shared types are declared in `types/`.
- **Function components** declared with `function` are used; classes are not used.
- **Named exports** are used; there is no `export default` (except for tool configuration files).
- One hook per file (`useOrder.ts`) and one Zustand store per file (`useOrderFiltersStore.ts`).

### Order of a component's content

Within a file: imports, props interface, module constants, and the component. Within the component, always in this order:

1. Hooks (context, translations, local state, queries, stores).
2. Derived values.
3. Event handlers.
4. Effects (`useEffect`), only when strictly necessary.
5. Early returns (loading, error, empty) and, lastly, the JSX.

### Example

```tsx
// src/features/orders/components/OrderSummary.tsx
import { useTranslation } from 'react-i18next';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { logger } from '@/lib/logger';

import { useCancelOrder } from '../hooks/useCancelOrder';
import { useOrder } from '../hooks/useOrder';

interface OrderSummaryProps {
  /** Identifier of the order to show. */
  orderId: string;
}

/** Shows the status and the total of an order and lets the user cancel it. */
export function OrderSummary({ orderId }: OrderSummaryProps) {
  const { t } = useTranslation('orders');
  const { data: order, isPending, isError } = useOrder(orderId);
  const cancelOrder = useCancelOrder();

  const handleCancel = () => {
    logger.info('Order cancellation requested', { orderId });
    cancelOrder.mutate({ orderId });
  };

  if (isPending) return <p role="status">{t('summary.loading')}</p>;
  if (isError) return <p role="alert">{t('summary.error')}</p>;

  return (
    <section className="flex items-center gap-4 rounded-lg border p-4">
      <h2 className="text-lg font-semibold">{t('summary.title', { id: order.id })}</h2>
      <Badge>{t(`status.${order.status}`)}</Badge>
      <Button variant="destructive" onClick={handleCancel} disabled={cancelOrder.isPending}>
        {t('summary.cancel')}
      </Button>
    </section>
  );
}
```

### Other rules

- Presentational components do not make requests: they receive data through props or obtain it with hooks from their feature.
- Memoization is not applied preventively (`memo`, `useMemo`, `useCallback`): only when a measurement justifies it.
- Lists use a stable `key` (an identifier, never the index if the order changes).
- No visible texts are written in the JSX: translation keys are used (section 9.5).
- Components must be **accessible** and **responsive** (section 9.7): semantic elements, labels associated with fields, keyboard navigation, and ARIA roles only when needed (`eslint-plugin-jsx-a11y` detects the usual errors).

## 6. Code style and quality

- Formatting is applied by **Prettier** (`printWidth` 100, single quotes, trailing commas); linting is done by **ESLint** with `typescript-eslint` in strict mode with type information.
- TypeScript is used in **strict mode**: `any` is not used (`unknown` is used and then narrowed) nor are type assertions (`as`) except at boundaries justified with a comment, and `@ts-ignore` is forbidden (`@ts-expect-error` with an explanation if strictly necessary).
- Imports are sorted automatically with `eslint-plugin-simple-import-sort`.
- **Names**: variables, functions, and properties in `camelCase`; components, types, and interfaces in `PascalCase`; module constants in `UPPER_SNAKE_CASE`; hooks with the `use` prefix; booleans with the `is`, `has`, or `can` prefix. Everything in English.
- `console` is not used: the `logger` module is used (section 9.6).

### Language of the code

Everything that is part of the source code is written **in English**:

- **Identifiers and files**: names of variables, functions, components, hooks, types, constants, folders, and files.
- **Comments and code documentation** (TSDoc).
- **Exceptions and errors**: the messages of `Error` and of custom error classes (for example, `ApiError`), and Zod validation messages.
- **Log messages** of the `logger` module (section 9.6).
- **Tests**: test names (`it('shows the order status')`), `describe` descriptions, test data, and comments.
- **Translation keys** (section 9.5).

User-visible texts are outside this rule: they are written in the translation files of each language (`src/locales`), never in the code. A technical error message (for developers and logs) is in English; the message the user sees is obtained from a translation key.

### Code documentation

- The **exported functions, components, hooks, and types** of a feature's public API (`index.ts`) and of shared code carry a **TSDoc comment in English** (`/** … */`).
- The purpose is documented, not the implementation; types are not repeated (TypeScript already declares them). `@param` and `@returns` only when they add information.
- Props interface properties that are not self-evident are documented.
- Comments explain the **why**, not the what. They are kept up to date with the code in the same PR.

## 7. Names exposed to the network: camelCase

The backend exposes all its names in `camelCase`, so the frontend uses them **as they are**, with no conversion layer:

| Area | Example |
|---|---|
| JSON properties of requests and responses | `customerId`, `createdAt` |
| Route parameters | `/api/v1/orders/{orderId}` |
| Query parameters | `?pageSize=20&sortBy=createdAt` |
| Submitted form fields | `customerId` |
| Custom headers | `correlationId` |

- The properties of the types that represent API data have exactly the name that travels over the network; they are neither renamed nor transformed (`snake_case` ↔ `camelCase`).
- If a piece of API data arrives in a different format, it is a defect in the contract and is fixed in the backend, not in the frontend.
- The API types are **generated** (section 9.2), so the names cannot diverge.

## 8. Configuration

Configuration is loaded **only from Vite environment variables** (prefix `VITE_`), read and **validated with Zod in a single module**, `src/config/env.ts`. No other file reads `import.meta.env`.

```ts
// src/config/env.ts
import { z } from 'zod';

const schema = z.object({
  VITE_API_BASE_URL: z.string().url(),
  VITE_OIDC_AUTHORITY: z.string().url(),
  VITE_OIDC_CLIENT_ID: z.string().min(1),
  VITE_DEFAULT_LANGUAGE: z.enum(['en', 'es']).default('en'),
  VITE_LOG_LEVEL: z.enum(['debug', 'info', 'warn', 'error']).default('info'),
});

const parsed = schema.parse(import.meta.env);

/** Validated application configuration. */
export const env = {
  apiBaseUrl: parsed.VITE_API_BASE_URL,
  oidcAuthority: parsed.VITE_OIDC_AUTHORITY,
  oidcClientId: parsed.VITE_OIDC_CLIENT_ID,
  defaultLanguage: parsed.VITE_DEFAULT_LANGUAGE,
  logLevel: parsed.VITE_LOG_LEVEL,
} as const;
```

Rules:

- If a required variable is missing or has an invalid value, the application **fails on startup** with a clear message.
- The project includes an **`.env.example`** file with all the variables (without real values), and they are documented in the project document.
- `VITE_*` variables **are embedded in the published code and are visible to any user**: no secrets, private keys or credentials are stored in them.
- Values are fixed **at build time**: one artefact is produced per environment.
- The properties of `env` are in `camelCase` and are used from the rest of the application by importing `env`.

## 9. Technologies

### 9.1 Vite, React and React Router

- The application is a **SPA** built with Vite (`vite build` produces `dist/`) and served as static files; the server must return `index.html` for unknown routes.
- Routing uses React Router's **data mode** (`createBrowserRouter` and `RouterProvider`); routes are defined in `src/app/routes`.
- Routes are loaded **lazily** (`lazy`) to split the code per screen.
- Each route defines an `errorElement` so that a failure does not leave the application blank.
- `main.tsx` only mounts the application; the providers (queries, router, i18n) are composed in `app/providers`.

### 9.2 API client and generated types

- The **API types are generated** from the backend's OpenAPI specification (`/api/v1/openapi.json`) with `openapi-typescript`, using `npm run api:generate`, and are stored in `src/lib/api/schema.d.ts`.
- The generated file **is versioned** and is not edited by hand. It is regenerated when the contract changes, and CI checks that it is up to date.
- HTTP calls are made with **`ky`**, through a single instance in `src/lib/api/client.ts` that sets the base URL, the timeout and the retries for reads, adds the common headers and translates errors into a dedicated type (`ApiError`).
- Routes follow the pattern `/api/v<version>/<path>`: the version is set in a single place (the client). When the backend publishes a new, incompatible version, that place is updated and the types are regenerated.
- Each feature declares its access functions in `features/<name>/api`, typed with the generated schemas.

```ts
// src/lib/api/client.ts
import ky from 'ky';

import { env } from '@/config/env';

const API_VERSION = 'v1';

/** HTTP client preconfigured for the backend API. */
export const apiClient = ky.create({
  prefixUrl: `${env.apiBaseUrl}/api/${API_VERSION}`,
  timeout: 15_000,
  retry: { limit: 2, methods: ['get'] },
});
```

```ts
// src/features/orders/api/getOrder.ts
import { apiClient } from '@/lib/api/client';
import type { components } from '@/lib/api/schema';

export type OrderResponse = components['schemas']['OrderResponse'];

/** Retrieves an order by its identifier. */
export function getOrder(orderId: string): Promise<OrderResponse> {
  return apiClient.get(`orders/${orderId}`).json<OrderResponse>();
}
```

### 9.3 State: TanStack Query and Zustand

**Server state (TanStack Query)**

- All data that comes from the API is fetched with `useQuery` and modified with `useMutation`; caching, retries and invalidation are handled by the library.
- Server data is **not copied** into Zustand or `useState`.
- **Query keys** are defined in a factory per feature (`orderKeys.ts`), never as scattered literals.
- After a mutation, the affected queries are invalidated.
- Each query or mutation is encapsulated in a **feature hook** (`useOrder`, `useCancelOrder`); components do not call `useQuery` directly.
- The `QueryClient` is created in `src/lib/query` and provided in `app/providers`.

```ts
// src/features/orders/api/orderKeys.ts
export const orderKeys = {
  all: ['orders'] as const,
  detail: (orderId: string) => [...orderKeys.all, 'detail', orderId] as const,
};
```

```ts
// src/features/orders/hooks/useOrder.ts
import { useQuery } from '@tanstack/react-query';

import { getOrder } from '../api/getOrder';
import { orderKeys } from '../api/orderKeys';

/** Loads an order and keeps it in the query cache. */
export function useOrder(orderId: string) {
  return useQuery({ queryKey: orderKeys.detail(orderId), queryFn: () => getOrder(orderId) });
}
```

**Client state (Zustand)**

- Zustand is used **only for UI or client state** that does not come from the server and is shared between components (selection, open panels, preferences).
- One store per file, named `use<Name>Store`; components consume **selectors**, not the whole store.
- A feature's store lives in `features/<name>/stores`; only truly global ones go in `src/stores`.

**Where each kind of state goes**

| Kind of state | Where it is managed |
|---|---|
| Server data | TanStack Query |
| Shared UI state | Zustand |
| Filters, pagination and sorting that must be shareable or survive a reload | URL parameters (`useSearchParams`) |
| State of a single component (form field, opening of a menu) | `useState` |

### 9.4 UI and styles: Tailwind CSS and shadcn/ui

- Styles are written with **Tailwind CSS utility classes**; there are no inline styles (`style`) or per-component CSS sheets. `index.css` contains only the Tailwind import and the design variables.
- **Colours, spacing and typography** are defined as design variables (tokens) in `index.css` and are used by name; there are no scattered literal values.
- Base components come from **shadcn/ui**: they are added to the project with its CLI in `src/components/ui` and become project code, subject to the same rules (lint, types and tests). They are built on Radix, which provides accessibility.
- Class composition uses a `cn` function (`clsx` + `tailwind-merge`), and a component's variants are defined with `class-variance-authority`.
- If a class pattern is repeated, a component is extracted, not a CSS class.
- `prettier-plugin-tailwindcss` sorts the classes automatically.

### 9.5 Internationalisation: react-i18next

- Visible text is **not written in the code**: it is obtained with `useTranslation` through keys.
- Translations live in `src/locales/<language>/<namespace>.json`, with one namespace per feature (`orders.json`) and a common one (`common.json`). The available languages are `en` and `es`, with `en` as the fallback language.
- **Keys** are written in English, in `camelCase` and grouped (`summary.title`).
- Every new key is added in **all languages** in the same PR.
- Dates, numbers and amounts are formatted with `Intl` (or i18next's formatting), not with hand-built strings.
- The i18next configuration is in `src/lib/i18n`.

### 9.6 Logging

- `console` is not used directly (the `no-console` rule forbids it); the `logger` module in `src/lib/logger` is used instead, which writes to the console with **levels** and discards those below `VITE_LOG_LEVEL`.
- The levels are used as follows:

| Level | Use |
|---|---|
| `debug` | Execution flow and detail useful when debugging (not emitted in production) |
| `info` | Relevant user actions and business milestones (submitting an order, cancellation) |
| `warn` | Recoverable anomalous situations (retry, default value) |
| `error` | Unexpected failures (API error, exception caught in an `ErrorBoundary`) |

- Event handlers, hooks and functions with relevant behaviour leave traces that make it possible to follow the flow; components **do not log during rendering**.
- A stable message is logged in English and the variable data in the second argument (`logger.info('Order cancellation requested', { orderId })`).
- Secrets, tokens and personal data are **not logged**.
- If the project requires it, errors are additionally sent to an error-tracking service from the `logger` module itself.

```ts
// src/lib/logger/logger.ts
import { env } from '@/config/env';

type LogLevel = 'debug' | 'info' | 'warn' | 'error';
type LogContext = Record<string, unknown>;

const LEVELS: readonly LogLevel[] = ['debug', 'info', 'warn', 'error'];

function write(level: LogLevel, message: string, context?: LogContext): void {
  if (LEVELS.indexOf(level) < LEVELS.indexOf(env.logLevel)) return;
  console[level](`[${level}] ${message}`, context ?? '');
}

/** Application logger with severity levels. */
export const logger = {
  debug: (message: string, context?: LogContext) => { write('debug', message, context); },
  info: (message: string, context?: LogContext) => { write('info', message, context); },
  warn: (message: string, context?: LogContext) => { write('warn', message, context); },
  error: (message: string, context?: LogContext) => { write('error', message, context); },
};
```

### 9.7 Responsive design and accessibility (WCAG 2.0 AA)

Every frontend application must be **responsive** and meet, at a minimum, the **WCAG 2.0 level AA** guidelines.

**Responsive design**

- The design is **mobile-first**: the base styles are those for small screens and are extended with Tailwind's breakpoints (`sm:`, `md:`, `lg:`, `xl:`).
- `index.html` declares `<meta name="viewport" content="width=device-width, initial-scale=1">`. **Zoom is not blocked** (`user-scalable=no`, `maximum-scale`).
- Relative units (`rem`, `%`, Tailwind classes) and *flex* or *grid* layouts are used; there are no fixed pixel widths that cause horizontal scrolling, and images and media adapt to their container (`max-w-full`).
- All **features are available at all sizes**: actions are not hidden on mobile.
- Interactive elements have a comfortable touch target (a minimum of 44 × 44 px is recommended).
- It is verified at widths of **360, 768 and 1280 px** at a minimum; e2e tests run with one mobile and one desktop Playwright project.

**Accessibility (WCAG 2.0 AA)**

| Principle | Requirements applied in practice |
|---|---|
| **Perceivable** | Text alternative for images (`alt`) and accessible name for icon-only buttons (1.1.1). Semantic structure: ordered headings, lists, regions (`header`, `nav`, `main`, `footer`) and tables with `th` (1.3.1), and a logical reading order (1.3.2). Information is not conveyed by colour alone (1.4.1). Minimum contrast of **4.5:1** for normal text and **3:1** for large text (1.4.3). Text can be enlarged to **200%** without losing content or functionality (1.4.4). Images of text are not used (1.4.5). |
| **Operable** | Everything is operable with the **keyboard**, with no focus traps (2.1.1, 2.1.2). Link to skip to the main content (2.4.1). Descriptive page title, updated on every route change (2.4.2). Logical focus order: focus moves to the content when the route changes and returns to its origin when a dialog is closed (2.4.3). Links with text that indicates their purpose (2.4.4). Descriptive headings and labels (2.4.6). **Visible focus** always (2.4.7): the outline is not removed without providing an alternative. Time limits are adjustable (2.2.1) and no content flashes more than three times per second (2.3.1). |
| **Understandable** | Page language declared with `lang` and updated when the interface language changes (3.1.1). No unexpected changes of context on receiving focus or on entering data (3.2.1, 3.2.2). Consistent navigation and components across screens (3.2.3, 3.2.4). Fields with a **label** or instructions (3.3.2); errors identified and described **in text**, with a suggested correction (3.3.1, 3.3.3); actions with significant consequences are reversible or require confirmation (3.3.4). |
| **Robust** | Valid HTML and accessible name, role and value in all components (4.1.1, 4.1.2). Dynamic messages (loading, errors, confirmations) are announced with `role="status"` or `role="alert"`. |

Practices:

- **Semantic HTML** is used before ARIA: `button` for actions, `a` for navigation, `label` for fields; ARIA only when there is no equivalent native element. The shadcn/ui (Radix) components already handle keyboard, focus and roles for dialogs, menus and dropdowns, and are not degraded.
- In forms, each field has an associated `label`; errors are linked to the field with `aria-describedby` and `aria-invalid`.
- Theme colours are defined so that **all text and background combinations** meet the required contrast, in all available themes.
- Accessible texts and error messages are also translated (section 9.5).
- Conformance is **checked automatically** with `eslint-plugin-jsx-a11y` and with **axe-core** in the integration tests (`vitest-axe`) and e2e tests (`@axe-core/playwright`), which fail if they detect violations (section 10).
- Automated tools only detect part of the problems: before releasing a new screen or a significant interface change, a **manual review** is also carried out (keyboard-only navigation, 200% zoom, screen reader and contrast check).

### 9.8 Security

- **Authentication**: delegated to an external identity provider (OIDC). The SPA uses the **Authorization Code flow with PKCE** through a maintained library (`oidc-client-ts`), configured in `src/lib/auth`; the protocol is not implemented by hand. The provider URL and the client identifier are public configuration (`VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID`), not secrets.
- **Tokens**: **in memory only** (`InMemoryWebStorage`); never in `localStorage`, `sessionStorage` or cookies accessible from JavaScript. The access token is added to requests in a single place, a hook of the `ky` instance, and is not written to logs or to the URL.
- **Authorization**: the interface hides or disables what the user cannot do only to improve the experience; it is **not a security control**, because the backend always checks again. Permissions come from the token or from the backend, never from values editable by the user.
- **XSS**: `dangerouslySetInnerHTML` is not used (rule `react/no-danger`); if showing external HTML is unavoidable, it is sanitised with a specific library and justified in the PR. URLs coming from data are validated (only `https:`), external links use `rel="noopener noreferrer"`, and `eval`, `new Function` and strings as code are not used.
- **Headers**: the server that delivers the SPA sends a restrictive **Content-Security-Policy** (`script-src 'self'` without `'unsafe-inline'` or `'unsafe-eval'`, `connect-src` only with the API and the identity provider, `frame-ancestors 'none'`), in addition to `Strict-Transport-Security`, `X-Content-Type-Options: nosniff` and `Referrer-Policy`.
- **Data and secrets**: the bundle is public and contains no secrets (section 8); no sensitive data is stored in browser storage, and the errors the user sees do not reveal technical details.
- **Dependencies and repository**: `npm audit` audits the dependencies (fails on high or critical severity), new dependencies are reviewed (need, maintenance and licence), and `gitleaks` detects secrets in the repository.

## 10. Tests

- It is recommended to have three levels of tests:

| Level | What it tests | Tools | Recommendation |
|---|---|---|---|
| **Unit** | Pure functions, hooks, stores and isolated components (with data passed via props or with the API functions replaced); no network | Vitest and Testing Library | Recommended, with a **minimum coverage of 80%** |
| **Integration** | A complete feature (components, hooks, queries and router) against a simulated API | Vitest, Testing Library and MSW | Recommended |
| **End-to-end (e2e)** | Complete flows in a real browser against the deployed application and its real backend | Playwright | Recommended |

- Unit tests are placed next to the code (`OrderSummary.test.tsx`) and integration tests have the suffix `.integration.test.tsx` and are also next to their feature. e2e tests are in `e2e/`, organised by feature (`*.spec.ts`).
- Tests are written with the *arrange / act / assert* structure and describe **user-visible behaviour**, not implementation details.
- Elements are located with Testing Library's **accessible queries** (`getByRole`, `getByLabelText`); `getByTestId` is the last resort. Interactions use `@testing-library/user-event`.
- Tests must be **independent and repeatable**: they do not depend on execution order or on pre-existing data. e2e tests create the data they need.
- Tests (unit, integration and e2e) **are always run inside Docker containers**, both locally and in CI, with the same image and the same versions of Node.js and of the Playwright browser (official Playwright image). e2e tests run against the application and its backend, also started as containers (for example, with Docker Compose); tests are not run against services installed on the machine or against shared environments.
- The MSW handlers are in `src/testing/mocks`; the common configuration (`jest-dom` matchers, cleanup after each test and MSW startup) is in `src/testing/setup.ts`.
- e2e tests are located by role and accessible text and are configured with the application's base URL (`E2E_BASE_URL`) and with Playwright projects for mobile and desktop.
- **Accessibility**: each relevant screen and component is checked with axe-core. In integration, `expect(await axe(container)).toHaveNoViolations()` (`vitest-axe`); in e2e, `new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()` (`@axe-core/playwright`), verifying that there are no violations.

`vitest.config.ts` (excerpt):

```ts
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': new URL('./src', import.meta.url).pathname } },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/testing/setup.ts'],
    projects: [
      {
        extends: true,
        test: {
          name: 'unit',
          include: ['src/**/*.test.{ts,tsx}'],
          exclude: ['src/**/*.integration.test.{ts,tsx}'],
        },
      },
      {
        extends: true,
        test: { name: 'integration', include: ['src/**/*.integration.test.{ts,tsx}'] },
      },
    ],
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/**/*.test.{ts,tsx}',
        'src/**/*.d.ts',
        'src/testing/**',
        'src/main.tsx',
      ],
      thresholds: { lines: 80, functions: 80, branches: 80, statements: 80 },
    },
  },
});
```

### Running in containers

Example image and `docker-compose.test.yml` for the tests. Unit and integration tests run in the `tests` image; e2e tests also run against the application and its backend, started as containers (the `idp` identity provider in the configuration is added as another service, for example Keycloak with a test realm):

```dockerfile
# Dockerfile.test
ARG PLAYWRIGHT_VERSION
FROM mcr.microsoft.com/playwright:v${PLAYWRIGHT_VERSION}-noble
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
```

```yaml
# docker-compose.test.yml
services:
  api:
    image: registry.example.com/orders-api:${API_TAG:-develop}   # backend image, with its own ephemeral dependencies
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 5s
      timeout: 3s
      retries: 10

  web:
    build:
      context: .
      args:                                   # VITE_* variables are embedded at build time
        VITE_API_BASE_URL: http://api:8000
        VITE_OIDC_AUTHORITY: http://idp:8080/realms/test
        VITE_OIDC_CLIENT_ID: orders-web-test
    depends_on:
      api: {condition: service_healthy}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080"]
      interval: 5s
      timeout: 3s
      retries: 10

  tests:
    build:
      context: .
      dockerfile: Dockerfile.test
      args:
        PLAYWRIGHT_VERSION: ${PLAYWRIGHT_VERSION:?set it from package-lock.json}
    init: true
    environment:
      E2E_BASE_URL: http://web:8080
    depends_on:
      web: {condition: service_healthy}
```

```bash
export PLAYWRIGHT_VERSION=$(node -p "require('@playwright/test/package.json').version")
docker compose -f docker-compose.test.yml run --rm --no-deps tests npm test
docker compose -f docker-compose.test.yml run --rm --no-deps tests npm run test:integration
docker compose -f docker-compose.test.yml run --rm tests npm run test:e2e
docker compose -f docker-compose.test.yml down -v
```

`--no-deps` avoids starting the application and the backend when the tests do not need them.

The version of the Playwright image **must match that of `@playwright/test`** in `package-lock.json`; for that reason it is not written by hand in the `Dockerfile`, but obtained from the project with the command above (in CI, in a previous step) and passed as a build argument. If they differ, Playwright cannot find the browsers in the image.

### Coverage

- Unit test coverage must be at least **80%** for lines, functions, branches and statements over the code in `src/`; it is measured with Vitest (`@vitest/coverage-v8`).
- `npm test` runs only the unit tests with coverage and **fails if any threshold drops below 80%** (`thresholds`). Generated files, test files and `main.tsx` are excluded from the measurement.
- Integration tests (`npm run test:integration`) and e2e tests (`npm run test:e2e`) are run explicitly, in CI and when complete features are modified; they do not count towards the threshold.
- The percentage is a minimum, not a goal: tests that verify business rules and error cases are prioritised over those that merely walk through lines.

## 11. Verification

These checks are run locally before opening a PR and in CI; if any of them fails, the change is not merged:

```bash
npm run format:check
npm run lint
npm run typecheck
npm run deps:check
npm test
npm run build
npm audit --omit=dev --audit-level=high
gitleaks detect --source . --redact
```

Running `npm test` includes the check of the minimum 80% coverage. The integration and e2e tests, which are recommended, are run separately (see section 10). In CI, in addition, the API client is regenerated and it is checked that `schema.d.ts` does not change.

| Tool | What it checks |
|---|---|
| `prettier` | Code formatting |
| `eslint` | Quality, hooks, accessibility, import order, React and TypeScript best practices, and security rules (XSS, `eval`) |
| `tsc` | Static typing (strict mode) |
| `dependency-cruiser` | Dependencies between `app`, features and shared code, and cycles |
| `vitest` | Unit tests and minimum 80% coverage (integration tests are run with `test:integration`) |
| `playwright` | e2e tests, on mobile and desktop, including accessibility with axe-core (run with `test:e2e`) |
| `vite build` | The application builds for production |
| `npm audit` | Dependencies with known vulnerabilities (fails on high or critical severity) |
| `gitleaks` | Secrets in the code and in the history |

## 12. Summary of restrictions

| Action | Allowed |
|---|---|
| Installing dependencies globally or running tools other than the project's own | ❌ |
| Versioning `node_modules/`, `dist/` or `.env` files with real values | ❌ |
| Writing application code in JavaScript, or using `any`, `@ts-ignore` or unjustified type assertions | ❌ |
| Importing between features, or from a feature into `app` | ❌ |
| Shared code importing from `features` or from `app` | ❌ |
| Importing internal files of a feature instead of its `index.ts` | ❌ |
| Circular dependencies | ❌ |
| Two or more components in the same file | ❌ |
| `export default` (except configuration files) or `export *` | ❌ |
| Class components | ❌ |
| Business logic inside presentation components or routes | ❌ |
| Copying server data into Zustand or `useState` | ❌ |
| Calling `useQuery` or `useMutation` directly from a component | ❌ |
| Writing the API types by hand or editing `schema.d.ts` | ❌ |
| Inline styles or per-component CSS instead of Tailwind classes | ❌ |
| Visible text written directly in the JSX | ❌ |
| Interfaces that are not *responsive* or that hide features on small screens | ❌ |
| Blocking browser zoom or removing the focus indicator without an alternative | ❌ |
| Failing to meet WCAG 2.0 AA (contrast, keyboard, labels, alternative text, etc.) | ❌ |
| Converting API names to a format other than `camelCase` | ❌ |
| Reading `import.meta.env` outside `src/config/env.ts` | ❌ |
| Storing secrets or credentials in `VITE_*` variables | ❌ |
| `console.*`, or logging secrets or personal data | ❌ |
| Public functions, components, hooks and types without documentation, or documented in a language other than English | ❌ |
| Source code (identifiers, comments, exceptions, log messages, tests) written in a language other than English | ❌ |
| Storing tokens or sensitive data in `localStorage`, `sessionStorage` or cookies accessible from JavaScript | ❌ |
| Unsanitised `dangerouslySetInnerHTML`, or `eval` | ❌ |
| Treating hiding in the interface as access control (the backend always checks permissions) | ❌ |
| Merging changes without passing `prettier`, `eslint`, `tsc`, `dependency-cruiser`, `npm audit`, `gitleaks`, the tests with coverage ≥ 80% and the build | ❌ |
| Running tests outside Docker containers (on the local machine or against shared environments) | ❌ |

## 13. Quick checklist

**When creating a project**
- [ ] Node.js version pinned (`.nvmrc` and `engines`) and `package-lock.json` versioned.
- [ ] `tsconfig.json` in strict mode and the `@/` alias also configured in Vite.
- [ ] Prettier, ESLint and dependency-cruiser configured with the rules in this guide.
- [ ] Structure `src/app`, `src/features`, `src/components`, `src/lib`… created.
- [ ] `.env.example` and `src/config/env.ts` with the validation of the variables.
- [ ] API client (`ky`) and types generated with `npm run api:generate`.
- [ ] OIDC client configured (Authorization Code with PKCE, tokens in memory) and CSP and security headers on the SPA server.
- [ ] Vitest with `unit` and `integration` projects and an 80% coverage threshold.

**Before opening a PR**
- [ ] `prettier`, `eslint`, `tsc`, `dependency-cruiser`, `npm audit`, `gitleaks`, the tests and `vite build` pass.
- [ ] One component per file, with named exports and the feature's `index.ts` updated (sorted list).
- [ ] Correct dependencies: no feature imports from another or from `app`, and only each feature's `index.ts` is imported.
- [ ] Server data is fetched with TanStack Query hooks with keys from a factory; client state, with Zustand only when needed.
- [ ] API types regenerated if the contract changed; network names in `camelCase` with no conversions.
- [ ] Visible text in translation files, with the key added in `en` and `es`.
- [ ] Styles with Tailwind, *mobile-first* design and full functionality at 360, 768 and 1280 px.
- [ ] WCAG 2.0 AA: semantic HTML, labels, alternative text, contrast, keyboard and visible focus; no axe-core violations.
- [ ] Manual review (keyboard, 200% zoom, screen reader) on new screens or ones with significant changes.
- [ ] No direct reading of `import.meta.env`, no `console`, no secrets or personal data in logs.
- [ ] Hooks and handlers with `debug`/`info`/`warn`/`error` traces useful for following the flow.
- [ ] Public functions, components, hooks and types documented in English (TSDoc).
- [ ] Source code, comments, exceptions, logs and tests written in English; user-visible texts only in translation files.
- [ ] Security: tokens only in memory, no unsanitised `dangerouslySetInnerHTML`, permissions also checked in the backend, and CSP updated if origins change.
- [ ] New or updated unit tests, with overall coverage ≥ 80%.
- [ ] Integration and e2e tests added or updated when the change affects complete features (recommended).
- [ ] Tests (unit, integration and e2e) run in Docker containers, locally and in CI.
