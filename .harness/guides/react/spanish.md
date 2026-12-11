# Guía de desarrollo con React

Esta guía define cómo se desarrollan en React las aplicaciones de frontend (SPA que consumen las APIs del backend): estructura, arquitectura, estilo, tecnologías y verificaciones de calidad.

> [English version](english.md)

## 1. Resumen

React con TypeScript se utiliza para el desarrollo de aplicaciones web de frontend. Todo proyecto debe cumplir:

- **Lenguaje**: TypeScript en modo estricto; no se escribe JavaScript en el código de la aplicación.
- **Arquitectura**: organización por **funcionalidades** (*feature-based*), con dependencias unidireccionales verificadas automáticamente.
- **Componentes**: funciones, un componente por fichero y exportaciones con nombre.
- **Interfaz**: *responsive* (de móvil a escritorio) y conforme a **WCAG 2.0 nivel AA**.
- **Datos**: el estado de servidor se gestiona con TanStack Query y el de cliente con Zustand.
- **Configuración**: se carga desde variables de entorno, validadas en un único módulo.
- **Nombres expuestos a la red** (JSON, parámetros, rutas): `camelCase`, igual que el backend; no hay capa de conversión.

### Tecnologías recomendadas

| Ámbito | Tecnología | Librería |
|---|---|---|
| Lenguaje | TypeScript 5 o superior | `typescript` |
| UI | React 19 o superior | `react`, `react-dom` |
| Build y servidor de desarrollo | Vite (SPA) | `vite`, `@vitejs/plugin-react` |
| Enrutado | React Router (modo datos) | `react-router` |
| Estado de servidor | TanStack Query | `@tanstack/react-query` |
| Estado de cliente | Zustand | `zustand` |
| Cliente HTTP | `ky` sobre `fetch` | `ky` |
| Tipos de la API | Generados desde OpenAPI | `openapi-typescript` |
| Estilos | Tailwind CSS | `tailwindcss`, `@tailwindcss/vite` |
| Componentes de UI | shadcn/ui (sobre Radix) | `clsx`, `tailwind-merge`, `class-variance-authority` |
| Internacionalización | react-i18next | `i18next`, `react-i18next` |
| Validación de configuración | Zod | `zod` |
| Formato | Prettier | `prettier`, `prettier-plugin-tailwindcss` |
| Lint | ESLint | `eslint`, `typescript-eslint`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y`, `eslint-plugin-simple-import-sort` |
| Reglas de arquitectura | dependency-cruiser | `dependency-cruiser` |
| Autenticación | OpenID Connect (Authorization Code con PKCE) | `oidc-client-ts` |
| Dependencias vulnerables | npm audit | `npm` |
| Secretos en el repositorio | gitleaks | `gitleaks` (herramienta externa) |
| Tests unitarios y de integración | Vitest, Testing Library y MSW | `vitest`, `@vitest/coverage-v8`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `msw` |
| Tests e2e | Playwright | `@playwright/test` |
| Accesibilidad automatizada | axe-core | `vitest-axe`, `@axe-core/playwright` |

Reglas de oro:

1. Cada proyecto trabaja con **sus propias dependencias** (`node_modules/`) y con la versión de Node.js fijada en el proyecto, nunca con paquetes instalados globalmente.
2. El código se organiza en `app`, `features` y código compartido, y **las dependencias solo apuntan hacia abajo** (sección 4).
3. **Un fichero, un componente.**
4. Los componentes siguen un **orden fijo** de contenido (sección 5).
5. Los datos del servidor viven en **TanStack Query**; no se copian a un almacén de cliente.
6. Los tipos de la API se **generan** desde su especificación OpenAPI; no se escriben a mano.
7. Todo lo que se expone a la red usa **camelCase**, el mismo formato que el backend.
8. La configuración procede **únicamente de variables de entorno**, leídas en un único módulo.
9. Antes de integrar cualquier cambio deben pasar `prettier`, `eslint`, `tsc`, `dependency-cruiser`, `npm audit`, `gitleaks`, los tests con su cobertura mínima y la compilación.
10. Todo el código fuente (identificadores, nombres de fichero, comentarios, documentación del código, excepciones y errores, mensajes de log, tests y mensajes de commit) se escribe **en inglés**; los textos visibles para el usuario no están en el código, sino en ficheros de traducción.
11. Las aplicaciones son **responsive** (*mobile-first*) y cumplen **WCAG 2.0 AA** (sección 9.7).
12. Los **tests unitarios** tienen una cobertura mínima del **80 %** y se recomiendan además tests de integración y e2e (sección 10).
13. **Seguridad**: autenticación con Authorization Code y PKCE y tokens solo en memoria, sin `dangerouslySetInnerHTML` sin sanear, sin secretos en el bundle y permisos siempre comprobados también en el backend (sección 9.8).

## 2. Entorno y dependencias

- Cada proyecto fija la versión de Node.js (LTS vigente) en `.nvmrc` y en `engines` de `package.json`.
- Se utiliza **npm**. El fichero `package-lock.json` se versiona y en CI se instala con `npm ci` para que la instalación sea reproducible.
- Las dependencias de ejecución van en `dependencies` y las herramientas de desarrollo y test en `devDependencies`.
- Todas las herramientas se ejecutan mediante los *scripts* de `package.json` (o `npx`), nunca desde instalaciones globales.
- `node_modules/`, `dist/`, `coverage/` y los ficheros `.env` con valores reales **no se versionan**.

`package.json` (fragmento):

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

`tsconfig.json` (fragmento):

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

El alias `@/` apunta a `src/` y se declara también en `vite.config.ts` (`resolve.alias`). Los imports entre carpetas distintas usan el alias; los imports dentro de una misma funcionalidad son relativos.

`.prettierrc.json`:

```json
{
  "singleQuote": true,
  "trailingComma": "all",
  "printWidth": 100,
  "plugins": ["prettier-plugin-tailwindcss"]
}
```

`eslint.config.js` (configuración plana):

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

Prettier da formato al código; ESLint comprueba reglas de calidad, accesibilidad, hooks y ordenación de imports.

## 3. Estructura del proyecto

El código de la aplicación está en `src/`. Se organiza por **funcionalidades** y no por tipo técnico:

```
.
├── .dependency-cruiser.cjs
├── .env.example
├── .nvmrc
├── .prettierrc.json
├── docs/
├── e2e/                              # tests end-to-end (Playwright)
│   └── orders/
├── public/
├── src/
│   ├── app/                          # composición: proveedores, router y rutas
│   │   ├── App.tsx
│   │   ├── providers/
│   │   └── routes/
│   │       └── orders/
│   ├── components/                   # componentes compartidos y sin lógica de negocio
│   │   ├── layout/
│   │   └── ui/                       # componentes de shadcn/ui
│   ├── config/
│   │   └── env.ts                    # único lector de import.meta.env
│   ├── features/
│   │   └── orders/                   # una carpeta por funcionalidad
│   │       ├── api/                  # funciones de acceso a la API y claves de consulta
│   │       ├── components/
│   │       ├── hooks/
│   │       ├── stores/
│   │       ├── types/
│   │       ├── utils/
│   │       └── index.ts              # API pública de la funcionalidad
│   ├── hooks/                        # hooks compartidos
│   ├── lib/                          # integraciones con librerías
│   │   ├── api/                      # cliente HTTP y schema.d.ts generado
│   │   ├── i18n/
│   │   ├── logger/
│   │   └── query/
│   ├── locales/                      # traducciones: en/ y es/, un fichero por espacio de nombres
│   ├── stores/                       # almacenes de cliente compartidos
│   ├── testing/                      # configuración de tests, mocks de MSW y utilidades
│   ├── types/                        # tipos compartidos
│   ├── utils/                        # funciones puras compartidas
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

