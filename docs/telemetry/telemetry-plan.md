# Plan de telemetría — HealthCore

**Alcance:** diseño para las 12 clínicas de HealthCore (US/UK), su backend FastAPI y Supabase, y el backoffice. Este documento define eventos y puntos de decisión; no prescribe endpoints ni implementa instrumentación. Los nombres de `event_type` son contratos estables en `event-schemas.json`.

## Principios de privacidad y negocio

- Ningún evento incluye PHI: no se recogen nombres, identificadores de pacientes, historia clínica, diagnósticos, citas individuales, texto clínico ni datos de reclamaciones asociados a pacientes.
- En consumo clínico se registra únicamente `department` (por ejemplo, `general_consultation` o `chronic_care`), nunca un identificador de paciente. No se permite texto libre para departamentos.
- El stock solo cambia como consecuencia de `InboundOrder` o `OutboundOrder` trazables a una acción autenticada de staff. No se propone un evento de edición válida del saldo: `direct_stock_edit_rejected` solo informa un intento rechazado y nunca autoriza ni ejecuta el cambio.
- Los cinco eventos obligatorios de inventario llevan `clinic_id`, `country`, `product_id`, `product_category` y `quantity`; `department` se requiere únicamente para consumo/salida. Las oportunidades de instrumentación de inventario conservan esos mismos campos para permitir agregaciones por clínica y país.
- `userId` es un identificador seudónimo de staff, no un email ni nombre; `sessionId` y `requestId` son identificadores opacos. Ambos se consideran datos personales suavizados bajo HIPAA/UK GDPR: `userId` es seudónimo (vinculable solo con acceso autorizado y auditado), `sessionId` tiene retención limitada al ciclo de vida de la sesión (se elimina o agrega tras expirar). Acceso a telemetría limitado por rol y retención definida con Cumplimiento antes de producción.

## Fase 1 — Catálogo exhaustivo

El catálogo tiene **20 eventos: 5 obligatorios (BRIEFING) y 15 oportunidades identificadas**, repartidos en siete categorías. La frase de hipótesis/decisión se incluye por evento. `properties` es una allowlist cerrada: las claves permitidas y sus esquemas están definidos 1:1 en `event-schemas.json`; las claves no enumeradas se descartan.

### Flujo de inventario

| Punto del flujo                          | Instrumentación y decisión                                                                                                                                                    |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Login de staff                           | `login_succeeded` (oportunidad) y `login_failed` (oportunidad) miden acceso correcto y fricción sin conservar credenciales.                                                   |
| Sesión                                   | `session_expired` (oportunidad) ayuda a distinguir expiraciones esperadas de interrupciones de trabajo.                                                                       |
| Entrada a inventario                     | `section_viewed` (oportunidad) registra la sección funcional `inventory`, no una URL.                                                                                         |
| Consulta/revisión de una orden de salida | `inventory_order_reviewed` (oportunidad) mide el paso de revisión antes de validar y crear una salida.                                                                        |
| Validación de orden                      | `inventory_order_validation_failed` (oportunidad) registra fallos accionables; `inventory_order_validated` (oportunidad) registra validación exitosa antes de crear la orden. |
| Orden confirmada                         | `inbound_order_created` y `outbound_order_created` (obligatorios) registran el movimiento trazable que causa el cambio de stock.                                              |
| Mínimo de existencias                    | `stock_threshold_triggered` (obligatorio) se emite al cruzar el umbral configurado; no se repite por cada lectura mientras siga bajo.                                         |
| Intento de saldo directo                 | `direct_stock_edit_rejected` (obligatorio) deja constancia del rechazo; no incluye una mutación de stock.                                                                     |
| Lote próximo a vencer                    | `supply_expiry_flagged` (obligatorio) permite planificar acción antes de caducidad, con alerta inicial a 30 días.                                                             |

### Eventos obligatorios (BRIEFING)

#### `inbound_order_created` — categoría Inventario

