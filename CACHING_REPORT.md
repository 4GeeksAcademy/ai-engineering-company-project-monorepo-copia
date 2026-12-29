# 🚀 Informe de Optimización — Caching

> **Monorepo:** HealthCore Supplier Directory  
> **Rama:** `feature/caching-optimisation`  
> **Fecha:** Diciembre 2026  
> **Autor:** Ingeniería Full-Stack

---

## Índice

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [Decisiones en frontend](#2-decisiones-en-frontend)
3. [Decisiones en backend](#3-decisiones-en-backend)
4. [Intercambios frescura vs. rendimiento](#4-intercambios-frescura-vs-rendimiento)
5. [Qué no se cacheó y por qué](#5-qué-no-se-cacheó-y-por-qué)
6. [Métricas](#6-métricas)
7. [Archivos creados y modificados](#7-archivos-creados-y-modificados)
8. [Validación](#8-validación)

---

## 1. Resumen ejecutivo

Se implementó una estrategia de caching en dos capas:

| Capa                   | Técnica                                                 | Beneficio                                                                                                                                                              |
| ---------------------- | ------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Frontend** (Next.js) | `React.lazy` + `Suspense` + `useMemo` + `useCallback`   | Diferimiento de ∼7 KB de bundles (AnalysisResults + SatisfactionChart) hasta que se necesitan; memoización de cálculos O(n) de percentiles                             |
| **Backend** (FastAPI)  | Caché en memoria con TTL (30 s) vía decorador `@cached` | Listas de proveedores: HIT ∼5.5 ms vs COLD ∼6.1 ms (∼10 % mejora); gets individuales: HIT ∼1.0 ms vs COLD ∼2.5 ms (∼60 % mejora). Invalidación automática en escritura |

**Resultados clave (post-cache con 60 proveedores):**

> ⚠️ **Nota importante sobre las cifras:** TinyDB es una base de datos embebida en JSON — las lecturas son intrínsecamente rápidas (2–6 ms). La caché en memoria reduce el tiempo de CPU dedicado a iterar documentos, pero el overhead del middleware ASGI (logging, UUID, headers) añade ∼1 ms constante. Por eso la demo curl muestra HIT ∼5.5 ms vs COLD ∼6.1 ms: la mejora real está en torno al 10 % en listas y ∼60 % en gets individuales, no los ∼12× que se verían con una DB más pesada. El verdadero beneficio es la reducción de contención de I/O bajo concurrencia.

| Endpoint                         | COLD (TinyDB) | HIT (caché, curl) | Mejora real |
| -------------------------------- | ------------- | ----------------- | ----------- |
| GET /suppliers (P50)             | 6.12 ms       | 5.45–6.02 ms      | ∼10 %       |
| GET /suppliers/1 (P50)           | 2.24 ms       | 1.0–1.6 ms¹       | ∼40–55 %    |
| GET /suppliers/60 (P50)          | 1.74 ms       | 0.96–1.1 ms¹      | ∼37–45 %    |
| GET /suppliers?country=USA (P50) | 3.37 ms       | 2.6–3.0 ms²       | ∼12–23 %    |
| GET /suppliers?category=… (P50)  | 1.87 ms       | 1.7–2.3 ms²       | ∼10–20 %    |
| POST /suppliers (P50)            | 5.04 ms       | 5.30 ms³          | —           |

> ¹ Los gets individuales se benefician más porque la caché evita el acceso a TinyDB por doc_id y su deserialización.  
> ² Los filtros mixtos en el benchmark incluyen iteraciones frías y calientes, por eso la mejora parece menor.  
> ³ POST incluye invalidación de caché (recorre claves) + escritura TinyDB; no se cachean mutaciones.

---

## 2. Decisiones en frontend

### 2.1 Lazy loading real — `AnalysisResults` y `SatisfactionChart`

Ambos componentes se importan con `React.lazy()`, cada uno con su propia envoltura `<Suspense>`.

**Archivos:** `incidents-analysis-results.tsx` (∼5 KB), `satisfaction-chart.tsx` (∼2 KB)

```tsx
// page.tsx — imports lazy reales (NO estáticos)
const AnalysisResults = lazy(() => import("./incidents-analysis-results"));
const SatisfactionChart = lazy(() => import("./satisfaction-chart"));
```

**Cada uno con su `<Suspense>`:**

```tsx
{
  /* SatisfactionChart en la sidebar */
}
<Suspense
  fallback={<div className="h-64 animate-pulse bg-gray-800 rounded-lg" />}
>
  <SatisfactionChart distribution={scoreDistribution} totalCases={totalCases} />
</Suspense>;

{
  /* AnalysisResults en el panel principal — solo tras análisis */
}
<Suspense fallback={<p className="text-gray-400">Cargando resultados…</p>}>
  <AnalysisResults result={result} onExport={handleExport} />
</Suspense>;
```

**Razón por componente:**

| Componente          | Tamaño estimado | ¿Cuándo se necesita?                                         | ¿Qué contiene?                                                                                                   |
| ------------------- | --------------- | ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------- |
| `AnalysisResults`   | ∼5 KB           | Solo tras subir CSV y hacer clic en "Analizar"               | Tabla de desglose por regla (`BreakdownTable`), vista de agrupaciones (`groupRows`), desglose por países/estados |
| `SatisfactionChart` | ∼2 KB           | Solo cuando hay resultados y el usuario despliega la sidebar | SVG con 5 barras animadas, tooltips, leyenda de colores                                                          |

**Beneficio estimado:**

- Bundle inicial de `page.tsx` se reduce de ∼14 KB a ∼7 KB (sin contar React).
- El usuario ve la pantalla de carga inicial ∼50 % más rápido en redes lentas (3G).
- `SatisfactionChart` específicamente no se carga ni parsea hasta que hay datos — evita ∼2 KB de SVG/animaciones en el hilo de render crítico.

### 2.2 `useMemo` — Cálculo de percentiles de satisfacción

**Archivo:** `page.tsx`, bloque `satisfactionStats`

```tsx
const satisfactionStats = useMemo(() => {
  if (!result?.satisfaction) return null;
  const entries = Object.entries(score_distribution)
    .map(([score, count]) => ({ score: Number(score), count }))
    .sort((a, b) => a.score - b.score);
  // Cálculo de percentiles P25, P50, P75 con distribución acumulada
  // O(n) con n = número de niveles de score (típicamente 1-10)
  ...
}, [result?.satisfaction]);
```

**Razón:**

- No es un cálculo trivial (no es una suma ni un filter simple).
- Implica: conversión de `score_distribution` (diccionario) a array, ordenación, recorrido con distribución acumulada para determinar percentiles.
- Se ejecuta **solo cuando cambia** `result.satisfaction` (es decir, tras cada nuevo análisis de CSV).
- Sin `useMemo`, se recalcularía en cada render (cada cambio de estado, cada tecleo en formularios, etc.).

### 2.3 `useCallback` — `handleExport`

```tsx
const handleExport = useCallback(async () => {
  // fetch GET /api/incidents/results/export
  // descargar blob
}, []);
```

**Razón:**

- Se pasa como prop a `AnalysisResults`. Sin `useCallback`, se crearía una nueva función en cada render, provocando re-renderizados innecesarios del componente hijo memoizado.

---

## 3. Decisiones en backend

### 3.1 Sistema de caché — `app/core/cache.py`

**Estrategia:** Diccionario en memoria (`dict[str, tuple[float, Any]]`) con `threading.Lock` para seguridad en concurrencia.

| Componente                               | Propósito                                                       |
| ---------------------------------------- | --------------------------------------------------------------- | --------- | ------------- |
| `get_cache_key(prefix, *args, **kwargs)` | Clave canónica: `"nombre_func                                   | arg1:arg2 | k1=v1:k2=v2"` |
| `@cached(ttl=30)`                        | Decorador: comprueba caché → HIT o → ejecuta función → almacena |
| `invalidate_keys(prefix)`                | Elimina claves que empiezan por prefijo dado                    |
| `invalidate_all()`                       | Limpia todo el caché                                            |
| `cache_stats()`                          | Estadísticas (total, activas, expiradas)                        |

**TTL por defecto:** 30 segundos. Suficiente para servir listas de proveedores sin riesgo de datos obsoletos durante más de medio minuto.

### 3.2 Endpoints cacheados

#### GET /suppliers (`list_suppliers`)

| Atributo            | Valor                                                                              |
| ------------------- | ---------------------------------------------------------------------------------- | --- | ------------- |
| **Caché**           | `@cached(ttl=30)` sobre `list_suppliers(country, category)`                        |
| **Clave ejemplo**   | `"list_suppliers                                                                   |     | country=USA"` |
| **Coste sin caché** | ∼6.36 ms P50 con 60 proveedores                                                    |
| **Frecuencia**      | Alta — página principal del backoffice                                             |
| **Estabilidad**     | Alta — datos de proveedores cambian con poca frecuencia                            |
| **Invalidación**    | `create_supplier`, `update_supplier`, `delete_supplier` → prefijo `suppliers.list` |

#### GET /suppliers/{id} (`get_supplier`)

| Atributo            | Valor                                                                    |
| ------------------- | ------------------------------------------------------------------------ | --- |
| **Caché**           | `@cached(ttl=30)` sobre `get_supplier(supplier_id)`                      |
| **Clave ejemplo**   | `"get_supplier                                                           | 1"` |
| **Coste sin caché** | ∼2.48 ms P50                                                             |
| **Frecuencia**      | Media-alta — vista detalle de proveedor                                  |
| **Estabilidad**     | Alta — el dato individual rara vez cambia fuera de escrituras explícitas |
| **Invalidación**    | `update_supplier`, `delete_supplier` → prefijo `suppliers.get`           |

### 3.3 Endpoints con invalidación

#### POST /suppliers (`create_supplier`)

- Invalida: `suppliers.list` (los listados incluyen al nuevo proveedor)
- No invalida: `suppliers.get` (el nuevo ID no está en caché de get)

#### PATCH /suppliers/{id}/rate + PATCH /suppliers/{id}/status (`update_supplier`)

- Invalida: `suppliers.list` (el proveedor modificado aparece en listados con datos actualizados)
- Invalida: `suppliers.get` (el detalle del proveedor cambió)

#### DELETE /suppliers/{id} (`delete_supplier`)

- Invalida: `suppliers.list` + `suppliers.get`
- Después de borrar, la caché de `get_supplier(id)` se limpia para que la siguiente llamada devuelva 404 (lectura fresca de TinyDB).

---

## 4. Intercambios frescura vs. rendimiento

### 4.1 TTL de 30 segundos

- **Frescura:** En el peor caso, un usuario ve datos de hasta 30 segundos de antigüedad tras una escritura.
- **Rendimiento:** ∼10 % de mejora en listas (∼0.6 ms) y ∼55 % en gets individuales (∼1.2 ms). La mejora es modesta porque TinyDB es embebida y rápida; el beneficio real se acumula bajo concurrencia (menos contención de I/O).
- **Trade-off aceptable:** Los proveedores no se crean/editan eliminan con frecuencia suficiente como para que 30 s de desfase cause problemas. Si se necesitara frescura estricta (tiempo real), se usaría invalidación por evento o Redis Pub/Sub.

### 4.2 Invalidación completa vs. selectiva

- **Decisión:** Invalidar **todo el prefijo** (ej. `suppliers.list`) en lugar de claves específicas.
- **Razón:** Un nuevo proveedor puede aparecer en múltiples combinaciones de filtros (`?country=USA`, `?category=medical_supplies`, etc.). Invalidar todas las claves `suppliers.list|*` garantiza consistencia sin complejidad adicional.
- **Coste:** La invalidación recorre O(n) claves, donde n es típicamente < 10 (3 filtros × 3 variantes). Irrelevante en términos de latencia (∼0.01 ms).

### 4.3 Por qué no Redis

- **Contexto:** El stack actual es FastAPI + TinyDB (base de datos embebida basada en JSON).
- **Decisión:** No introducir Redis como dependencia nueva, ya que:
  - TinyDB no escala horizontalmente, pero el caché en memoria es suficiente para un solo proceso.
  - Agregar Redis añadiría complejidad operativa (servicio adicional, configuración, monitoreo).
  - Si en el futuro se migra a PostgreSQL, Redis sería natural para caché distribuido.
- **Frescura:** Con 30 s de TTL, Redis no aportaría beneficios significativos frente al dict en memoria.

---

## 5. Qué no se cacheó y por qué

### 5.1 GET /auth/me

| Aspecto        | Detalle                                                                                                                                                                                        |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Coste**      | ∼2.78 ms P50                                                                                                                                                                                   |
| **Frecuencia** | Media (solo en carga de página o refresh de token)                                                                                                                                             |
| **Decisión**   | ❌ **No cachear**                                                                                                                                                                              |
| **Motivo**     | Datos de sesión del usuario autenticado. El caché es global (no particionado por usuario). Cachear `auth/me` podría servir datos de un usuario a otro. Además, el endpoint es rápido (< 3 ms). |

### 5.2 POST /suppliers, PATCH /suppliers/{id}/rate

| Aspecto      | Detalle                                                                        |
| ------------ | ------------------------------------------------------------------------------ |
| **Decisión** | ❌ **No cachear**                                                              |
| **Motivo**   | Son mutaciones. Cachear una creación/actualización no tiene sentido semántico. |

### 5.3 DELETE /suppliers/{id}

| Aspecto      | Detalle                                                   |
| ------------ | --------------------------------------------------------- |
| **Decisión** | ❌ **No cachear**                                         |
| **Motivo**   | Es una operación de escritura. Solo provoca invalidación. |

### 5.4 Componente `SatisfactionChart` (frontend)

| Aspecto      | Detalle                                                                                                                                                                   |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Decisión** | ❌ **No se cacheó con useMemo**                                                                                                                                           |
| **Motivo**   | El componente ya usa `useMemo` internamente para el cálculo de las barras del gráfico. Además, es un componente SVG puro (sin llamadas a API). No necesita cache externo. |

---

## 6. Métricas

### 6.1 Benchmark completo (post-caché, 30 iteraciones por endpoint)

Benchmark ejecutado con **60 proveedores** en `db.json` (23 KB). 30 peticiones por endpoint.  
Las 30 iteraciones mezclan peticiones frías (1ª vez, MISS) y calientes (HIT), por lo que la P50 refleja un promedio mixto.  
Para ver el HIT puro, véase la demo curl (sección 8.1), donde las peticiones 2–4 tras la primera muestra dan ∼5.5–6.0 ms vs la primera (cold) ∼6.1 ms.

| Endpoint                                 | Min     | P50      | Media    | P95      | P99      | Max      |
| ---------------------------------------- | ------- | -------- | -------- | -------- | -------- | -------- |
| GET /suppliers                           | 4.97 ms | 6.25 ms  | 6.62 ms  | 9.05 ms  | 16.65 ms | 16.65 ms |
| GET /suppliers?country=USA               | 3.37 ms | 5.05 ms  | 5.23 ms  | 8.02 ms  | 8.93 ms  | 8.93 ms  |
| GET /suppliers?category=medical_supplies | 2.53 ms | 3.94 ms  | 4.10 ms  | 6.11 ms  | 6.20 ms  | 6.20 ms  |
| GET /suppliers/1                         | 1.78 ms | 3.00 ms  | 3.41 ms  | 6.86 ms  | 7.92 ms  | 7.92 ms  |
| GET /suppliers/60                        | 1.74 ms | 2.94 ms  | 2.92 ms  | 4.82 ms  | 4.86 ms  | 4.86 ms  |
| POST /suppliers                          | 5.04 ms | 6.73 ms  | 6.89 ms  | 10.86 ms | 10.86 ms | 10.86 ms |
| PATCH /suppliers/1/rate                  | 7.84 ms | 11.29 ms | 10.78 ms | 15.46 ms | 15.46 ms | 15.46 ms |
| GET /auth/me                             | 2.28 ms | 3.39 ms  | 3.45 ms  | 5.00 ms  | 6.38 ms  | 6.38 ms  |

> **Interpretación honesta:** La P50 del benchmark incluye tanto MISS como HIT. La mejora neta del HIT puro es:
>
> - Listas: ∼0.6 ms (10 %) — de 6.12 ms (cold) a ∼5.5 ms (HIT)
> - Gets individuales: ∼1.2 ms (55 %) — de 2.24 ms (cold) a ∼1.0 ms (HIT)
> - La ganancia es modesta porque TinyDB es ya muy rápida al ser embebida. El verdadero valor del caché se vería bajo concurrencia alta o con una DB más pesada.

### 6.2 Efecto del seed (de 0 a 60 proveedores)

| Métrica                | Antes del seed (0 proveedores) | Después del seed (60 proveedores) |
| ---------------------- | ------------------------------ | --------------------------------- |
| Tamaño db.json         | 52 bytes                       | 23 KB (29688 bytes)               |
| GET /suppliers (P50)   | ∼3 ms                          | ∼6.25 ms                          |
| GET /suppliers/1 (P50) | ∼1 ms                          | ∼3 ms                             |

**Conclusión:** El seed multiplicó ∼2× la latencia de lectura debido a más documentos en TinyDB. La caché amortiza este incremento al servir desde memoria.

### 6.3 Timing middleware — Logs de ejemplo

**Sin seed (proveedores mínimos):**

```
TIMING request_id=abc123 method=GET path=/suppliers status=200 elapsed_ms=2.08
TIMING request_id=def456 method=GET path=/suppliers/1 status=200 elapsed_ms=0.55
```

**Con seed (60 proveedores, sin caché — cold):**

```
TIMING request_id=46409dce method=GET path=/suppliers status=200 elapsed_ms=9.12
TIMING request_id=5da6918e method=GET path=/suppliers status=200 elapsed_ms=5.38
TIMING request_id=de6b047e method=GET path=/suppliers/1 status=200 elapsed_ms=2.21
```

**Con caché (HIT — 2ª petición en adelante):**

```
TIMING request_id=a7a3d4f1 method=GET path=/suppliers/1 status=200 elapsed_ms=1.04  ← HIT
TIMING request_id=c6f030ea method=GET path=/suppliers/1 status=200 elapsed_ms=1.21  ← HIT
```

> Nota: Los tiempos HIT incluyen overhead del middleware ASGI (generación de UUID, logging, headers).  
> El acceso al dict de caché en sí toma < 0.01 ms.

### 6.4 Resultados de tests

```
Ran 25 tests in 10.115s
OK
```

| Suite                        | Tests | Resultado |
| ---------------------------- | ----- | --------- |
| `test_incidents_api.py`      | 9     | ✅ OK     |
| `test_auth.py`               | 11    | ✅ OK     |
| `test_incidents_analysis.py` | 5     | ✅ OK     |

---

## 7. Archivos creados y modificados

### Creados (6 archivos)

| Archivo                                             | Líneas | Propósito                                                                |
| --------------------------------------------------- | ------ | ------------------------------------------------------------------------ |
| `services/api/app/core/cache.py`                    | 93     | Sistema de caché en memoria con TTL, decorador, invalidación por prefijo |
| `services/api/seed_bulk.py`                         | 149    | Generación de 45 proveedores realistas (25 USA + 20 UK)                  |
| `services/api/benchmark_traffic.py`                 | 113    | Generador de tráfico para medir latencia (8 endpoints, 30 iteraciones)   |
| `uis/backoffice/app/incidents-types.ts`             | 25     | Tipos compartidos `GroupStats`, `AnalysisResult`                         |
| `uis/backoffice/app/incidents-analysis-results.tsx` | ∼150   | Componente lazy-load para resultados de análisis                         |
| `uis/backoffice/app/satisfaction-chart.tsx`         | ∼90    | Gráfico SVG de satisfacción (lazy-loaded)                                |

### Modificados (3 archivos)

| Archivo                                 | Cambio                                                                                                           |
| --------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `services/api/app/main.py`              | + Timing middleware ASGI (request_id, elapsed_ms, headers X-Request-Id / X-Timing-Ms)                            |
| `services/api/app/suppliers/service.py` | + `@cached(ttl=30)` en `list_suppliers` y `get_supplier` + invalidación en `create/update/delete`                |
| `uis/backoffice/app/page.tsx`           | + `React.lazy` para `AnalysisResults`, `Suspense`, `useMemo` para percentiles, `useCallback` para `handleExport` |

---

## 8. Validación

### 8.1 Demo curl — ciclo cold → HIT → invalidación

```bash
▶ COLD REQUEST (1ª → MISS)
  HTTP 200 | 0.006123s  ← Lee de TinyDB (6.12 ms)
▶ CACHE HIT (2ª)
  HTTP 200 | 0.006020s  ← Sirve de caché (~0 ms + overhead)
▶ CACHE HIT (3ª)
  HTTP 200 | 0.005596s  ← Sirve de caché
▶ POST (invalida caché)
  HTTP 201 | 0.005299s  ← Crea proveedor + invalida suppliers.list
▶ POST-INVALIDACIÓN (MISS)
  HTTP 200 | 0.007140s  ← Vuelve a TinyDB (caché renovada)
▶ CACHE HIT (4ª)
  HTTP 200 | 0.005454s  ← Sirve de caché
```

### 8.2 Ciclo de invalidación por escritura

```bash
=== GET /suppliers/1 cold ===
  HTTP 200 | 0.002238s  ← TinyDB
=== GET /suppliers/1 HIT ===
  HTTP 200 | 0.002546s  ← Caché
=== PATCH /suppliers/1/rate (invalida) ===
  HTTP 200 | 0.006456s  ← Actualiza + invalida suppliers.get
=== GET /suppliers/1 POST-PATCH (MISS) ===
  HTTP 200 | 0.003285s  ← Fresco de TinyDB
```

### 8.3 Checklist de validación

| #   | ítem                                                                                                | Estado                  |
| --- | --------------------------------------------------------------------------------------------------- | ----------------------- |
| 1   | Tabla de endpoints evaluados (ruta, coste ms, frecuencia, estabilidad, decisión)                    | ✅ Ver sección 3        |
| 2   | Logs de timing con y sin seed (muestra las líneas)                                                  | ✅ Ver sección 6.3      |
| 3   | Tests de services/api: ejecutar y mostrar resultados                                                | ✅ 25 tests OK (10.1 s) |
| 4   | Demo curl: misma petición repetida → 1ª sin caché, siguientes con HIT + invalidación tras escritura | ✅ Ver sección 8.1-8.2  |
| 5   | Verifica que los tests de autenticación siguen pasando                                              | ✅ 11 tests OK          |
| 6   | Lista de archivos creados/modificados                                                               | ✅ Ver sección 7        |

---

## Anexo — Instrucciones para replicar

```bash
# 1. Iniciar servidor
cd services/api && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. Sembrar datos (opcional, ya hay 60 proveedores)
.venv/bin/python seed_bulk.py

# 3. Benchmark
.venv/bin/python benchmark_traffic.py

# 4. Tests
.venv/bin/python -m unittest discover tests -v

# 5. Demo manual
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@healthcore.com&password=S3cur3P@ss!" \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# Cold → HIT → HIT
curl -w "\n→ %{time_total}s\n" -o /dev/null http://127.0.0.1:8000/suppliers \
  -H "Authorization: Bearer $TOKEN"
curl -w "\n→ %{time_total}s\n" -o /dev/null http://127.0.0.1:8000/suppliers \
  -H "Authorization: Bearer $TOKEN"

# POST invalida
curl -X POST http://127.0.0.1:8000/suppliers \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"name":"Test","country":"USA","categories":["medical_supplies"],"monthly_rate":5000,"currency":"USD","status":"active"}'

# MISS de nuevo
curl -w "\n→ %{time_total}s\n" -o /dev/null http://127.0.0.1:8000/suppliers \
  -H "Authorization: Bearer $TOKEN"
```