Reglas:

- **Nombres de carpeta**: `kebab-case` y en minúscula (`order-items`).
- **Nombres de fichero**: los componentes usan `PascalCase` y coinciden con el componente que contienen (`OrderSummary` → `OrderSummary.tsx`); el resto, `camelCase` (`useOrder.ts`, `formatMoney.ts`, `orderKeys.ts`).
- Los tests se colocan **junto al fichero que prueban** (`OrderSummary.test.tsx`).
- Una funcionalidad solo crea las carpetas que necesita.
- Cada funcionalidad expone su **API pública** en `index.ts`: lista explícita de exportaciones con nombre, ordenada, sin `export *`. Es el único fichero de la funcionalidad que se puede importar desde fuera.
- Los ficheros `index.ts` solo existen en la raíz de cada funcionalidad; no se crean barriles dentro de `components/`, `hooks/`, etc.

## 4. Arquitectura por funcionalidades

La aplicación se compone de tres niveles. Las dependencias apuntan **solo hacia abajo**:

```mermaid
flowchart TD
    app["app (proveedores, router y rutas)"] --> features["features (una por funcionalidad)"]
    app --> shared["código compartido (components, hooks, lib, stores, types, utils, config)"]
    features --> shared
```

| Nivel | Contenido | Puede importar |
|---|---|---|
| `app` | Proveedores globales, router, rutas y composición de pantallas | `features` (solo su `index.ts`) y código compartido |
| `features/<nombre>` | Componentes, hooks, acceso a la API, estado y utilidades de una funcionalidad | Código compartido y su propio contenido |
| Compartido | `components`, `hooks`, `lib`, `stores`, `types`, `utils`, `config` | Solo otro código compartido |

Reglas:

- El código compartido **no importa** de `features` ni de `app`.
- Una funcionalidad **no importa** de `app` ni de **otra funcionalidad**. Cuando una pantalla necesita varias funcionalidades, se compone en `app/routes`.
- Desde fuera de una funcionalidad solo se importa su `index.ts`.
- No hay dependencias circulares.
- La **lógica de negocio** (reglas, cálculos, validaciones) vive en funciones puras en `utils/` o en hooks de la funcionalidad, no en los componentes de presentación; los componentes pintan datos y delegan las acciones.
- Las rutas de `app/routes` son componentes finos: leen parámetros de la URL, componen componentes de las funcionalidades y no contienen lógica propia.