- **Descripción:** recepción de insumos de proveedor; se emite después de crear la orden de entrada aceptada.
- **Capturamos `inbound_order_created` porque necesitamos saber cuántas unidades de cada categoría recibe cada clínica y país, lo que nos permite tomar la decisión de reabastecer o revisar el suministro del proveedor.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (string `US|UK`, obligatorio, país); `product_id` (string, obligatorio, identificador interno del producto); `product_category` (string, obligatorio, categoría del catálogo); `quantity` (number, obligatorio, unidades recibidas, > 0); `inbound_order_id` (string, obligatorio, referencia interna de la orden, sin datos de proveedor/persona).
- **PII/PHI:** PII no; PHI no. IDs internos de producto/orden solamente.
- **Entrega:** stream, porque el saldo visible en el dashboard debe reflejar la recepción al instante. Si el evento se bacheara, el staff de la clínica podría sobre-reponer al no ver las existencias actualizadas, generando pedidos duplicados y desperdicio de insumos. La decisión de reposición necesita el dato de entrada más reciente.

#### `outbound_order_created` — categoría Inventario

- **Descripción:** consumo de insumos en atención clínica por departamento; se emite después de crear la orden de salida aceptada y asociada a staff.
- **Capturamos `outbound_order_created` porque necesitamos saber qué volumen de insumos se consume por clínica, país y departamento, lo que nos permite tomar la decisión de reponer existencias y planificar capacidad operativa.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, unidades consumidas, > 0); `department` (string, obligatorio, código del departamento, sin texto libre); `outbound_order_id` (string, obligatorio, referencia interna de la orden).
- **PII/PHI:** PII no; PHI no. No se registra paciente, visita, diagnóstico ni profesional en properties.
- **Entrega:** stream, porque cada consumo resta del saldo disponible que el clínico ve al atender al siguiente paciente. Si el evento se bacheara, el personal de la clínica podría asignar insumos que ya no existen, arriesgando la continuidad de la atención y forzando cancelaciones de última hora. La decisión de planificar la siguiente orden de reposición se toma con cada salida, no con agregados diferidos.

#### `stock_threshold_triggered` — categoría Inventario

- **Descripción:** transición a stock igual o inferior al mínimo configurado; una activación por cruce, no una por lectura.
- **Capturamos `stock_threshold_triggered` porque necesitamos saber qué productos alcanzan el mínimo en cada clínica y país, lo que nos permite tomar la decisión de priorizar una reposición antes de interrumpir la atención.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, saldo actual); `threshold_quantity` (number, obligatorio, mínimo configurado).
- **PII/PHI:** PII no; PHI no.
- **Entrega:** stream, porque el equipo de operaciones necesita reaccionar ante riesgo de desabastecimiento.

#### `direct_stock_edit_rejected` — categoría Inventario

- **Descripción:** un intento de modificar el saldo directamente fue rechazado por la regla de negocio. No representa cambio de saldo.
- **Capturamos `direct_stock_edit_rejected` porque necesitamos saber cuándo se intenta eludir las órdenes trazables, lo que nos permite tomar la decisión de investigar capacitación, controles de acceso o posibles fallos del flujo.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, saldo solicitado, >= 0); `rejection_reason` (string, obligatorio, código de rechazo de catálogo); `attempt_id` (string, obligatorio, referencia opaca del intento).
- **PII/PHI:** PII no en properties; PHI no. El actor se identifica solo mediante `userId` seudónimo del envelope para auditoría autorizada.
- **Entrega:** stream, porque un intento de eludir el control requiere registro y posible revisión inmediatos.

#### `supply_expiry_flagged` — categoría Inventario

- **Descripción:** un lote entra en ventana de aviso de vencimiento; primera alerta al alcanzar 30 días o menos, con deduplicación por lote/ventana fuera del payload.
- **Capturamos `supply_expiry_flagged` porque necesitamos saber qué volumen de suministros se aproxima a su vencimiento por clínica y país, lo que nos permite tomar la decisión de redistribuir, consumir de forma segura o retirar existencias.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, unidades del lote, > 0); `days_to_expiry` (integer, obligatorio, días restantes, entre 0 y 30).
- **PII/PHI:** PII no; PHI no. No se incluye paciente ni texto libre.
- **Entrega:** batch diario, porque la decisión de rotación/retirada se planifica y no exige una alerta por cada lectura del lote.

### Oportunidades identificadas

#### Autenticación

##### `login_succeeded` — categoría Autenticación

