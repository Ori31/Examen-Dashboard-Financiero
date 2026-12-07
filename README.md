# Unidad III · Examen práctico — Auditoría y corrección de un dashboard financiero

Proyecto corregido correspondiente al examen práctico de **Fundamentos de Arquitectura de Software y Desarrollo Backend** (Unidad III).

---

## 0. Diagnóstico inicial (`TODO EXAMEN 0`)

Antes de modificar el código fuente, ejecuté `pytest` sobre el proyecto base e inspeccioné `app/services.py`, `app/store.py` y `dashboard/app.js`. El resultado inicial fue exactamente **4 pruebas correctas, 8 fallidas y 3 omitidas** (`8 failed, 4 passed, 3 skipped`).

### Síntomas reproducidos, evidencia e hipótesis inicial

1. **Aislamiento entre empresas y cuentas inactivas (`TODO 1`)**
   - **Síntoma:** La sesión `admin-empresa-a` pudo consultar `account-b-private` (de `company-b`, devolviendo saldo `5000.00` / `7500.00`) y `account-a-closed` (cuenta inactiva, devolviendo `300.00`).
   - **Evidencia:** Fallos en `test_foreign_account_is_not_visible` y `test_inactive_account_is_not_available`, y revisión de `get_account_for_session` en `app/services.py`.
   - **Hipótesis inicial:** `get_account_for_session` solo verifica el permiso `accounts.read` y que la cuenta exista en `store`, pero omite validar `account.company_id == session.company_id` y `account.is_active`.

2. **Serie financiera incorrecta (`TODO 2`)**
   - **Síntoma:** Para `account-a-bank` del `2026-11-01` al `2026-11-07`, `openingBalance` resultó `1000.00` en lugar de `1200.00`; el movimiento inactivo `tx-inactive` (`9999.00`) se sumó en el día `2026-11-03`; y los días sin movimientos desaparecieron de `points` (en `account-a-bank`, `account-a-cash` y `account-a-savings`).
   - **Evidencia:** Fallos en `test_series_preserves_financial_invariants`, `test_partial_period_uses_prior_active_transactions`, `test_cash_account_can_close_negative` y `test_savings_account_returns_zero_days`, junto con la inspección de `build_financial_series` en `app/services.py`.
   - **Hipótesis inicial:** `build_financial_series` no acumula movimientos activos anteriores a `from_date` en `opening_balance`, no filtra `transaction.is_active`, e itera únicamente sobre `sorted(by_day)` en lugar de generar cada día calendario desde `from_date` hasta `to_date` inclusive.

3. **Falta de idempotencia en `createTransaction` (`TODO 3`)**
   - **Síntoma:** Enviar dos veces `createTransaction` con la misma llave `exam-key-001` y los mismos datos creó dos movimientos distintos (`tx-100` y `tx-101`). Reutilizar `same-key` con un importe diferente (`25.00` y `26.00`) también insertó una segunda fila en lugar de rechazar el conflicto.
   - **Evidencia:** Fallos en `test_repeating_the_same_key_returns_the_same_transaction` y `test_reusing_a_key_with_different_data_is_rejected`, y lectura de `Store.create_transaction` en `app/store.py`.
   - **Hipótesis inicial:** `Store.create_transaction` ignora `idempotency_key` dentro de `with self._lock` e inserta siempre una fila nueva.

4. **Respuestas asíncronas fuera de orden en el dashboard (`TODO 4`)**
   - **Síntoma:** Al consultar un período con retraso de `1.2 segundos` y acto seguido consultar otro período con `Sin retraso`, la gráfica mostraba brevemente el período nuevo y luego era sobrescrita cuando llegaba la respuesta lenta anterior.
   - **Evidencia:** Revisión de `loadSeries()`, `loadAccounts()` y `graphql()` en `dashboard/app.js`, donde no existe cancelación (`AbortController`) ni control de secuencia antes de renderizar o limpiar el dashboard.
   - **Hipótesis inicial:** El frontend procesa cualquier respuesta resuelta de `fetch("/graphql")` sin cancelar la petición anterior ni descartar respuestas obsoletas.

### Orden de trabajo elegido