Estas reglas se verifican con **dependency-cruiser** (`.dependency-cruiser.cjs`):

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

## 5. Componentes y ficheros

### Un fichero, un componente

- Cada fichero define **un solo componente** exportado. Los subcomponentes se extraen a su propio fichero.
- La interfaz de **props** (`<Componente>Props`) forma parte del fichero del componente. El resto de tipos compartidos se declaran en `types/`.
- Se usan **componentes de función** declarados con `function`; no se usan clases.
- Se usan **exportaciones con nombre**; no hay `export default` (salvo ficheros de configuración de herramientas).
- Un hook por fichero (`useOrder.ts`) y un almacén de Zustand por fichero (`useOrderFiltersStore.ts`).

### Orden del contenido de un componente

Dentro de un fichero: imports, interfaz de props, constantes del módulo y componente. Dentro del componente, siempre en este orden:

1. Hooks (contexto, traducciones, estado local, consultas, almacenes).
2. Valores derivados.
3. Manejadores de eventos.
4. Efectos (`useEffect`), solo cuando sean imprescindibles.
5. Salidas anticipadas (carga, error, vacío) y, por último, el JSX.

### Ejemplo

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

### Otras reglas

- Los componentes de presentación no hacen peticiones: reciben datos por props o los obtienen con hooks de su funcionalidad.
- No se memoiza de forma preventiva (`memo`, `useMemo`, `useCallback`): solo cuando una medición lo justifica.
- Las listas usan `key` estable (un identificador, nunca el índice si el orden cambia).
- No se escriben textos visibles en el JSX: se usan claves de traducción (sección 9.5).
- Los componentes deben ser **accesibles** y **responsive** (sección 9.7): elementos semánticos, etiquetas asociadas a los campos, navegación por teclado y roles ARIA solo cuando haga falta (`eslint-plugin-jsx-a11y` detecta los errores habituales).

## 6. Estilo y calidad de código

- El formato lo aplica **Prettier** (`printWidth` 100, comillas simples, comas finales); el lint lo hace **ESLint** con `typescript-eslint` en modo estricto con información de tipos.
- Se utiliza TypeScript en **modo estricto**: no se usa `any` (se usa `unknown` y se acota) ni aserciones de tipo (`as`) salvo en los bordes justificados con un comentario, y los `@ts-ignore` están prohibidos (`@ts-expect-error` con explicación si es imprescindible).
- Los imports se ordenan automáticamente con `eslint-plugin-simple-import-sort`.
- **Nombres**: variables, funciones y propiedades en `camelCase`; componentes, tipos e interfaces en `PascalCase`; constantes de módulo en `UPPER_SNAKE_CASE`; hooks con prefijo `use`; booleanos con prefijo `is`, `has` o `can`. Todo en inglés.
- No se usa `console`: se utiliza el módulo `logger` (sección 9.6).

### Idioma del código

Todo lo que forma parte del código fuente se escribe **en inglés**:

- **Identificadores y ficheros**: nombres de variables, funciones, componentes, hooks, tipos, constantes, carpetas y ficheros.
- **Comentarios y documentación del código** (TSDoc).
- **Excepciones y errores**: los mensajes de `Error` y de las clases de error propias (por ejemplo, `ApiError`), y los mensajes de validación de Zod.
- **Mensajes de log** del módulo `logger` (sección 9.6).
- **Tests**: nombres de los tests (`it('shows the order status')`), descripciones de `describe`, datos de prueba y comentarios.
- **Claves de traducción** (sección 9.5).

Quedan fuera de esta regla los **textos visibles para el usuario**, que se escriben en los ficheros de traducción de cada idioma (`src/locales`), nunca en el código. Un mensaje de error técnico (para desarrolladores y logs) está en inglés; el mensaje que ve el usuario se obtiene de una clave de traducción.

### Documentación del código

- Las **funciones, componentes, hooks y tipos exportados** por la API pública de una funcionalidad (`index.ts`) y por el código compartido llevan comentario **TSDoc en inglés** (`/** … */`).
- Se documenta el propósito, no la implementación; no se repiten los tipos (TypeScript ya los declara). `@param` y `@returns` solo cuando aportan información.
- Las propiedades de las interfaces de props que no sean evidentes se documentan.
- Los comentarios explican el **porqué**, no el qué. Se mantienen actualizados con el código en el mismo PR.

## 7. Nombres expuestos a la red: camelCase

El backend expone todos sus nombres en `camelCase`, por lo que el frontend los usa **tal cual**, sin capa de conversión:

| Ámbito | Ejemplo |
|---|---|
| Propiedades JSON de peticiones y respuestas | `customerId`, `createdAt` |
| Parámetros de ruta | `/api/v1/orders/{orderId}` |
| Parámetros de consulta | `?pageSize=20&sortBy=createdAt` |
| Campos de formularios enviados | `customerId` |
| Cabeceras personalizadas | `correlationId` |

- Las propiedades de los tipos que representan datos de la API tienen exactamente el nombre que viaja por la red; no se renombran ni se transforman (`snake_case` ↔ `camelCase`).
- Si un dato de la API llega en otro formato, es un defecto del contrato y se corrige en el backend, no en el frontend.
- Los tipos de la API **se generan** (sección 9.2), por lo que los nombres no pueden divergir.