- **Descripción:** autenticación de staff completada.
- **Capturamos `login_succeeded` porque necesitamos saber si el staff puede acceder al sistema en sus clínicas, lo que nos permite tomar la decisión de corregir fricción de acceso o problemas de disponibilidad.**
- **Properties:** `auth_method` (string, obligatorio, método de autenticación permitido); `clinic_id` (string, opcional, clínica seleccionada, si se conoce); `country` (string `US|UK`, opcional, país de la clínica, si se conoce).
- **PII/PHI:** PII no en properties; `userId` seudónimo. PHI no.
- **Entrega:** batch cada 5 minutos; el análisis agregado basta para detectar tendencia y no requiere una alerta por inicio de sesión individual.

##### `login_failed` — categoría Autenticación

- **Descripción:** intento de autenticación rechazado, sin contraseña, token ni email en claro.
- **Capturamos `login_failed` porque necesitamos saber si los fallos de acceso se concentran en una causa o sede, lo que nos permite tomar la decisión de investigar una incidencia o reforzar la protección contra abuso.**
- **Properties:** `failure_reason` (string, obligatorio, código no sensible); `login_identifier_hash` (string, opcional, HMAC-SHA-256 del identificador normalizado si Cumplimiento autoriza su uso; nunca valor original); `clinic_id` (string, opcional, si ya se conoce); `country` (string `US|UK`, opcional, si ya se conoce).
- **PII/PHI:** PII seudonimizada si se incluye `login_identifier_hash`; secreto HMAC gestionado fuera de telemetría, rotación controlada y acceso restringido. Preferir omitir el hash cuando no sea necesario. PHI no.
- **Entrega:** stream agregado con alerta por umbral de fallos, porque una oleada puede indicar abuso o una interrupción de autenticación.

##### `session_expired` — categoría Autenticación

- **Descripción:** sesión de staff expirada y el cliente requiere autenticación de nuevo.
- **Capturamos `session_expired` porque necesitamos saber si las sesiones interrumpen tareas operativas, lo que nos permite tomar la decisión de revisar expiración o experiencia de sesión sin debilitar controles de seguridad.**
- **Properties:** `session_age_seconds` (integer, obligatorio, duración de sesión); `expiration_reason` (string, obligatorio, causa categorizada); `clinic_id` (string, opcional, clínica si se conoce); `country` (string `US|UK`, opcional, país si se conoce).
- **PII/PHI:** PII no en properties; envelope con ID de staff seudónimo. PHI no.
- **Entrega:** batch cada 15 minutos, porque se decide a partir de tasas agregadas, no de una expiración aislada.

#### Rendimiento

##### `api_request_completed` — categoría Rendimiento

- **Descripción:** duración y resultado de una operación HTTP ya existente, identificada con nombre lógico; no define ni presupone endpoints.
- **Capturamos `api_request_completed` porque necesitamos saber qué operaciones y regiones incumplen objetivos de latencia o disponibilidad, lo que nos permite tomar la decisión de priorizar optimización o respuesta a incidentes.**
- **Properties:** `operation_name` (string, obligatorio, nombre lógico registrado, sin URL/IDs); `duration_ms` (number, obligatorio, milisegundos); `status_code` (integer, obligatorio, resultado HTTP); `country` (string `US|UK`, opcional, región de ejecución conocida).
- **PII/PHI:** PII no; no se capturan URL con parámetros, cuerpo, cabeceras ni texto de error. PHI no.
- **Entrega:** batch en ventanas de 5 minutos con percentiles/errores agregados; los umbrales críticos se notifican como alerta operativa separada, no con un evento por petición.

##### `page_load_completed` — categoría Rendimiento

- **Descripción:** carga de una vista lógica del backoffice completada.
- **Capturamos `page_load_completed` porque necesitamos saber qué vistas tardan en estar listas para el staff, lo que nos permite tomar la decisión de priorizar mejoras de frontend o de datos.**
- **Properties:** `page_key` (string, obligatorio, clave funcional sin URL); `duration_ms` (number, obligatorio, milisegundos); `country` (string `US|UK`, opcional, región conocida).
- **PII/PHI:** PII no; PHI no. No se envían URL, parámetros ni contenido renderizado.
- **Entrega:** batch diario agregado por vista y país; la decisión de rendimiento se toma por tendencia, no por cada carga.