1. **TODO 1** (seguridad y aislamiento por empresa) porque protege todas las lecturas y mutaciones.
2. **TODO 2** (invariantes de la serie financiera con `Decimal`) para asegurar consistencia contable.
3. **TODO 3** (idempotencia atómica en `Store.create_transaction`) para garantizar confiabilidad ante reintentos.
4. **TODO 4** (control de concurrencia asíncrona en `dashboard/app.js`) y comprobación en navegador real.
5. **TODO 5** (pruebas propias adicionales en `tests/test_student.py`) y corrida completa de `pytest`.
6. **TODO 6** (documentación final, resultados y decisión arquitectónica en `README.md`).

---

## 1. Ejecución

### Requisitos previos
- **Python 3.10 o superior** (desarrollado y probado con **Python 3.12.3**).
- **Git**.

### Clonar el repositorio

```bash
git clone https://github.com/Ori31/Examen-Dashboard-Financiero.git
cd Examen-Dashboard-Financiero
```

### Crear y activar el ambiente virtual

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell / CMD):**
```powershell
python -m venv .venv
.venv\Scripts\activate
```

### Instalar dependencias

```bash
python -m pip install -r requirements.txt
```

### Variables de ambiente y configuración
No se requieren variables de ambiente, archivos `.env` ni contenedores de base de datos. El proyecto utiliza un almacén determinista en memoria (`app/store.py`) que se inicializa automáticamente al arrancar el servidor y se reinicia antes de cada prueba de `pytest`.

### Iniciar la aplicación

```bash
uvicorn app.main:app --reload
```

> Si el puerto `8000` está ocupado, inicia con `uvicorn app.main:app --reload --port 8001` y sustituye el puerto en las URLs siguientes. Para reiniciar los movimientos creados desde el dashboard, detén y vuelve a iniciar `uvicorn`.

### URLs disponibles
- **Dashboard financiero:** `http://127.0.0.1:8000`
- **GraphiQL:** `http://127.0.0.1:8000/graphql` (los ejemplos están en `operaciones.graphql`)
- **Health check:** `http://127.0.0.1:8000/health`

En GraphiQL, agrega el siguiente encabezado HTTP en el panel **Headers**:

```json
{ "Authorization": "Bearer admin-empresa-a" }
```

### Sesiones / tokens de demostración disponibles

| Token (`Bearer ...`) | Usuario | Empresa | Permisos |
| :--- | :--- | :--- | :--- |
| `admin-empresa-a` | Ana Administradora | `company-a` | `accounts.read`, `transactions.read`, `transactions.write` |
| `consulta-empresa-a` | Carlos Consulta | `company-a` | `accounts.read`, `transactions.read` |
| `admin-empresa-b` | Beatriz Administradora | `company-b` | `accounts.read`, `transactions.read`, `transactions.write` |
| `sin-lectura-empresa-a` | Samuel Sin Permiso | `company-a` | *(ninguno)* |

### Ejecutar las pruebas

```bash
pytest
```

**Resultado esperado al terminar el examen:** `15 passed` (0 fallidas, 0 omitidas). Un aviso `StarletteDeprecationWarning` sobre `httpx` no cuenta como falla.

---

## 2. Diagnóstico y decisiones por TODO

### TODO EXAMEN 1 — Aislamiento entre empresas (`app/services.py`)
- **Síntoma y causa encontrada:** `get_account_for_session` únicamente comprobaba `account is None`, permitiendo consultar o modificar cuentas inactivas (`account-a-closed`) y cuentas de otra empresa (`account-b-private`).
- **Solución seleccionada:** Validación unificada en `get_account_for_session` comprobando existencia, `account.is_active` y `account.company_id == session.company_id`. Ante cualquiera de estos fallos se lanza exactamente `ValidationError("Cuenta no disponible")`, protegiendo tanto `build_financial_series` (lecturas) como `create_transaction` (mutaciones) sin filtrar nombre, saldo, empresa ni identificador.
- **Alternativa descartada y motivo:** Se descartó devolver mensajes diferenciados como `"La cuenta está inactiva"` o `"La cuenta pertenece a otra empresa"` porque filtrarían información sobre la existencia y el estado de recursos ajenos (enumeración entre tenants). También se descartó duplicar la validación dentro de cada resolver de GraphQL para mantener una única regla de negocio en la capa de servicios.
- **Evidencia / prueba:** `test_foreign_account_is_not_visible`, `test_inactive_account_is_not_available`, `test_company_owner_can_read_its_account` y la prueba propia `test_cross_company_mutation_and_token_without_permissions_are_blocked`.