## 8. Configuración

La configuración se carga **únicamente desde variables de entorno** de Vite (prefijo `VITE_`), leídas y **validadas con Zod en un único módulo**, `src/config/env.ts`. Ningún otro fichero lee `import.meta.env`.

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

Reglas:

- Si falta una variable obligatoria o tiene un valor inválido, la aplicación **falla al arrancar** con un mensaje claro.
- El proyecto incluye un fichero **`.env.example`** con todas las variables (sin valores reales) y se documentan en el documento del proyecto.
- Las variables `VITE_*` **se incrustan en el código publicado y son visibles para cualquier usuario**: no se guardan en ellas secretos, claves privadas ni credenciales.
- Los valores se fijan **en tiempo de compilación**: se genera un artefacto por entorno.
- Las propiedades de `env` están en `camelCase` y se usan desde el resto de la aplicación importando `env`.

## 9. Tecnologías

### 9.1 Vite, React y React Router

- La aplicación es una **SPA** compilada con Vite (`vite build` genera `dist/`) y servida como ficheros estáticos; el servidor debe devolver `index.html` para las rutas desconocidas.
- El enrutado usa el **modo datos** de React Router (`createBrowserRouter` y `RouterProvider`); las rutas se definen en `src/app/routes`.
- Las rutas se cargan de forma **diferida** (`lazy`) para dividir el código por pantalla.
- Cada ruta define un `errorElement` para que un fallo no deje la aplicación en blanco.
- `main.tsx` solo monta la aplicación; los proveedores (consultas, router, i18n) se componen en `app/providers`.

### 9.2 Cliente de la API y tipos generados

- Los **tipos de la API se generan** desde la especificación OpenAPI del backend (`/api/v1/openapi.json`) con `openapi-typescript`, mediante `npm run api:generate`, y se guardan en `src/lib/api/schema.d.ts`.
- El fichero generado **se versiona** y no se edita a mano. Se regenera cuando cambia el contrato y en CI se comprueba que está actualizado.
- Las llamadas HTTP se hacen con **`ky`**, a través de una instancia única en `src/lib/api/client.ts` que fija la URL base, el tiempo máximo y los reintentos de las lecturas, añade las cabeceras comunes y traduce los errores a un tipo propio (`ApiError`).
- Las rutas siguen el patrón `/api/v<version>/<path>`: la versión se fija en un único punto (el cliente). Cuando el backend publica una versión nueva e incompatible, se actualiza ese punto y se regeneran los tipos.
- Cada funcionalidad declara sus funciones de acceso en `features/<nombre>/api`, tipadas con los esquemas generados.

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

### 9.3 Estado: TanStack Query y Zustand

**Estado de servidor (TanStack Query)**

- Todo dato que procede de la API se obtiene con `useQuery` y se modifica con `useMutation`; la caché, los reintentos y la invalidación los gestiona la librería.
- Los datos del servidor **no se copian** a Zustand ni a `useState`.
- Las **claves de consulta** se definen en una fábrica por funcionalidad (`orderKeys.ts`), nunca como literales dispersos.
- Tras una mutación se invalidan las consultas afectadas.
- Cada consulta o mutación se encapsula en un **hook de la funcionalidad** (`useOrder`, `useCancelOrder`); los componentes no llaman a `useQuery` directamente.
- El `QueryClient` se crea en `src/lib/query` y se provee en `app/providers`.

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

**Estado de cliente (Zustand)**

- Zustand se utiliza **solo para estado de interfaz o de cliente** que no procede del servidor y que se comparte entre componentes (selección, paneles abiertos, preferencias).
- Un almacén por fichero, con nombre `use<Nombre>Store`; los componentes consumen **selectores**, no el almacén completo.
- Un almacén de una funcionalidad vive en `features/<nombre>/stores`; solo los realmente globales van en `src/stores`.

**Dónde va cada estado**

| Tipo de estado | Dónde se gestiona |
|---|---|
| Datos del servidor | TanStack Query |
| Estado compartido de interfaz | Zustand |
| Filtros, paginación y orden que deben poder compartirse o recargarse | Parámetros de la URL (`useSearchParams`) |
| Estado de un solo componente (campo de formulario, apertura de un menú) | `useState` |

### 9.4 Interfaz y estilos: Tailwind CSS y shadcn/ui

- Los estilos se escriben con **clases de utilidad de Tailwind CSS**; no hay estilos en línea (`style`) ni hojas CSS por componente. `index.css` contiene solo la importación de Tailwind y las variables de diseño.
- Los **colores, espaciados y tipografías** se definen como variables de diseño (tokens) en `index.css` y se usan por su nombre; no hay valores literales dispersos.
- Los componentes base proceden de **shadcn/ui**: se añaden al proyecto con su CLI en `src/components/ui` y pasan a ser código del proyecto, sujeto a las mismas reglas (lint, tipos y tests). Se apoyan en Radix, que aporta accesibilidad.
- La composición de clases usa una función `cn` (`clsx` + `tailwind-merge`) y las variantes de un componente se definen con `class-variance-authority`.
- Si un patrón de clases se repite, se extrae un componente, no una clase CSS.
- `prettier-plugin-tailwindcss` ordena las clases automáticamente.

