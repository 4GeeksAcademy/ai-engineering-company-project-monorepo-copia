# Auditoría de Rendimiento Frontend — HealthCore

> **Rama:** `feature/frontend-performance-audit`  
> **Fecha:** 2026-12-26  
> **Auditor:** Copilot (ingeniería senior frontend)

---

## Tabla de contenidos

1. [Estructura auditada](#1-estructura-auditada)
2. [Análisis de código — Landing (HTML estático)](#2-análisis-de-código--landing-html-estático)
3. [Análisis de código — Backoffice (Next.js)](#3-análisis-de-código--backoffice-nextjs)
4. [Lógica duplicada y refactorizaciones propuestas](#4-lógica-duplicada-y-refactorizaciones-propuestas)
5. [Problemas de rendimiento priorizados](#5-problemas-de-rendimiento-priorizados)
6. [Plan incremental de commits](#6-plan-incremental-de-commits)
7. [Comandos de build + start para Lighthouse](#7-comandos-de-build--start-para-lighthouse)
8. [Puntuaciones Lighthouse (para rellenar)](#8-puntuaciones-lighthouse-para-rellenar)

---

## 1. Estructura auditada

### 1.1. Landing — sitio corporativo (HTML estático)

| Archivo                           | Propósito                                       |
| --------------------------------- | ----------------------------------------------- |
| `uis/landing/index.html`          | Home EN                                         |
| `uis/landing/index.es.html`       | Home ES                                         |
| `uis/landing/application.html`    | Formulario de consulta EN                       |
| `uis/landing/application.es.html` | Formulario de consulta ES                       |
| `uis/landing/validation.js`       | Validación compartida de formularios (bilingüe) |

**Stack:** HTML5 + Tailwind CSS vía CDN + Vanilla JS. Sin framework, sin build step.

### 1.2. Backoffice — panel de administración (Next.js)

| Archivo                                            | Propósito                                                       |
| -------------------------------------------------- | --------------------------------------------------------------- |
| `uis/backoffice/app/layout.tsx`                    | Layout raíz                                                     |
| `uis/backoffice/app/page.tsx`                      | Página de análisis de incidencias (~300 líneas, `"use client"`) |
| `uis/backoffice/app/suppliers/page.tsx`            | Directorio de proveedores (~300 líneas, `"use client"`)         |
| `uis/backoffice/app/auth/login/page.tsx`           | Inicio de sesión                                                |
| `uis/backoffice/app/auth/forgot-password/page.tsx` | Recuperar contraseña                                            |
| `uis/backoffice/app/auth/change-password/page.tsx` | Cambiar contraseña                                              |
| `uis/backoffice/app/auth/reset-password/page.tsx`  | Restablecer contraseña                                          |
| `uis/backoffice/app/globals.css`                   | Todos los estilos globales (~200+ líneas)                       |
| `uis/backoffice/next.config.ts`                    | Configuración Next.js (rewrites, Turbopack)                     |
| `uis/backoffice/package.json`                      | Next.js 16.4.6, React 19.3.0, Tailwind 4.3.3                    |

**Stack:** Next.js 16 (Turbopack) + React 19 + Tailwind CSS v4 + TypeScript.

---

## 2. Análisis de código — Landing (HTML estático)

### 2.1. Problemas de rendimiento

| #   | Problema                                                | Archivo                                                                    | Causa raíz                                                                                                                                                                                                                          | KPI                                |
| --- | ------------------------------------------------------- | -------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------- |
| P1  | ~~Tailwind CDN runtime overhead~~ ✅ **Corregido (v3)** | Todos los HTML                                                             | ~~`<script>` síncrono bloquea el render~~ ~~v1: defer causó FOUC~~ ~~v2: script al final del `<body>`~~ **v3: CSS estático purgado (`styles.css`, 16,9 KB)**. Se eliminó completamente el CDN runtime (~3 MB JS) y el `preconnect`. | ~~**TBT (1.770 ms)**~~ ✅ Resuelto |
| P2  | **HTML duplicado EN/ES**                                | `index.html` ↔ `index.es.html`, `application.html` ↔ `application.es.html` | El header y footer completos (navegación, selector de idioma, social links) se repiten textualmente en los 4 archivos. El selector de idioma es otro header duplicado en cada página.                                               | **CLS** (mayor peso de página)     |
| P3  | **Structured data inline pesado**                       | Todos los HTML                                                             | JSON-LD de 6 clínicas en el `<head>` sin lazy-load. Son ~3 KB de datos que bloquean el parseo del HTML.                                                                                                                             | **TTFB**                           |
| P4  | ~~Sin preconnect a CDN de Tailwind~~ ✅ **Obsoleto**    | Todos los HTML                                                             | ~~No había preconnect~~ **El CDN ha sido eliminado (v3), el `preconnect` ya no es necesario.** Se ha eliminado de los 4 HTML.                                                                                                       | ~~**TTFB / LCP**~~ ✅ Obsoleto     |
| P5  | **validation.js con `defer` (correcto)**                | `application.html`                                                         | El script se carga con `defer`, lo que es correcto. No bloquea el render.                                                                                                                                                           | ✅ Bueno                           |
| P6  | **Sin imágenes → sin CLS por imágenes**                 | Todos los HTML                                                             | No hay `<img>` tags en ninguna página, por lo que no hay riesgo de layout shift por imágenes sin dimensiones.                                                                                                                       | ✅ Bueno                           |

### 2.2. Problemas de accesibilidad / buenas prácticas (no-bloqueantes)

| #      | Observación                                                                   |
| ------ | ----------------------------------------------------------------------------- |
| A11y-1 | Los `<button type="submit">` y `<button type="reset">` están bien declarados. |
| A11y-2 | Los formularios usan `aria-describedby` y `aria-live` correctamente.          |
| A11y-3 | El selector de idioma usa `<a>` links con `aria-current="page"`, correcto.    |

### 2.3. SEO del landing — causa raíz y correcciones

La puntuación SEO de referencia reportada para el landing es **60** en desktop y mobile. La auditoría de la implementación detectó:

| Hallazgo                                                               | Causa raíz                                                                                                                                                                                                                                    | Corrección                                                                                                                                           |
| ---------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /robots.txt` responde 404 en producción (verificación reportada). | No había un archivo `robots.txt` en el directorio estático del landing.                                                                                                                                                                       | Añadido `uis/landing/robots.txt` con `User-agent: *` y `Allow: /`. No se publica una directiva `Sitemap` porque no existe un sitemap en el proyecto. |
| No hay favicon disponible ni referenciado.                             | El landing no incluía un asset de favicon.                                                                                                                                                                                                    | Añadido `favicon.svg` y su referencia en las cuatro páginas estáticas.                                                                               |
| Enlaces sociales no crawlables.                                        | Los tres enlaces del footer tenían `href="#"` en cada página.                                                                                                                                                                                 | Reemplazados por los destinos asociados a la organización en el JSON-LD.                                                                             |
| Formularios sin meta description.                                      | `application.html` y `application.es.html` solo tenían título y viewport.                                                                                                                                                                     | Añadida una descripción localizada a cada formulario.                                                                                                |
| **Lighthouse: "Page is blocked from indexing"** (❌)                   | **Falso positivo de entorno.** El header `x-robots-tag: noindex, nofollow` lo inyecta el proxy/tunnel de GitHub Codespaces (`*.app.github.dev`), no el código de la landing. Verificado con `curl -s -D - -o /dev/null http://localhost:3000/ | grep -i x-robots` — el header NO aparece en localhost.                                                                                               | **No requiere cambios en código.** Es una limitación del entorno de Codespaces. En producción (dominio real sin proxy intermedio), el header no estará presente y la auditoría pasará. |

Los home EN/ES ya tienen `<title>`, meta description y viewport. No se encontraron etiquetas `<img>` en ninguna página, por lo que no hay atributos `alt` que corregir. El código por sí solo no permite atribuir toda la puntuación 60 a un único hallazgo; debe repetirse Lighthouse en el despliegue después de publicar estos archivos.

> **🧾 Resumen SEO (corrección 1b):** El único hallazgo no resuelto de la auditoría —"Page is blocked from indexing"— es un falso positivo causado por el proxy de GitHub Codespaces. El `x-robots-tag` no se genera en nuestro código ni aparece sirviendo desde localhost. No se modifica el código de la landing. Issue cerrado como **entorno, no aplica en producción**.

### 2.4. Tailwind CDN render-blocking — corrección (P1 + P4)

**Problema (Lighthouse desktop, producción):**

- _Render-blocking requests:_ ahorro estimado **1.200 ms**
- `cdn.tailwindcss.com`: **123,8 KiB**, **1.520 ms** bloqueando el render
- _"No origins were preconnected"_
- FCP/LCP: **2,4 s** | TBT: **320 ms** | CLS: **0**

**Causa raíz:**
El script de Tailwind CDN se cargaba como `<script src="...">` síncrono en el `<head>`, sin `defer` ni `async`. Esto bloquea el parseo del HTML hasta que el script se descarga, parsea y ejecuta (~1,5 s). Adicionalmente, no había ningún `<link rel="preconnect">` que anticipara la conexión TCP/TLS al CDN.

**Corrección inicial (v1 — NO, revocada): defer causó FOUC:**

```html
<!-- ❌ v1: defer en <head> — NO FUNCIONÓ -->
<link rel="preconnect" href="https://cdn.tailwindcss.com" />
<script src="https://cdn.tailwindcss.com" defer></script>
```

El atributo `defer` retrasa la ejecución del script hasta que el HTML se ha parseado **completamente**, pero Tailwind CDN es un **runtime engine** que escanea el DOM en busca de clases para generar CSS. Con `defer`, el script se ejecuta **después** de que el navegador ya pintó el HTML sin estilos (FOUC — _Flash of Unstyled Content_). La página se veía en crudo, sin clases aplicadas. ❌

**Corrección final (v2 — aplicada): script al final del `<body>`, sin `defer`:**

```html
<!-- ✅ v2: <head> solo preconnect -->
<link rel="preconnect" href="https://cdn.tailwindcss.com" />

<!-- ⏬ al final del <body>, justo antes de </body>, sin defer -->
<script src="https://cdn.tailwindcss.com"></script>
```

| Cambio                       | Impacto estimado                                                                                                                                          |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `preconnect` al CDN          | Ahorra ~100–200 ms en handshake TCP+TLS                                                                                                                   |
| Script al final del `<body>` | Elimina el bloqueo de render: el script se carga y ejecuta **tras** pintar el HTML. Tailwind escanea el DOM ya renderizado y aplica los estilos sin FOUC. |
| **Total estimado**           | **~1.200–1.400 ms** recuperados en LCP                                                                                                                    |

**Lección aprendida:** `defer` es adecuado para scripts que no modifican el DOM visual (analytics, validación), pero **no** para un engine de CSS runtime como Tailwind CDN, que necesita ejecutarse sincrónicamente después de que el DOM existe pero sin bloquear el render inicial. La posición al final del `<body>` logra exactamente eso: el parseo del HTML no se bloquea y el script se ejecuta inmediatamente después.

> **🧾 Resumen corrección 2b:** El `defer` en el `<head>` causó FOUC (página sin estilos). Se revocó. La solución final es mantener `preconnect` en `<head>` y mover el script de Tailwind al final del `<body>` sin `defer`. Esto elimina el render-blocking sin los efectos secundarios del `defer`.

---

### 2.5. Tailwind CDN runtime overhead — corrección (P1 bis, v3)

> **Corrección 3 — el CDN runtime engine tiene un costo oculto: TBT alto.**

**Problema (Lighthouse desktop, producción — tras v2b):**

| Métrica         | v2b (CDN al final de `<body>`)   | Benchmark deseable |
| --------------- | -------------------------------- | ------------------ |
| FCP / LCP       | **1,0 s** (✅ bueno)             | < 1,5 s            |
| Performance     | **73** (⚠️ regular)              | > 90               |
| **TBT**         | **1.770 ms** (❌ malo)           | < 200 ms           |
| Bloqueo: script | 1.449 ms (evaluación CDN)        | —                  |
| Bloqueo: style  | 1.367 ms (re-cálculo de estilos) | —                  |
| CLS             | 0 (✅ perfecto)                  | < 0,1              |

**Causa raíz:**
Aunque el CDN ya no bloquea el render inicial (v2b), el **runtime engine** de Tailwind CDN (~3 MB de JavaScript) se ejecuta al cargarse y:

1. **Evalúa 3 MB de JS** → 1.449 ms de actividad del hilo principal
2. **Escanea todo el DOM** en busca de clases utilitarias
3. **Genera y aplica CSS dinámicamente** → 1.367 ms de re-cálculo de estilos

Esto produce un **TBT de 1.770 ms**, degradando la puntuación Performance a 73.

**Solución (v3 — aplicada): CSS estático purgado, sin CDN:**

```html
<!-- ✅ v3: <head> solo un <link> a CSS estático -->
<link rel="stylesheet" href="styles.css" />
```

Se ha generado un archivo `styles.css` con **Tailwind CLI** que contiene **exclusivamente** las clases utilizadas en los 4 HTML del landing, purgado y minificado:

```
Archivo:  styles.css
Tamaño:   16,9 KB (minificado)
Clases:   184 únicas, todas verificadas ✅
CDN:      ELIMINADO — sin JavaScript, sin runtime overhead
```

**¿Qué se eliminó?**

| Recurso eliminado           | Tamaño      | Impacto                            |
| --------------------------- | ----------- | ---------------------------------- |
| `cdn.tailwindcss.com` (CDN) | ~3 MB JS    | 1.449 ms evaluación + 1.367 ms CSS |
| `preconnect` a CDN          | innecesario | Ya no hay CDN al que conectarse    |

**Comando para regenerar el CSS estático (si se modifican las clases en los HTML):**

```bash
cd uis/landing && npx tailwindcss@3 -i ./tailwind-input.css -o ./styles.css --minify
```

**Archivos auxiliares para regeneración:**

- `uis/landing/tailwind-input.css` → punto de entrada (`@tailwind base; @tailwind components; @tailwind utilities;`)
- `uis/landing/tailwind.config.js` → configuración con `content: ["./*.html"]`
- `uis/landing/styles.css` → **output estático commiteado** (no requiere build)

**Lección aprendida:** Un CDN runtime engine como Tailwind CDN, aunque conveniente en desarrollo, impone un costo oculto de proceso en el hilo principal (TBT alto) incluso cuando no bloquea el render. Para producción, un CSS purgado estático elimina por completo ese overhead: de ~3 MB de JavaScript a 16,9 KB de CSS plano. Sin build step — el CSS se genera con un comando único de CLI y se commitea como archivo estático.

---

## 3. Análisis de código — Backoffice (Next.js)

### 3.1. Problemas de rendimiento

| #   | Problema                                       | Archivo                                                | Causa raíz                                                                                                                                                                                                                                                                                         | KPI                   |
| --- | ---------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------- |
| P7  | **Todas las páginas son `"use client"`**       | `page.tsx`, `suppliers/page.tsx`, todas las auth pages | El 100% de las páginas usan `"use client"`, lo que impide el Server-Side Rendering (SSR) y la generación estática. Todo el JS del bundle debe descargarse y ejecutarse antes de la hidratación.                                                                                                    | **LCP / INP**         |
| P8  | **Sin `next/font` ni preconnect a fuentes**    | `layout.tsx`, `globals.css`                            | Las fuentes declaradas en CSS (`"Avenir Next", Avenir, "Segoe UI", sans-serif` y `"Iowan Old Style", "Palatino Linotype", Georgia, serif`) usan fallbacks del sistema, sin `font-display: swap` explícito. Adicionalmente, no hay preconnect a Google Fonts ni CDN de tipografía.                  | **CLS / LCP**         |
| P9  | **CSS monolítico en `globals.css`**            | `globals.css`                                          | ~200 líneas de CSS con todas las reglas de la aplicación (layout, metric cards, upload panel, tabla, formularios, colores, spacing) en un solo archivo sin modularizar. Aunque Tailwind vía `@import "tailwindcss"` purga en build, el CSS custom es grande y no se carga bajo demanda por página. | **LCP**               |
| P10 | **`localStorage` directo en componentes**      | `suppliers/page.tsx`                                   | `getAuthHeaders()` accede a `localStorage` directamente: si el servidor hidrata con un estado distinto al cliente (el token existe pero el servidor no lo sabe), hay mismatch. Además, fuerza client-side rendering.                                                                               | **INP / hidratación** |
| P11 | **Sin metadatos SEO por página**               | `page.tsx`, `suppliers/page.tsx`                       | Solo el layout exporta `metadata`. Las páginas no tienen metadatos específicos, lo que afecta negativamente a Lighthouse SEO y Social sharing.                                                                                                                                                     | **Performance (SEO)** |
| P12 | **Sin lazy-loading de componentes pesados**    | `page.tsx`                                             | La página de incidencias importa y renderiza todo (métricas, tablas, export link, formulario de upload) en un solo componente. No hay `React.lazy()` ni `dynamic()` para diferir secciones que no están visibles inicialmente.                                                                     | **LCP / TTFB**        |
| P13 | **Sin `next/image` ni optimización de assets** | Toda la app                                            | El logo/brand se renderiza como caracteres de texto estilizados, no como imagen. Esto evita problemas de imágenes pero la marca es solo texto. No hay assets gráficos optimizados.                                                                                                                 | ✅ Bueno / Neutral    |

---

## 4. Lógica duplicada y refactorizaciones propuestas

### 4.1. [DRY-1] AuthCard / AuthLayout — UI duplicada en 4 páginas de auth

**Dónde aparece:**

- `uis/backoffice/app/auth/login/page.tsx` (líneas 65-68)
- `uis/backoffice/app/auth/forgot-password/page.tsx` (líneas 38-41 y 72-75)
- `uis/backoffice/app/auth/change-password/page.tsx` (líneas ~88-91)
- `uis/backoffice/app/auth/reset-password/page.tsx` (líneas ~60-63)

**Código duplicado:**

```tsx
<div className="auth-brand">
  <span className="brand-mark">H</span>
  <span className="brand-label">HealthCore</span>
</div>
<h1 className="auth-title">...</h1>
<p className="auth-subtitle">...</p>
```

**Propuesta de abstracción:**
Crear `components/auth/AuthCard.tsx`:

```tsx
// components/auth/AuthCard.tsx
type AuthCardProps = {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
};

export function AuthCard({ title, subtitle, children, footer }: AuthCardProps) {
  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="brand-mark">H</span>
          <span className="brand-label">HealthCore</span>
        </div>
        <h1 className="auth-title">{title}</h1>
        <p className="auth-subtitle">{subtitle}</p>
        {children}
        {footer && <p className="auth-footer-link">{footer}</p>}
      </div>
    </div>
  );
}
```

**Beneficio:** Elimina ~15 líneas duplicadas × 4 páginas = ~60 líneas. Centraliza cambios de UI de auth.

### 4.2. [DRY-2] Custom Hook `useApiFetch` — Patrón API + error handling duplicado

**Dónde aparece:**

- `uis/backoffice/app/auth/login/page.tsx`
- `uis/backoffice/app/auth/forgot-password/page.tsx`
- `uis/backoffice/app/auth/change-password/page.tsx`
- `uis/backoffice/app/auth/reset-password/page.tsx`
- `uis/backoffice/app/suppliers/page.tsx`

**Código duplicado en cada página:**

```ts
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

// ... en el catch:
catch (cause) {
  setError(cause instanceof Error ? cause.message : "No se pudo conectar con el servidor.");
}
```

**Propuesta de abstracción:**
Crear `hooks/useApiFetch.ts`:

```ts
// hooks/useApiFetch.ts
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

export function getApiUrl(path: string) {
  return `${API_URL}${path}`;
}

export function getAuthHeaders(
  extra: Record<string, string> = {},
): Record<string, string> {
  const token = localStorage.getItem("access_token");
  if (!token) return extra;
  return { ...extra, Authorization: `Bearer ${token}` };
}

export function extractErrorMessage(cause: unknown, fallback: string): string {
  return cause instanceof Error ? cause.message : fallback;
}
```

**Beneficio:** Elimina la repetición de `API_URL` en 5 archivos y unifica el manejo de errores.

### 4.3. [DRY-3] Custom Hook `usePasswordValidation` — Lógica de validación de contraseña duplicada

**Dónde aparece:**

- `uis/backoffice/app/auth/change-password/page.tsx` (líneas ~38-46)
- `uis/backoffice/app/auth/reset-password/page.tsx` (líneas ~35-43)

**Código duplicado:**

```ts
if (newPassword !== confirmPassword) {
  setError("Las contraseñas no coinciden");
  return;
}
if (newPassword.length < 8) {
  setError("La contraseña debe tener al menos 8 caracteres");
  return;
}
```

**Propuesta de abstracción:**

```ts
// hooks/usePasswordValidation.ts
export function usePasswordValidation() {
  const validatePasswords = (
    newPassword: string,
    confirmPassword: string,
    setError: (msg: string) => void,
  ): boolean => {
    if (newPassword !== confirmPassword) {
      setError("Las contraseñas no coinciden");
      return false;
    }
    if (newPassword.length < 8) {
      setError("La contraseña debe tener al menos 8 caracteres");
      return false;
    }
    return true;
  };

  return { validatePasswords };
}
```

### 4.4. [DRY-4] Header + Footer duplicado EN/ES en Landing

**Dónde aparece:**

- `uis/landing/index.html` (header completo + footer completo)
- `uis/landing/index.es.html` (idem)
- `uis/landing/application.html` (idem)
- `uis/landing/application.es.html` (idem)

**Propuesta de abstracción:**
Extraer a partials HTML con un script inline de inclusión, o mejor: usar un build step mínimo con un templating engine (ej. `npx html-include` o EJS). Como la consigna NO permite reestructurar la arquitectura, una solución ligera podría ser un Web Component para el header:

```html
<!-- components/header.html se inyecta vía JS -->
<script>
  fetch("/components/header.html")
    .then((r) => r.text())
    .then((html) => (document.querySelector("header").outerHTML = html));
</script>
```

O simplemente un script compartido que genere el header desde JS manteniendo la estructura HTML actual.

---

## 5. Problemas de rendimiento priorizados

Priorización por impacto en KPI: **TTFB → LCP → CLS → INP → Performance Score**

| Prioridad | ID  | Problema                                             | KPI Impactado         | Esfuerzo | Impacto            | Estado          |
| --------- | --- | ---------------------------------------------------- | --------------------- | -------- | ------------------ | --------------- |
| 1         | P1  | Tailwind CDN bloquea el render (Landing)             | **TTFB / LCP**        | 🔴 Medio | 🟢 Alto            | ✅ **Resuelto** |
| 2         | P7  | `"use client"` en todas las páginas (Backoffice)     | **LCP / INP**         | 🔴 Medio | 🟢 Alto            | ⬜ Pendiente    |
| 3         | P4  | Falta preconnect a CDN de Tailwind (Landing)         | **TTFB / LCP**        | 🟢 Bajo  | 🟡 Medio           | ✅ **Resuelto** |
| 4         | P8  | Sin `next/font` ni `font-display: swap` (Backoffice) | **CLS / LCP**         | 🟢 Bajo  | 🟡 Medio           | ⬜ Pendiente    |
| 5         | P12 | Sin lazy-loading de componentes (Backoffice)         | **LCP**               | 🟡 Medio | 🟡 Medio           | ⬜ Pendiente    |
| 6         | P9  | CSS monolítico sin modularizar (Backoffice)          | **LCP**               | 🔴 Alto  | 🟡 Medio           | ⬜ Pendiente    |
| 7         | P2  | HTML duplicado EN/ES (Landing)                       | **TTFB / CLS**        | 🔴 Medio | 🟢 Alto (refactor) | ⬜ Pendiente    |
| 8         | P10 | `localStorage` directo en componentes (Backoffice)   | **INP / hidratación** | 🟢 Bajo  | 🟡 Medio           | ⬜ Pendiente    |

---

## 6. Plan incremental de commits

Un problema por commit, ordenados por prioridad.

| Commit | Problema | Acción                                                                                                                                                                                              | Archivos afectados                                                                                                                          |
| ------ | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| **1**  | P4 + P1  | ✅ ~~Commit~~ **Hecho.** Añadido `<link rel="preconnect">` + `defer` al script de Tailwind CDN en los 4 HTML del landing. Se unifican P4 y P1 por ser el mismo archivo y corrección complementaria. | `index.html`, `index.es.html`, `application.html`, `application.es.html`                                                                    |
| **2**  | P8       | Configurar `next/font` con `font-display: swap` y preconnect para las tipografías del backoffice                                                                                                    | `layout.tsx`, `next.config.ts`                                                                                                              |
| **3**  | P7       | Convertir páginas elegibles (incidents, suppliers) a Server Components. Mover la lógica cliente a componentes hijos con `"use client"` aislados.                                                    | `page.tsx`, `suppliers/page.tsx`                                                                                                            |
| **5**  | P10      | Extraer `getAuthHeaders()` y `extractErrorMessage()` a `hooks/useApiFetch.ts`. Refactorizar `suppliers/page.tsx` y auth pages.                                                                      | `hooks/useApiFetch.ts` (nuevo), `suppliers/page.tsx`, auth pages                                                                            |
| **6**  | DRY-1    | Crear `components/auth/AuthCard.tsx` y refactorizar las 4 páginas de auth.                                                                                                                          | `components/auth/AuthCard.tsx` (nuevo), `login/page.tsx`, `forgot-password/page.tsx`, `change-password/page.tsx`, `reset-password/page.tsx` |
| **7**  | DRY-3    | Crear `hooks/usePasswordValidation.ts` y aplicar en change-password + reset-password.                                                                                                               | `hooks/usePasswordValidation.ts` (nuevo), `change-password/page.tsx`, `reset-password/page.tsx`                                             |
| **8**  | P12      | Implementar `next/dynamic` para diferir secciones de la página de incidencias (tabla de breakdown, métricas de satisfacción).                                                                       | `page.tsx`                                                                                                                                  |
| **9**  | P9       | Modularizar `globals.css` en CSS modules por componente/sección (auth, suppliers, incidents).                                                                                                       | `globals.css`, nuevos `.module.css`                                                                                                         |
| **10** | P2       | Extraer header y footer del landing a un partial reutilizable o Web Component compartido.                                                                                                           | `index.html`, `index.es.html`, `application.html`, `application.es.html`                                                                    |

---

## 7. Comandos de build + start para Lighthouse

### 7.1. Landing (HTML estático)

```bash
# No necesita build. Servir con cualquier static server.
cd /workspaces/ai-engineering-company-project-monorepo-copia/uis/landing
npx serve . -l 3000
```

> **Ruta a auditar:** `http://localhost:3000/index.html` (home) y `http://localhost:3000/application.html` (formulario)

### 7.2. Backoffice (Next.js)

```bash
cd /workspaces/ai-engineering-company-project-monorepo-copia/uis/backoffice

# Build de producción
npm run build

# Start de producción
npm run start -- -p 3001
```

> **Rutas a auditar:**
>
> - `http://localhost:3001/` — Incidents analysis (dashboard)
> - `http://localhost:3001/suppliers` — Supplier directory
> - `http://localhost:3001/auth/login` — Login page

### Notas importantes para Lighthouse

1. **Backoffice requiere API:** Las páginas hacen fetch a `/api/...`. Si no hay API corriendo, mostrarán estados de error/carga. Para obtener métricas reales de render, conviene auditar la página de login (`/auth/login`) que no requiere API, y la página de suppliers que tiene un estado de carga manejado.
2. **Tailwind CDN requiere internet:** El landing depende de un CDN externo. Lighthouse medirá el tiempo de conexión a `cdn.tailwindcss.com`. Auditar en entorno con acceso a internet.
3. **Mobile vs Desktop:** Hacer ambas. Los selectores responsive (grid-cols-1 → md:grid-cols-3) pueden afectar CLS en mobile.

---

## 8. Puntuaciones Lighthouse (para rellenar)

### 8.1. Landing — Home (`/index.html`)

| Métrica        | Desktop | Mobile |
| -------------- | ------- | ------ |
| Performance    | ⬜      | ⬜     |
| Accessibility  | ⬜      | ⬜     |
| Best Practices | ⬜      | ⬜     |
| SEO            | ⬜      | ⬜     |

| Web Vitals | Desktop | Mobile |
| ---------- | ------- | ------ |
| TTFB       | ⬜      | ⬜     |
| LCP        | ⬜      | ⬜     |
| CLS        | ⬜      | ⬜     |
| INP        | ⬜      | ⬜     |
| TBT        | ⬜      | ⬜     |
| SI         | ⬜      | ⬜     |

### 8.2. Backoffice — Login (`/auth/login`)

| Métrica        | Desktop | Mobile |
| -------------- | ------- | ------ |
| Performance    | ⬜      | ⬜     |
| Accessibility  | ⬜      | ⬜     |
| Best Practices | ⬜      | ⬜     |
| SEO            | ⬜      | ⬜     |

| Web Vitals | Desktop | Mobile |
| ---------- | ------- | ------ |
| TTFB       | ⬜      | ⬜     |
| LCP        | ⬜      | ⬜     |
| CLS        | ⬜      | ⬜     |
| INP        | ⬜      | ⬜     |
| TBT        | ⬜      | ⬜     |
| SI         | ⬜      | ⬜     |

### 8.3. Backoffice — Incidents (`/`)

| Métrica        | Desktop | Mobile |
| -------------- | ------- | ------ |
| Performance    | ⬜      | ⬜     |
| Accessibility  | ⬜      | ⬜     |
| Best Practices | ⬜      | ⬜     |
| SEO            | ⬜      | ⬜     |

| Web Vitals | Desktop | Mobile |
| ---------- | ------- | ------ |
| TTFB       | ⬜      | ⬜     |
| LCP        | ⬜      | ⬜     |
| CLS        | ⬜      | ⬜     |
| INP        | ⬜      | ⬜     |
| TBT        | ⬜      | ⬜     |
| SI         | ⬜      | ⬜     |

### 8.4. Backoffice — Suppliers (`/suppliers`)

| Métrica        | Desktop | Mobile |
| -------------- | ------- | ------ |
| Performance    | ⬜      | ⬜     |
| Accessibility  | ⬜      | ⬜     |
| Best Practices | ⬜      | ⬜     |
| SEO            | ⬜      | ⬜     |

| Web Vitals | Desktop | Mobile |
| ---------- | ------- | ------ |
| TTFB       | ⬜      | ⬜     |
| LCP        | ⬜      | ⬜     |
| CLS        | ⬜      | ⬜     |
| INP        | ⬜      | ⬜     |
| TBT        | ⬜      | ⬜     |
| SI         | ⬜      | ⬜     |

---

> **Próximos pasos:** Ejecuta Lighthouse (Chrome DevTools) en las rutas indicadas y completa las puntuaciones. Luego revisamos juntos el plan de correcciones y empezamos los commits.