### TODO EXAMEN 2 — Serie financiera correcta (`app/services.py`)
- **Síntoma y causa encontrada:** `build_financial_series` tenía tres defectos: ignoraba movimientos activos anteriores a `from_date`, incluía movimientos con `is_active=False` y solo iteraba `sorted(by_day)`, omitiendo los días sin actividad.
- **Solución seleccionada:** Filtrar primero `if not transaction.is_active: continue`; acumular en `opening_balance` el efecto neto (`+amount` para `INCOME`, `-amount` para `EXPENSE`) de todo movimiento activo con `transaction_date < from_date`; agrupar por fecha los movimientos activos en `[from_date, to_date]`; e iterar día a día con `timedelta(days=1)` desde `from_date` hasta `to_date` inclusive, manteniendo todos los cálculos con `Decimal` y rellenando días vacíos con `Decimal("0.00")`.
- **Alternativa descartada y motivo:** Se descartó convertir montos a `float` para simplificar sumas porque introduce errores binarios de redondeo incompatibles con reglas contables. También se descartó rellenar huecos de fechas en el frontend (`dashboard/app.js`) porque rompería la invariante del contrato GraphQL para cualquier consumidor de la API.
- **Evidencia / prueba:** `test_series_preserves_financial_invariants`, `test_partial_period_uses_prior_active_transactions`, `test_cash_account_can_close_negative`, `test_savings_account_returns_zero_days` y la prueba propia `test_single_day_period_aggregates_multiple_transactions_and_ignores_future_dates`.

### TODO EXAMEN 3 — Idempotencia (`app/store.py` y `app/services.py`)
- **Síntoma y causa encontrada:** `Store.create_transaction` no consultaba si la `idempotency_key` ya existía, creando registros duplicados en reintentos y permitiendo reutilizar la misma llave con importes distintos.
- **Solución seleccionada:** Dentro del mismo bloque `with self._lock` de `Store.create_transaction`, normalizar la llave (`strip()`), buscar si ya existe una transacción con esa llave **dentro de la misma empresa** (`company_id` de la cuenta), y comparar la huella normalizada `(account_id, transaction_date, transaction_type, amount)` usando `Decimal` (por lo que `"40"` y `"40.00"` se consideran equivalentes). Si coincide, se devuelve `replace(existing)` sin insertar una nueva fila; si difiere en cualquier campo, se lanza `ValidationError("La llave de idempotencia ya fue utilizada con otros datos")` importada desde `app.errors`.
- **Alcance de la llave elegido:** Se optó por **llave única por empresa** en lugar de global en todo el almacén. En una arquitectura multi-tenant, las llaves generadas por clientes de Empresa A no deben colisionar ni revelar información a Empresa B si ambas eligen un mismo identificador.
- **Alternativa descartada y motivo:** Se descartó lanzar `ValueError` porque `graphql_error` en `app/schema.py` lo sustituye por `"No fue posible completar la operación"`, ocultando la causa `"otros datos"`. También se descartó validar la llave fuera del `with self._lock` porque dos peticiones concurrentes podrían pasar la verificación simultáneamente e insertar duplicados (condición TOCTOU).
- **Evidencia / prueba:** `test_repeating_the_same_key_returns_the_same_transaction`, `test_reusing_a_key_with_different_data_is_rejected` y la prueba propia `test_normalized_amount_reuses_id_and_distinct_keys_allow_identical_transactions`, además del botón **Ejecutar doble envío** en el dashboard.