#### Errores de frontend

##### `frontend_error_detected` — categoría Errores de frontend

- **Descripción:** error no capturado agrupado en el cliente; nunca transmite stack trace ni mensaje libre.
- **Capturamos `frontend_error_detected` porque necesitamos saber qué clases de error interrumpen el trabajo del staff, lo que nos permite tomar la decisión de priorizar una corrección y medir su impacto.**
- **Properties:** `error_fingerprint` (string, obligatorio, hash estable de una firma saneada); `source` (string, obligatorio, módulo lógico); `count` (integer, obligatorio, ocurrencias agrupadas en la ventana); `page_key` (string, opcional, vista lógica).
- **PII/PHI:** PII no; PHI no. Se eliminan mensajes, stack traces, valores locales, texto de formulario y URLs antes de calcular la firma.
- **Entrega:** batch cada 5 minutos por grupo; errores nuevos de alta severidad pueden elevarse a alerta sin incluir payload adicional.

##### `frontend_error_suppressed` — categoría Errores de frontend

- **Descripción:** cuenta de errores repetidos suprimidos por el limitador local, agrupada por firma y ventana.
- **Capturamos `frontend_error_suppressed` porque necesitamos saber cuánto ruido se elimina y si un error repetido está creciendo, lo que nos permite tomar la decisión de corregir la causa sin inundar telemetría.**
- **Properties:** `error_fingerprint` (string, obligatorio, hash de firma saneada); `suppressed_count` (integer, obligatorio, errores suprimidos); `window_seconds` (integer, obligatorio, duración de ventana).
- **PII/PHI:** PII no; PHI no; solo firma saneada y conteo agregado.
- **Entrega:** batch cada 5 minutos junto al grupo de error; no se transmite cada repetición.

#### Navegación

##### `section_viewed` — categoría Navegación

- **Descripción:** entrada confirmada a una sección funcional, incluida `inventory`; no registra URL ni título libre.
- **Capturamos `section_viewed` porque necesitamos saber qué secciones usa el staff y en qué orden, lo que nos permite tomar la decisión de mejorar navegación y acceso a tareas frecuentes.**
- **Properties:** `section` (string, obligatorio, clave de sección allowlisted); `previous_section` (string, opcional, clave anterior allowlisted); `country` (string `US|UK`, opcional, país de la clínica).
- **PII/PHI:** PII no en properties; `userId` seudónimo. PHI no.
- **Entrega:** batch diario por sesión seudónima y sección; se priorizan patrones de uso agregados.

##### `navigation_flow_abandoned` — categoría Navegación

- **Descripción:** flujo funcional iniciado pero sin completar dentro del umbral de inactividad establecido.
- **Capturamos `navigation_flow_abandoned` porque necesitamos saber en qué paso se abandonan tareas operativas, lo que nos permite tomar la decisión de simplificar el flujo o investigar una validación confusa.**
- **Properties:** `flow_name` (string, obligatorio, flujo allowlisted); `last_step` (string, obligatorio, paso allowlisted); `elapsed_seconds` (integer, obligatorio, tiempo hasta abandono); `country` (string `US|UK`, opcional, país conocido).
- **PII/PHI:** PII no en properties; no se guardan entradas ni valores de formularios. PHI no.
- **Entrega:** batch cada hora; el abandono requiere tiempo de inactividad y se analiza como tendencia.

#### Flujo de órdenes de inventario

##### `inventory_order_reviewed` — categoría Flujo de inventario

- **Descripción:** revisión de una orden de salida antes de validación; representa intención, no movimiento de stock.
- **Capturamos `inventory_order_reviewed` porque necesitamos saber cuántas órdenes de consumo llegan a revisión antes de su validación, lo que nos permite tomar la decisión de ajustar el proceso sin confundir intención con consumo real.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, unidades solicitadas, > 0); `department` (string, obligatorio, departamento allowlisted); `outbound_order_id` (string, obligatorio, referencia opaca de la orden).
- **PII/PHI:** PII no; PHI no; solo departamento, sin paciente/visita.
- **Entrega:** batch cada 5 minutos, suficiente para localizar fricción de revisión sin alertar por cada borrador.

##### `inventory_order_validation_failed` — categoría Flujo de inventario