### 9.5 Internacionalización: react-i18next

- Los textos visibles **no se escriben en el código**: se obtienen con `useTranslation` mediante claves.
- Las traducciones están en `src/locales/<idioma>/<espacio-de-nombres>.json`, con un espacio de nombres por funcionalidad (`orders.json`) y uno común (`common.json`). Los idiomas disponibles son `en` y `es`, con `en` como idioma de respaldo.
- Las **claves** se escriben en inglés, en `camelCase` y agrupadas (`summary.title`).
- Toda clave nueva se añade en **todos los idiomas** en el mismo PR.
- Las fechas, números e importes se formatean con `Intl` (o el formateo de i18next), no con cadenas construidas a mano.
- La configuración de i18next está en `src/lib/i18n`.

### 9.6 Logging

- No se usa `console` directamente (la regla `no-console` lo prohíbe); se utiliza el módulo `logger` de `src/lib/logger`, que escribe en consola con **niveles** y descarta los inferiores a `VITE_LOG_LEVEL`.
- Los niveles se usan así:

| Nivel | Uso |
|---|---|
| `debug` | Flujo de ejecución y detalle útil al depurar (no se emite en producción) |
| `info` | Acciones relevantes del usuario y hitos de negocio (envío de un pedido, cancelación) |
| `warn` | Situaciones anómalas recuperables (reintento, valor por defecto) |
| `error` | Fallos inesperados (error de la API, excepción capturada en un `ErrorBoundary`) |

- Los manejadores de eventos, hooks y funciones con comportamiento relevante dejan trazas que permitan seguir el flujo; los componentes **no registran durante el renderizado**.
- Se registra un mensaje estable en inglés y los datos variables en el segundo argumento (`logger.info('Order cancellation requested', { orderId })`).
- **No se registran** secretos, tokens ni datos personales.
- Si el proyecto lo requiere, los errores se envían además a un servicio de seguimiento de errores desde el propio módulo `logger`.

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

### 9.7 Diseño adaptable y accesibilidad (WCAG 2.0 AA)

Toda aplicación frontend debe ser **responsive** y cumplir como mínimo las pautas **WCAG 2.0 nivel AA**.

**Diseño responsive**

- El diseño es **mobile-first**: los estilos base son los de pantalla pequeña y se amplían con los puntos de ruptura de Tailwind (`sm:`, `md:`, `lg:`, `xl:`).
- `index.html` declara `<meta name="viewport" content="width=device-width, initial-scale=1">`. **No se bloquea el zoom** (`user-scalable=no`, `maximum-scale`).
- Se usan unidades relativas (`rem`, `%`, clases de Tailwind) y maquetación con *flex* o *grid*; no hay anchos fijos en píxeles que provoquen desplazamiento horizontal, e imágenes y medios se adaptan al contenedor (`max-w-full`).
- Toda la **funcionalidad está disponible en todos los tamaños**: no se ocultan acciones en móvil.
- Los elementos interactivos tienen una zona táctil cómoda (se recomienda un mínimo de 44 × 44 px).
- Se verifica como mínimo en anchos de **360, 768 y 1280 px**; los tests e2e se ejecutan con un proyecto de Playwright móvil y otro de escritorio.

**Accesibilidad (WCAG 2.0 AA)**

| Principio | Requisitos aplicados en la práctica |
|---|---|
| **Perceptible** | Alternativa de texto en imágenes (`alt`) y nombre accesible en botones con solo icono (1.1.1). Estructura semántica: encabezados ordenados, listas, regiones (`header`, `nav`, `main`, `footer`) y tablas con `th` (1.3.1) y orden de lectura lógico (1.3.2). La información no se transmite solo con el color (1.4.1). Contraste mínimo de **4,5:1** en texto normal y **3:1** en texto grande (1.4.3). El texto se puede ampliar al **200 %** sin perder contenido ni funcionalidad (1.4.4). No se usan imágenes de texto (1.4.5). |
| **Operable** | Todo es operable con **teclado**, sin trampas de foco (2.1.1, 2.1.2). Enlace para saltar al contenido principal (2.4.1). Título de página descriptivo, actualizado en cada cambio de ruta (2.4.2). Orden de foco lógico: el foco se mueve al contenido al cambiar de ruta y vuelve al origen al cerrar un diálogo (2.4.3). Enlaces con texto que indica su propósito (2.4.4). Encabezados y etiquetas descriptivos (2.4.6). **Foco visible** siempre (2.4.7): no se elimina el contorno sin ofrecer una alternativa. Los límites de tiempo son ajustables (2.2.1) y no hay contenido que parpadee más de tres veces por segundo (2.3.1). |
| **Comprensible** | Idioma de la página declarado con `lang` y actualizado al cambiar el idioma de la interfaz (3.1.1). Sin cambios de contexto inesperados al recibir el foco o al introducir datos (3.2.1, 3.2.2). Navegación y componentes consistentes entre pantallas (3.2.3, 3.2.4). Campos con **etiqueta** o instrucciones (3.3.2); errores identificados y descritos **en texto**, con sugerencia de corrección (3.3.1, 3.3.3); acciones con consecuencias importantes reversibles o con confirmación (3.3.4). |
| **Robusto** | HTML válido y nombre, rol y valor accesibles en todos los componentes (4.1.1, 4.1.2). Los mensajes dinámicos (carga, errores, confirmaciones) se anuncian con `role="status"` o `role="alert"`. |