### TODO EXAMEN 4 — Respuestas fuera de orden (`dashboard/app.js`)
- **Síntoma y causa encontrada:** `loadSeries()` enviaba `fetch("/graphql")` sin cancelar consultas previas ni comprobar si la respuesta seguía siendo vigente al resolverse, por lo que una consulta con `delayMs=1200` terminaba sobrescribiendo la vista de una consulta posterior con `delayMs=0`.
- **Solución seleccionada:** Estrategia combinada de **`AbortController` + número de secuencia monotónico** (`activeSeriesRequestId` y `activeAccountsRequestId`), conservando intacto el argumento `delayMs`:
  1. Al iniciar una nueva llamada a `loadSeries()`, se invoca `activeSeriesController?.abort()`, se incrementa `activeSeriesRequestId` y se crea un nuevo `AbortController` cuyo `signal` se pasa a `fetch`.
  2. Al cambiar de sesión en `loadAccounts()`, también se aborta cualquier consulta de cuentas o serie en curso y se invalida `activeSeriesRequestId` para evitar que una respuesta tardía de la sesión anterior pinte datos sobre la nueva sesión.
  3. **Qué ocurre con la petición anterior:** El navegador cancela la petición HTTP en vuelo (`AbortError`). En el bloque `catch`, si `error.name === "AbortError"` o `requestId !== activeSeriesRequestId`, el error se ignora silenciosamente: **no se muestra como error ni se llama a `clearDashboard()`**. Incluso si la promesa anterior ya se había resuelto antes del `abort()`, la verificación `if (requestId !== activeSeriesRequestId) return;` impide que sobrescriba el DOM.
- **Alternativa descartada y motivo:** Se descartó deshabilitar los controles durante cada consulta porque degrada la experiencia interactiva cuando el usuario cambia rápidamente de rango de fechas o cuenta. Se descartó usar únicamente `AbortController` sin número de secuencia porque una respuesta que ya cruzó la red y está parseando JSON justo al dispararse la nueva petición aún podría llegar a `renderSeries`.
- **Evidencia / prueba:** Comprobación en navegador real (Chromium) contra `uvicorn app.main:app`:
  - Consulta 1: `2026-11-01` a `2026-11-07` con retraso `1200 ms`.
  - Consulta 2 (inmediata): `2026-11-04` a `2026-11-07` con retraso `0 ms`.
  - Resultado inmediato y tras esperar `1.8 s` (superado el retraso de la primera): la vista permaneció estable en `2026-11-04 — 2026-11-07`, saldo inicial `$1,400.00`, saldo final `$1,450.00`, 4 filas y estado `Actualizado: Banco.` sin errores.

### TODO EXAMEN 5 — Pruebas propias (`tests/test_student.py`)
- **Condiciones adicionales cubiertas:**
  1. `test_single_day_period_aggregates_multiple_transactions_and_ignores_future_dates`: verifica un período inclusivo de un solo día con múltiples ingresos/egresos decimales exactos (`75.50`, `25.25`), exclusión de fechas posteriores a `toDate` (`2026-11-03`) y rechazo de período invertido (`fromDate > toDate`).
  2. `test_cross_company_mutation_and_token_without_permissions_are_blocked`: verifica bloqueo de mutación entre empresas (`admin-empresa-a` sobre `account-b-private`) sin fuga de datos ni inserción, `Permiso insuficiente` para `sin-lectura-empresa-a` y `No autorizado` para token inválido.
  3. `test_normalized_amount_reuses_id_and_distinct_keys_allow_identical_transactions`: verifica equivalencia por `Decimal` (`"40"` vs `"40.00"`) y normalización de tipo (`"income"` vs `"INCOME"`), creación legítima de dos movimientos iguales con llaves distintas, y rechazo con `"otros datos"` al reutilizar la llave cambiando `transactionType`.
- **Alternativa descartada y motivo:** Se descartó copiar pruebas de `tests/test_visible.py` cambiando únicamente las fechas, para garantizar cobertura real de invariantes complementarias.

---

## 3. Resultados

### Resumen de `pytest`

```text
tests/test_student.py ...                                                [ 20%]
tests/test_visible.py ............                                       [100%]
======================== 15 passed, 1 warning in 0.35s =========================
```

- **Pruebas aprobadas:** 15 (12 visibles + 3 propias)
- **Pruebas fallidas:** 0
- **Pruebas omitidas:** 0

### Saldo inicial y final de Banco (`account-a-bank`, `2026-11-01` al `2026-11-07`)

- **Saldo inicial (`openingBalance`):** `1200.00` (saldo base `1000.00` + `tx-prior` activo de `200.00` del `2026-10-31`)
- **Saldo final (`closingBalance`):** `1450.00`