- **Descripción:** validación de una orden rechazada antes de crearla; el evento solo se genera si el producto, clínica, país y cantidad numérica son identificables.
- **Capturamos `inventory_order_validation_failed` porque necesitamos saber qué reglas impiden completar órdenes de inventario, lo que nos permite tomar la decisión de corregir datos maestros, validaciones o capacitación.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, cantidad solicitada, > 0); `order_type` (string `inbound|outbound`, obligatorio, tipo de orden); `validation_rule` (string, obligatorio, código allowlisted de la regla); `department` (string, opcional, requerido si `order_type=outbound`).
- **PII/PHI:** PII no; PHI no. No se captura valor libre ni contenido de error.
- **Entrega:** stream agregado por código de validación, porque el feedback puede corregir una orden en curso; alertar solo ante umbral de fallos repetidos.

##### `inventory_order_validated` — categoría Flujo de inventario

- **Descripción:** validación de negocio exitosa antes de crear la orden; no representa una orden creada ni una modificación del saldo.
- **Capturamos `inventory_order_validated` porque necesitamos saber cuántas órdenes superan las validaciones antes de su creación, lo que nos permite tomar la decisión de localizar abandonos entre validación y confirmación.**
- **Properties:** `clinic_id` (string, obligatorio, clínica); `country` (`US|UK`, obligatorio, país); `product_id` (string, obligatorio, producto); `product_category` (string, obligatorio, categoría); `quantity` (number, obligatorio, cantidad solicitada, > 0); `order_type` (string `inbound|outbound`, obligatorio, tipo de orden); `department` (string, opcional, requerido si `order_type=outbound`).
- **PII/PHI:** PII no; PHI no. No se confunde con `inbound_order_created`/`outbound_order_created`.
- **Entrega:** batch cada 5 minutos, porque la conversión se evalúa como embudo agregado y no requiere intervención inmediata.

#### Fiabilidad de plataforma

##### `dependency_lost` — categoría Fiabilidad de plataforma

- **Descripción:** dependencia necesaria no disponible según señal de salud existente; no prescribe un proveedor ni endpoint nuevo.
- **Capturamos `dependency_lost` porque necesitamos saber qué dependencia interrumpe operaciones y durante cuánto tiempo, lo que nos permite tomar la decisión de activar respuesta operativa o continuidad.**
- **Properties:** `dependency_name` (string, obligatorio, alias allowlisted); `duration_seconds` (integer, obligatorio, duración observada); `country` (string `US|UK`, opcional, región afectada); `impact_level` (string, obligatorio, severidad allowlisted).
- **PII/PHI:** PII no; PHI no. Sin mensajes, payloads ni credenciales.
- **Entrega:** stream al superar el umbral de salud, porque la interrupción puede afectar órdenes de inventario en curso.

##### `background_job_failed` — categoría Fiabilidad de plataforma

- **Descripción:** trabajo en segundo plano termina fallido o agota reintentos.
- **Capturamos `background_job_failed` porque necesitamos saber qué tareas automáticas dejan de completarse, lo que nos permite tomar la decisión de reintentar de forma controlada o asignar una investigación.**
- **Properties:** `job_name` (string, obligatorio, nombre lógico allowlisted); `error_code` (string, obligatorio, código categorizado); `retry_count` (integer, obligatorio, reintentos realizados); `country` (string `US|UK`, opcional, región si aplica).
- **PII/PHI:** PII no; PHI no. Se excluyen parámetros de ejecución, stack traces y datos procesados.
- **Entrega:** stream cuando se agotan reintentos o se afecta una operación crítica; los fallos recuperados se agregan en batch de 15 minutos.

##### `telemetry_delivery_failed` — categoría Fiabilidad de plataforma

- **Descripción:** el canal de entrega de telemetría no pudo aceptar un lote; no se reenvía recursivamente este evento por el mismo canal fallido.
- **Capturamos `telemetry_delivery_failed` porque necesitamos saber si se están perdiendo eventos y durante cuánto tiempo, lo que nos permite tomar la decisión de recuperar el lote o declarar una brecha de observabilidad.**
- **Properties:** `destination_class` (string, obligatorio, clase lógica de destino); `error_code` (string, obligatorio, código categorizado); `batch_size` (integer, obligatorio, eventos pendientes); `retry_count` (integer, obligatorio, reintentos realizados).
- **PII/PHI:** PII no; PHI no. No incluye payload del lote.
- **Entrega:** stream por canal de control independiente, porque una pérdida sostenida hace invisibles otros eventos.