Prácticas:

- Se usa **HTML semántico** antes que ARIA: `button` para acciones, `a` para navegación, `label` para campos; ARIA solo cuando no existe un elemento nativo equivalente. Los componentes de shadcn/ui (Radix) ya resuelven teclado, foco y roles de diálogos, menús y desplegables, y no se degradan.
- En formularios, cada campo tiene una `label` asociada; los errores se vinculan al campo con `aria-describedby` y `aria-invalid`.
- Los colores del tema se definen de modo que **todas las combinaciones de texto y fondo** cumplan el contraste exigido, en todos los temas disponibles.
- Los textos y mensajes de error accesibles también se traducen (sección 9.5).
- La conformidad se **comprueba de forma automática** con `eslint-plugin-jsx-a11y` y con **axe-core** en los tests de integración (`vitest-axe`) y e2e (`@axe-core/playwright`), que fallan si detectan violaciones (sección 10).
- Las herramientas automáticas solo detectan una parte de los problemas: antes de publicar una pantalla nueva o un cambio importante de interfaz se hace además una **revisión manual** (navegación solo con teclado, zoom al 200 %, lector de pantalla y comprobación de contraste).

### 9.8 Seguridad

- **Autenticación**: delegada en un proveedor de identidad externo (OIDC). La SPA usa el flujo **Authorization Code con PKCE** mediante una librería mantenida (`oidc-client-ts`), configurada en `src/lib/auth`; el protocolo no se implementa a mano. La URL del proveedor y el identificador del cliente son configuración pública (`VITE_OIDC_AUTHORITY`, `VITE_OIDC_CLIENT_ID`), no secretos.
- **Tokens**: solo **en memoria** (`InMemoryWebStorage`); nunca en `localStorage`, `sessionStorage` ni en cookies accesibles desde JavaScript. El token de acceso se añade a las peticiones en un único punto, un *hook* de la instancia de `ky`, y no se escribe en logs ni en la URL.
- **Autorización**: la interfaz oculta o deshabilita lo que el usuario no puede hacer solo para mejorar la experiencia; **no es un control de seguridad**, porque el backend vuelve a comprobarlo siempre. Los permisos proceden del token o del backend, nunca de valores editables por el usuario.
- **XSS**: no se usa `dangerouslySetInnerHTML` (regla `react/no-danger`); si es imprescindible mostrar HTML externo, se sanea con una librería específica y se justifica en el PR. Las URL que proceden de datos se validan (solo `https:`), los enlaces externos usan `rel="noopener noreferrer"` y no se usan `eval`, `new Function` ni cadenas como código.
- **Cabeceras**: el servidor que entrega la SPA envía una **Content-Security-Policy** restrictiva (`script-src 'self'` sin `'unsafe-inline'` ni `'unsafe-eval'`, `connect-src` solo con la API y el proveedor de identidad, `frame-ancestors 'none'`), además de `Strict-Transport-Security`, `X-Content-Type-Options: nosniff` y `Referrer-Policy`.
- **Datos y secretos**: el *bundle* es público y no contiene secretos (sección 8); no se guardan datos sensibles en el almacenamiento del navegador y los errores que ve el usuario no revelan detalles técnicos.
- **Dependencias y repositorio**: `npm audit` audita las dependencias (falla con severidad alta o crítica), las dependencias nuevas se revisan (necesidad, mantenimiento y licencia) y `gitleaks` detecta secretos en el repositorio.

## 10. Tests

- Se recomienda disponer de tres niveles de pruebas:

| Nivel | Qué prueba | Herramientas | Recomendación |
|---|---|---|---|
| **Unitarias** | Funciones puras, hooks, almacenes y componentes aislados (con datos por props o con las funciones de la API sustituidas); sin red | Vitest y Testing Library | Recomendadas, con una **cobertura mínima del 80 %** |
| **Integración** | Una funcionalidad completa (componentes, hooks, consultas y router) contra una API simulada | Vitest, Testing Library y MSW | Recomendadas |
| **End-to-end (e2e)** | Flujos completos en un navegador real contra la aplicación desplegada y su backend real | Playwright | Recomendadas |