| Fecha | Ingresos | Egresos | Net | Saldo |
| :--- | ---: | ---: | ---: | ---: |
| `2026-11-01` | `300.00` | `0.00` | `300.00` | `1500.00` |
| `2026-11-02` | `0.00` | `100.00` | `-100.00` | `1400.00` |
| `2026-11-03` | `0.00` | `0.00` | `0.00` | `1400.00` |
| `2026-11-04` | `50.00` | `0.00` | `50.00` | `1450.00` |
| `2026-11-05` | `0.00` | `0.00` | `0.00` | `1450.00` |
| `2026-11-06` | `0.00` | `0.00` | `0.00` | `1450.00` |
| `2026-11-07` | `0.00` | `0.00` | `0.00` | `1450.00` |

### Explicación de un día sin movimientos
En días sin movimientos activos —por ejemplo el **`2026-11-03`** (donde el único registro `tx-inactive` de `9999.00` está marcado como `is_active=False` y se excluye) o los días **`2026-11-05` a `2026-11-07`**— la serie incluye explícitamente el punto diario con `totalIncome = "0.00"`, `totalExpense = "0.00"` y `net = "0.00"`, conservando el mismo `balance` acumulado del día anterior (`1400.00` el 3 de noviembre; `1450.00` del 5 al 7). Así la gráfica y la tabla mantienen continuidad diaria sin saltos de fechas.

### Identificadores obtenidos al repetir una llave
Al pulsar **Ejecutar doble envío** en el dashboard (y en las pruebas de idempotencia), enviar dos veces la misma operación con la misma `idempotencyKey` devolvió el mismo identificador sin crear duplicados:

```json
{
  "firstId": "tx-100",
  "secondId": "tx-100",
  "sameId": true
}
```

---

## 4. Decisión arquitectónica

> **Escenario:** *La empresa quiere avisar al navegador cuando una cuenta entre en números rojos, aunque el cálculo se realice en segundo plano. ¿Usarías polling, SSE, WebSocket, una cola, publicación/suscripción o una combinación?*

### Elección recomendada: **Combinación de Cola duradera + Publicación/Suscripción (Pub/Sub) interna + SSE (Server-Sent Events) hacia el navegador**

Una sola tecnología no resuelve bien tanto el procesamiento fiable en segundo plano como la entrega en tiempo real al usuario:
- **Cola duradera** (p. ej. RabbitMQ / SQS / Redis Streams) para desacoplar la escritura del movimiento del recálculo financiero en segundo plano, garantizando reintentos y resistencia a caídas.
- **Pub/Sub interno** (p. ej. Redis Pub/Sub o broker de eventos) para distribuir la alerta hacia la instancia del backend/gateway que mantiene abierta la conexión del usuario autorizado de esa empresa.
- **SSE (`text/event-stream`)** para notificar al navegador porque el flujo de alertas es **unidireccional (servidor → cliente)**, funciona sobre HTTP estándar, atraviesa proxies corporativos con facilidad y soporta reconexión automática con `Last-Event-ID`. Se prefiere sobre **polling** (que añade latencia y carga innecesaria) y sobre **WebSocket** (que aporta complejidad bidireccional innecesaria para notificaciones de solo lectura).

### Flujo propuesto desde el movimiento hasta el navegador
1. El usuario registra un movimiento mediante `createTransaction`. La API persiste el movimiento y, en la misma transacción (patrón **Transactional Outbox**), guarda un evento `TransactionRecorded` con `eventId`, `companyId`, `accountId` y `transactionId`.
2. Un publicador envía el evento a una **cola duradera** (`balance-recalc-queue`).
3. Un **worker en segundo plano** consume el mensaje, recalcula el saldo de la cuenta con `Decimal` y evalúa la transición de estado (`saldoAnterior >= 0` y `saldoNuevo < 0`).
4. Si la cuenta entra en números rojos, el worker persiste una **alerta duradera** en base de datos (estado `unread`, `alertId`, `companyId`, `accountId`, `balance`, `createdAt`) y publica un evento `AccountOverdrawn` en el canal **Pub/Sub** de esa empresa (`alerts:company:<companyId>`).
5. La instancia del servidor web suscrita al canal recibe el evento, verifica que las sesiones conectadas pertenezcan al mismo `companyId` y tengan `accounts.read`, y envía el evento por **SSE** al navegador (incluyendo `id: <alertId>`), donde el cliente muestra el aviso.