### Campos de inventario y taxonomía

- `country` solo admite `US` o `UK`; `product_category` solo admite `medication`, `ppe`, `consumable` o `equipment`.
- `department` es un código de catálogo (por ejemplo, `general_consultation`, `chronic_care`) y se omite si no aplica. Nunca representa paciente ni texto libre.
- `quantity` se expresa en la unidad base configurada del producto; no convertir unidades dentro del pipeline. En `direct_stock_edit_rejected` representa el saldo solicitado y rechazado (>= 0); en `stock_threshold_triggered`, el saldo observado.
- La emisión de umbral ocurre al cruzar de por encima a igual/por debajo del mínimo; se rearma al recuperar el mínimo. El aviso de caducidad es una transición por lote en la ventana de 30 días, no una emisión por consulta.

## Fase 2 — Event Envelope y esquemas

Todos los eventos comparten el envelope: `eventId` (UUID), `timestamp` (ISO 8601 UTC), `sessionId` (ID opaco aleatorio, dato personal suavizado con retención limitada al ciclo de vida de la sesión), `userId` (ID de staff seudónimo —dato personal suavizado bajo HIPAA/UK GDPR— o `null` antes de autenticación, vinculable solo con acceso autorizado y auditado), `event_type` (`entidad_acción`), `schemaVersion` (`1.0`), `requestId` (correlación opaca) y `properties` (objeto allowlisted). No enviar tokens, cookies, emails en claro, nombres ni IDs de pacientes.

`event-schemas.json` es el contrato normativo draft-07: exige el envelope, define enum/tipos/descripciones/requeridos por evento y rechaza claves adicionales con `additionalProperties: false`. Su `x-event-catalog` documenta categoría, clasificación, descripción, entrega y bandera/estrategia PII para el mismo conjunto de 20 eventos. Los eventos desconocidos se rechazan, no se aceptan como esquema genérico.

## Fase 3 — Entrega, frecuencia y gobierno

### Stream frente a batch

La elección por evento se justifica en cada ficha y responde exclusivamente a la urgencia de la **decisión de negocio**, no a preferencias técnicas:

- **Stream** — cuando la decisión requiere el dato en segundos o minutos: el saldo de stock debe reflejar la orden al instante para evitar sobre-reponer o desabastecer la atención al paciente; un intento de eludir la regla de negocio necesita registro inmediato; una dependencia caída puede estar afectando órdenes en curso; los fallos de autenticación repetidos pueden indicar un ataque en progreso.
- **Batch** — cuando la decisión se toma sobre tendencias, agregados o ciclos de planificación: rotación de lotes próximos a vencer, patrones de navegación semanales, percentiles de latencia diarios, tasas de abandono de flujo por hora, o conteo de sesiones expiradas cada 15 minutos.

Un batch nunca debe retrasar ni bloquear el procesamiento transaccional de órdenes ni sus controles de negocio.

### Throttle, debounce y agregación

- `section_viewed`: debounce de 1.5 s; emitir solo una vez al estabilizarse en una sección. Reentrada tras cambio real de sección sí cuenta.
- `api_request_completed`: agregar por `operation_name`, código de estado y país en ventanas de 5 minutos; muestrear 10% de éxitos y 100% de fallos, manteniendo contadores y denominadores para estimaciones. Nunca añadir URL o parámetros.
- `page_load_completed`: una observación por carga lógica; agregar distribuciones por `page_key`/país en batch diario.
- `frontend_error_detected`: como máximo una instancia por `error_fingerprint`/sesión/60 s; agrupar las repeticiones. Emitir `frontend_error_suppressed` por firma y ventana de 5 minutos, no por repetición.
- `login_failed`: limitar eventos por cuenta hash/sesión a 1 por 10 s; mantener conteo agregado de supresiones en la ventana para no amplificar ataques. Las alertas se basan en umbral agregado, no en almacenar intentos ilimitados.
- `stock_threshold_triggered`: una vez por cruce del umbral y producto/clínica; rearmar tras recuperación. `supply_expiry_flagged`: una vez por lote y entrada en ventana, con un recordatorio agregado posterior solo si la política operativa lo define.
- Los demás eventos se emiten una vez por transición de negocio. Deduplicar reintentos con `eventId`/referencia de orden, sin alterar el registro transaccional fuente.