- Los tests unitarios se colocan junto al código (`OrderSummary.test.tsx`) y los de integración llevan el sufijo `.integration.test.tsx` y también están junto a su funcionalidad. Los tests e2e están en `e2e/`, organizados por funcionalidad (`*.spec.ts`).
- Los tests se escriben con la estructura *arrange / act / assert* y describen **comportamiento visible para el usuario**, no detalles de implementación.
- Los elementos se localizan con **consultas accesibles** de Testing Library (`getByRole`, `getByLabelText`); `getByTestId` es el último recurso. Las interacciones usan `@testing-library/user-event`.
- Los tests deben ser **independientes y repetibles**: no dependen del orden de ejecución ni de datos previos. Los tests e2e crean los datos que necesitan.
- Los tests (unitarios, de integración y e2e) **se ejecutan siempre dentro de contenedores Docker**, tanto en local como en CI, con la misma imagen y versiones de Node.js y del navegador de Playwright (imagen oficial de Playwright). Los tests e2e se lanzan contra la aplicación y su backend levantados también como contenedores (por ejemplo, con Docker Compose); no se prueba contra servicios instalados en el equipo ni contra entornos compartidos.
- Los manejadores de MSW están en `src/testing/mocks`; la configuración común (matchers de `jest-dom`, limpieza tras cada test y arranque de MSW) en `src/testing/setup.ts`.
- Los tests e2e se localizan por rol y texto accesible y se configuran con la URL base de la aplicación (`E2E_BASE_URL`) y con proyectos de Playwright para móvil y escritorio.
- **Accesibilidad**: cada pantalla y componente relevante se comprueba con axe-core. En integración, `expect(await axe(container)).toHaveNoViolations()` (`vitest-axe`); en e2e, `new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()` (`@axe-core/playwright`), comprobando que no hay violaciones.

`vitest.config.ts` (fragmento):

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

### Ejecución en contenedores

Ejemplo de imagen y de `docker-compose.test.yml` para las pruebas. Los tests unitarios y de integración se ejecutan en la imagen `tests`; los e2e, además, contra la aplicación y su backend levantados como contenedores (el proveedor de identidad `idp` de la configuración se añade como otro servicio, por ejemplo Keycloak con un realm de pruebas):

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

`--no-deps` evita levantar la aplicación y el backend cuando los tests no los necesitan.

La versión de la imagen de Playwright **debe coincidir con la de `@playwright/test`** en `package-lock.json`; por eso no se escribe a mano en el `Dockerfile`, sino que se obtiene del proyecto con el comando anterior (en CI, en un paso previo) y se pasa como argumento de build. Si no coincide, Playwright no encuentra los navegadores de la imagen.

### Cobertura

- La cobertura de los tests unitarios debe ser, como mínimo, del **80 %** en líneas, funciones, ramas y sentencias sobre el código de `src/`; se mide con Vitest (`@vitest/coverage-v8`).
- `npm test` ejecuta solo los tests unitarios con cobertura y **falla si algún umbral baja del 80 %** (`thresholds`). Los ficheros generados, los de tests y `main.tsx` están excluidos de la medición.
- Los tests de integración (`npm run test:integration`) y e2e (`npm run test:e2e`) se ejecutan de forma explícita, en CI y cuando se modifican funcionalidades completas; no cuentan para el umbral.
- El porcentaje es un mínimo, no un objetivo: se priorizan los tests que verifican reglas de negocio y casos de error sobre los que solo recorren líneas.

## 11. Verificación

Estas comprobaciones se ejecutan en local antes de abrir un PR y en CI; si alguna falla, el cambio no se integra:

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

La ejecución de `npm test` incluye la comprobación de la cobertura mínima del 80 %. Los tests de integración y e2e, recomendados, se ejecutan aparte (ver sección 10). En CI, además, se regenera el cliente de la API y se comprueba que `schema.d.ts` no cambia.

| Herramienta | Qué comprueba |
|---|---|
| `prettier` | Formato del código |
| `eslint` | Calidad, hooks, accesibilidad, orden de imports, buenas prácticas de React y TypeScript, y reglas de seguridad (XSS, `eval`) |
| `tsc` | Tipado estático (modo estricto) |
| `dependency-cruiser` | Dependencias entre `app`, funcionalidades y código compartido, y ciclos |
| `vitest` | Tests unitarios y cobertura mínima del 80 % (los de integración se ejecutan con `test:integration`) |
| `playwright` | Tests e2e, en móvil y escritorio, incluida la accesibilidad con axe-core (se ejecutan con `test:e2e`) |
| `vite build` | La aplicación compila para producción |
| `npm audit` | Dependencias con vulnerabilidades conocidas (falla con severidad alta o crítica) |
| `gitleaks` | Secretos en el código y en el historial |

## 12. Resumen de restricciones