### Diferencia entre comunicación interna y transporte al navegador
- **Comunicación interna (Cola + Pub/Sub):** Se orienta a **durabilidad, desacoplamiento, balanceo de carga y reintentos** entre servicios backend (API → Worker → Instancias web). Un mensaje no se pierde si el worker se reinicia.
- **Transporte al navegador (SSE):** Se orienta a **entrega efímera de baja latencia, control de sesión/permisos y compatibilidad con HTTP/firewall** hacia clientes intermitentes (pestañas cerradas, cambios de red, múltiples dispositivos).

### Qué ocurre si el consumidor está desconectado
- **Si el worker en segundo plano cae o está desconectado:** El mensaje permanece en la **cola duradera** hasta que el worker vuelva a estar disponible (o pase a una *Dead-Letter Queue* si supera los reintentos). No se pierde ningún cálculo.
- **Si el navegador del usuario está desconectado (pestaña cerrada o caída de red):** El mensaje de Pub/Sub/SSE en tiempo real no se entrega en ese instante, pero como la alerta quedó **persistida en base de datos**, al reconectarse el cliente envía automáticamente el encabezado `Last-Event-ID` en la reconexión SSE (o consulta `GET /alerts?unread=true` al abrir el dashboard) y recupera todas las alertas pendientes generadas durante su desconexión.

### Cómo evitar repetir el efecto de un evento duplicado
En sistemas con entrega *at-least-once*, tanto la cola como la reconexión SSE pueden entregar un mismo evento más de una vez. Para garantizar idempotencia de extremo a extremo:
1. **Identificador determinista e índice único en BD:** Cada alerta se guarda con una llave única idempotente (por ejemplo, `(company_id, account_id, triggering_transaction_id)` o `event_id` en una tabla `processed_events`) dentro de la misma transacción de base de datos. Si el worker reprocesa el mismo evento, el `INSERT ... ON CONFLICT DO NOTHING` evita crear una segunda alerta y detiene la republicación.
2. **Control de transición de estado:** Solo se emite la alerta cuando la cuenta transita de saldo no negativo a negativo (o se registra el último `transaction_id` notificado), evitando avisos repetidos por el mismo sobregiro.
3. **Deduplicación en el navegador:** El frontend conserva un conjunto (`Set`) con los `alertId` ya mostrados en la sesión, descartando cualquier reenvío repetido tras una reconexión SSE.

---

## 5. Uso responsable de IA

- **En qué tareas utilicé IA:** Análisis inicial de síntomas frente a los fallos de `pytest`, revisión de casos borde en `app/services.py` y `app/store.py`, estructuración de la estrategia `AbortController` + secuencia en `dashboard/app.js`, diseño de casos adicionales en `tests/test_student.py` y organización de la documentación en `README.md`.
- **Qué código o decisiones tuve que revisar y ajustar:**
  - En `dashboard/app.js`, además de proteger `loadSeries()`, verifiqué que cambiar de sesión en `loadAccounts()` también debía abortar e invalidar cualquier consulta de serie pendiente, evitando que una respuesta tardía de `admin-empresa-a` sobrescribiera la vista tras cambiar a `sin-lectura-empresa-a` o `admin-empresa-b`.
  - En `app/store.py`, decidí acotar la unicidad de `idempotency_key` por empresa (`company_id`) dentro del mismo `with self._lock` en lugar de usar un diccionario global, manteniendo el aislamiento entre empresas y comparando el importe como `Decimal` normalizado.
  - En `app/services.py`, agregué la comprobación `amount.is_finite()` para evitar que valores especiales como `"NaN"` o `"Infinity"` produzcan un error genérico en lugar de un `ValidationError`.
- **Cómo comprobé que la solución respetaba las invariantes:**
  - Ejecuté la suite completa con `pytest` verificando las 12 pruebas originales de `tests/test_visible.py` (sin modificarlas) más las 3 pruebas adicionales en `tests/test_student.py`, logrando `15 passed, 0 failed, 0 skipped`.
  - Levanté el servidor real con `uvicorn app.main:app` y verifiqué en Chromium tanto la condición de carrera de `TODO 4` (retraso `1200 ms` seguido de petición rápida `0 ms`) como la idempotencia del botón **Ejecutar doble envío**.