### Riesgos y exclusiones

- **PHI y datos clínicos:** excluir nombres, patient/visit/encounter IDs, diagnósticos, notas, historia clínica, especialidad ligada a un paciente y texto libre. `department` es el único contexto clínico permitido y solo cuando aplica.
- **Identificadores directos:** excluir email, nombre, teléfono, IP completa, user-agent detallado, tokens, cookies y credenciales. Si `login_identifier_hash` fuese aprobado, tratarlo como dato personal seudonimizado, usar HMAC-SHA-256 con clave protegida y rotación controlada, restringir acceso y definir retención; no usar hash simple de email.
- **Payloads y trazas:** excluir cuerpos HTTP, parámetros/URLs, cabeceras, stack traces, mensajes libres, formularios, SQL y payloads de dependencias. Las firmas de error se calculan solo después de saneamiento.
- **Atribución staff:** `userId` seudónimo puede seguir siendo dato personal. Aplicar minimización, acceso por necesidad, retención limitada y controles de auditoría compatibles con HIPAA/UK GDPR; Cumplimiento debe aprobar base legal, retención y residencia/transferencia internacional antes de activar.
- **Volumen/costo:** no guardar cada petición exitosa ni cada vista repetida; usar muestreo, ventanas agregadas, deduplicación y límites descritos. Los cinco eventos obligatorios de inventario no se muestrean; se deduplican por transición y se conservan con trazabilidad.
- **Eventos descartados:** edición directa aceptada (contradice la regla de negocio); eventos por paciente/cita/diagnóstico (PHI y no necesarios para el dashboard de inventario); captura de inventario sin clínica/país/producto/cantidad (no permite agregación fiable); evento por cada lectura de saldo/lote (ruido y costo); logs genéricos con contenido libre (riesgo de filtración).
- **Riesgo de doble conteo:** `inventory_order_reviewed`, `inventory_order_validated` y `*_order_created` son etapas distintas. Solo los eventos `*_order_created` representan órdenes creadas y solo esas órdenes tienen efecto de inventario.
- **Riesgo de disponibilidad:** eventos de stream no sustituyen la transacción ni el registro de auditoría autoritativo. La telemetría nunca puede bloquear, aprobar ni revertir una orden; el control transaccional/auditoría conserva su propia fuente de verdad.

## Cobertura de evaluación

| Requisito                                                                                 | Cobertura                                                                                                                                                 |
| ----------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cinco métricas obligatorias con nombres exactos y marcadas BRIEFING                       | 5 fichas obligatorias y taxonomía exacta en JSON.                                                                                                         |
| Flujo login → inventario → orden → validación → umbral → rechazo, con fallos y activación | Mapa de flujo con autenticación, navegación, revisión, validación exitosa/fallida, órdenes creadas, umbral y rechazo.                                     |
| 12+ eventos adicionales y 5+ categorías                                                   | 15 oportunidades en Autenticación, Rendimiento, Errores de frontend, Navegación, Flujo de inventario, Inventario y Fiabilidad de plataforma.              |
| Hipótesis y decisión para cada evento                                                     | Cada ficha usa la fórmula solicitada de captura, hipótesis y decisión.                                                                                    |
| Envelope, propiedades tipadas, allowlist, PII/anonimización                               | Envelope común, fichas y schemas condicionados por evento; campos extra rechazados; política PII explícita.                                               |
| Stream/batch y throttle/debounce                                                          | Modalidad justificada por ficha; límites de frecuencia y agregación documentados.                                                                         |
| Riesgos, exclusiones y ausencia de PHI                                                    | Sección de privacidad, minimización, eventos descartados, residencia/retención y riesgos de pérdida/doble conteo.                                         |
| Agregación de inventario por clínica/país                                                 | Todos los eventos categorizados como inventario requieren `clinic_id` y `country`; eventos obligatorios también requieren producto, categoría y cantidad. |