| Acción | Permitida |
|---|---|
| Instalar dependencias globalmente o ejecutar herramientas fuera de las del proyecto | ❌ |
| Versionar `node_modules/`, `dist/` o ficheros `.env` con valores reales | ❌ |
| Escribir código de aplicación en JavaScript, o usar `any`, `@ts-ignore` o aserciones de tipo sin justificar | ❌ |
| Importar entre funcionalidades, o desde una funcionalidad hacia `app` | ❌ |
| Que el código compartido importe de `features` o de `app` | ❌ |
| Importar ficheros internos de una funcionalidad en lugar de su `index.ts` | ❌ |
| Dependencias circulares | ❌ |
| Dos o más componentes en un mismo fichero | ❌ |
| `export default` (salvo ficheros de configuración) o `export *` | ❌ |
| Componentes de clase | ❌ |
| Lógica de negocio dentro de los componentes de presentación o de las rutas | ❌ |
| Copiar datos del servidor a Zustand o a `useState` | ❌ |
| Llamar a `useQuery` o `useMutation` directamente desde un componente | ❌ |
| Escribir a mano los tipos de la API o editar `schema.d.ts` | ❌ |
| Estilos en línea o CSS por componente en lugar de clases de Tailwind | ❌ |
| Textos visibles escritos directamente en el JSX | ❌ |
| Interfaces que no son *responsive* o que ocultan funcionalidad en pantallas pequeñas | ❌ |
| Bloquear el zoom del navegador o eliminar el indicador de foco sin alternativa | ❌ |
| Incumplir WCAG 2.0 AA (contraste, teclado, etiquetas, textos alternativos, etc.) | ❌ |
| Convertir los nombres de la API a otro formato distinto de `camelCase` | ❌ |
| Leer `import.meta.env` fuera de `src/config/env.ts` | ❌ |
| Guardar secretos o credenciales en variables `VITE_*` | ❌ |
| `console.*`, o registrar secretos o datos personales en logs | ❌ |
| Funciones, componentes, hooks y tipos públicos sin documentar, o documentados en un idioma distinto del inglés | ❌ |
| Código fuente (identificadores, comentarios, excepciones, mensajes de log, tests) escrito en un idioma distinto del inglés | ❌ |
| Guardar tokens o datos sensibles en `localStorage`, `sessionStorage` o cookies accesibles desde JavaScript | ❌ |
| `dangerouslySetInnerHTML` sin sanear, o `eval` | ❌ |
| Tratar la ocultación en la interfaz como control de acceso (el backend siempre comprueba los permisos) | ❌ |
| Integrar cambios sin pasar `prettier`, `eslint`, `tsc`, `dependency-cruiser`, `npm audit`, `gitleaks`, los tests con cobertura ≥ 80 % y la compilación | ❌ |
| Ejecutar los tests fuera de contenedores Docker (en el equipo local o contra entornos compartidos) | ❌ |

## 13. Checklist rápida

**Al crear un proyecto**
- [ ] Versión de Node.js fijada (`.nvmrc` y `engines`) y `package-lock.json` versionado.
- [ ] `tsconfig.json` en modo estricto y alias `@/` configurado también en Vite.
- [ ] Prettier, ESLint y dependency-cruiser configurados con las reglas de esta guía.
- [ ] Estructura `src/app`, `src/features`, `src/components`, `src/lib`… creada.
- [ ] `.env.example` y `src/config/env.ts` con la validación de las variables.
- [ ] Cliente de la API (`ky`) y tipos generados con `npm run api:generate`.
- [ ] Cliente OIDC configurado (Authorization Code con PKCE, tokens en memoria) y CSP y cabeceras de seguridad en el servidor de la SPA.
- [ ] Vitest con proyectos `unit` e `integration` y umbral de cobertura del 80 %.

**Antes de abrir un PR**
- [ ] `prettier`, `eslint`, `tsc`, `dependency-cruiser`, `npm audit`, `gitleaks`, los tests y `vite build` pasan.
- [ ] Un componente por fichero, con exportaciones con nombre y `index.ts` de la funcionalidad actualizado (lista ordenada).
- [ ] Dependencias correctas: ninguna funcionalidad importa de otra ni de `app`, y solo se importa el `index.ts` de cada una.
- [ ] Los datos del servidor se obtienen con hooks de TanStack Query con claves de una fábrica; el estado de cliente, con Zustand solo cuando hace falta.
- [ ] Tipos de la API regenerados si cambió el contrato; nombres de la red en `camelCase` sin conversiones.
- [ ] Textos visibles en ficheros de traducción, con la clave añadida en `en` y en `es`.
- [ ] Estilos con Tailwind, diseño *mobile-first* y funcionalidad completa en 360, 768 y 1280 px.
- [ ] WCAG 2.0 AA: HTML semántico, etiquetas, textos alternativos, contraste, teclado y foco visible; sin violaciones de axe-core.
- [ ] Revisión manual (teclado, zoom al 200 %, lector de pantalla) en pantallas nuevas o con cambios importantes.
- [ ] Sin lectura directa de `import.meta.env`, sin `console`, sin secretos ni datos personales en logs.
- [ ] Hooks y manejadores con trazas `debug`/`info`/`warn`/`error` útiles para seguir el flujo.
- [ ] Funciones, componentes, hooks y tipos públicos documentados en inglés (TSDoc).
- [ ] Código fuente, comentarios, excepciones, logs y tests escritos en inglés; textos visibles solo en ficheros de traducción.
- [ ] Seguridad: tokens solo en memoria, sin `dangerouslySetInnerHTML` sin sanear, permisos comprobados también en el backend y CSP actualizada si cambian los orígenes.
- [ ] Tests unitarios nuevos o actualizados, con cobertura total ≥ 80 %.
- [ ] Tests de integración y e2e añadidos o actualizados cuando el cambio afecta a funcionalidades completas (recomendado).
- [ ] Los tests (unitarios, de integración y e2e) se ejecutan en contenedores Docker, en local y en CI.
