# Especificación Técnica — agenta-whatsapp

Sistema de gestión de mensajes de WhatsApp para integrar a empresas existentes que requieran soporte de atención personalizada y automatizada.

Este documento define las decisiones de arquitectura, stack, modelo de datos, seguridad e integraciones.

---

## 1. Resumen ejecutivo del sistema

Un asistente comercial multiempresa que:

1. Atiende clientes por WhatsApp (API oficial de Meta) de forma inmediata y contextual.
2. Consulta stock, precios y catálogo del ERP del cliente mediante **tool calling**.
3. Recomienda productos según historial de compras (ML).
4. Cierra ventas con pedidos y pasarelas de pago (Bancard, Pagopar).
5. Deriva a un agente humano cuando la situación lo requiere.
6. Registra cada conversación, derivación y pedido para métricas.

---

## 2. Decisiones de stack

| Capa | Decisión | Justificación |
|------|----------|---------------|
| Backend | **Python 3.12 + FastAPI** | Ecosistema ML/LLM, async para webhooks, tipado con Pydantic |
| Base de datos | **PostgreSQL 16** | Multiempresa con RLS, JSONB para catálogo y conversaciones |
| Cola / jobs | **Redis + ARQ** (o RQ) | Cola de mensajes, reintentos, trabajos diferidos (seguimiento) |
| LLM conversación | **OpenAI `gpt-6-luna`** vía capa `LLMProvider` | Bajo costo (~US$ 0,10–0,50/mes/empresa), tool calling maduro |
| ML recomendación | scikit-learn / LightGBM (fase 4) | Modelo ligero de recomendación por historial |
| WhatsApp | **Meta WhatsApp Cloud API** | API oficial (requisito del alcance) |
| Pagos | Bancard, Pagopar | Pasarelas del mercado (Paraguay) |
| ERP | Adaptadores: Starsoft, Aliados Móvil Gestión | Interfaz común `ErpAdapter` |
| Panel web | FastAPI + Jinja2 o frontend ligero (fase 1: simple) | Derivación a humano desde panel |
| Hosting MVP | **VPS 24/7** (Docker Compose) | Requisito de disponibilidad continua |
| Observabilidad | Structured logs + healthchecks + Prometheus (fase 5) | Monitoreo desde el inicio con logs |

---

## 3. Arquitectura general

```
                    ┌─────────────────────┐
                    │   WhatsApp Cloud     │
                    │       API (Meta)     │
                    └──────────┬──────────┘
                               │ webhooks (HTTPS)
                               ▼
                    ┌─────────────────────┐
                    │   FastAPI Gateway    │
                    │  /webhooks/whatsapp  │
                    │  /webhooks/payments  │
                    └──────────┬──────────┘
                               │ encola
                               ▼
                    ┌─────────────────────┐
                    │   Redis (cola ARQ)   │
                    └──────────┬──────────┘
                               │ workers
          ┌────────────────────┼────────────────────┐
          ▼                    ▼                    ▼
 ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
 │  Conversation    │  │   Payment        │  │  Follow-up       │
 │  Worker          │  │   Worker         │  │  Worker          │
 │  (LLM + tools)   │  │   (Bancard/      │  │  (retención)     │
 │                  │  │    Pagopar)      │  │                  │
 └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘
          │                     │                     │
          ▼                     ▼                     ▼
 ┌──────────────────────────────────────────────────────────┐
 │                    PostgreSQL                             │
 │  tenants · customers · messages · orders · payments ·     │
 │  conversations · catalog · audit_log                      │
 └──────────────────────────────────────────────────────────┘
          │
          ▼
 ┌─────────────────┐   ┌─────────────────┐
 │  ErpAdapter     │   │  LLMProvider    │
 │  (Starsoft,     │   │  (OpenAI ahora; │
 │   Aliados Móvil)│   │   swap futuro)  │
 └─────────────────┘   └─────────────────┘
```

### Principios

- **Multiempresa desde el día 1**: cada fila pertenece a un `tenant_id`. Aislamiento con PostgreSQL Row Level Security.
- **Nada de precios ni stock inventados**: toda cifra sale del ERP vía tools. El LLM solo redacta.
- **Cola obligatoria**: el webhook responde 200 rápido y encola el trabajo. Si el worker falla, reintenta. No se pierden mensajes.
- **LLM intercambiable**: `LLMProvider` abstracta. Hoy `OpenAIProvider` (`gpt-6-luna`). Mañana DeepSeek, Qwen u otro sin tocar el resto.

---

## 4. Multiempresa (tenancy)

| Concepto | Implementación |
|----------|----------------|
| Unidad de aislamiento | `tenants` (empresa cliente) |
| WhatsApp | Cada tenant tiene su `wa_phone_number_id` y `wa_token` |
| Catálogo | Catálogo local cacheado + fuente de verdad en el ERP |
| Datos | `tenant_id` en todas las tablas de negocio + RLS de PostgreSQL |
| Configuración | Prompts, tono, horarios, derivación: por tenant |

---

## 5. Modelo de datos (entidades principales)

```
tenants
  id, name, wa_phone_number_id, wa_token_ref, erp_adapter, erp_config,
  llm_model, system_prompt, created_at

customers
  id, tenant_id, wa_jid, name, phone, last_sale_at, metadata

conversations
  id, tenant_id, customer_id, status (open|escalated|resolved|closed),
  channel, started_at, resolved_at, resolved_by (bot|human)

messages
  id, conversation_id, tenant_id, direction (in|out),
  role (user|assistant|tool|system), content, wa_message_id,
  tool_calls, created_at

orders
  id, tenant_id, customer_id, conversation_id, status,
  erp_order_id, total, currency, created_at

order_items
  id, order_id, sku, name, qty, unit_price

payments
  id, order_id, tenant_id, provider (bancard|pagopar), status,
  external_id, amount, raw_response, created_at

catalog_items          -- cache local del catálogo
  id, tenant_id, sku, name, description, price, stock, category, raw

escalations            -- derivaciones a humano
  id, conversation_id, tenant_id, reason, assigned_to, created_at

audit_log
  id, tenant_id, actor (bot|human|system), action, payload, created_at
```

---

## 6. Integración WhatsApp (Cloud API)

- **Entrada**: webhook `POST /webhooks/whatsapp` con verificación de firma (HMAC del `X-Hub-Signature-256`) y challenge de Meta (`GET` para suscripción).
- **Salida**: Graph API `POST /{phone_number_id}/messages` con plantillas y mensajes de texto/interactivos.
- **Formato**: mensajes de texto primero; botones e interactivos en fases posteriores si hacen falta.
- **Estado**: `sent` / `delivered` / `read` se registran en `messages` para métricas.

---

## 7. Motor conversacional (LLM + tools)

### 7.1 Capa `LLMProvider`

```python
class LLMProvider(Protocol):
    async def complete(self, messages: list[Message], tools: list[Tool]) -> LLMResponse: ...
```

- Implementación actual: `OpenAIProvider` con `gpt-6-luna`.
- Configurable por tenant o global vía env (`LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`).
- Un `DeepSeekProvider` o `LocalProvider` (vLLM) puede añadirse sin tocar los workers.

### 7.2 Tools (tool calling hacia el ERP)

| Tool | Descripción | Fase |
|------|-------------|------|
| `consultar_stock(sku)` | Disponibilidad real | 2 |
| `consultar_precio(sku)` | Precio desde ERP | 2 |
| `buscar_producto(query)` | Catálogo / similares | 1–2 |
| `crear_pedido(items)` | Pedido en el ERP | 3 |
| `consultar_pedido(id)` | Estado de un pedido | 3 |
| `consultar_historial(customer)` | Compras anteriores | 4 |

El LLM **nunca** inventa cifras: si la tool falla o no hay dato, responde que no puede confirmar y ofrece derivación.

### 7.3 Blindaje del LM (guardrails)

Requisito del alcance. Controles:

1. **Prompt de sistema por tenant**: rol acotado (solo su función), temas ajenos se rechazan con mensaje fijo.
2. **Anti prompt-injection**: el contenido del usuario va delimitado; instrucciones del sistema no se sobreescriben; validación de tool calls (allowlist de tools y argumentos).
3. **Sin cifras inventadas**: precios/stock solo desde tools. Si el modelo genera un número no respaldado por tool, se descarta y se responde con fallback.
4. **Límites de promesa/descuento**: reglas en código (no solo en prompt). El bot no puede prometer descuentos ni plazos fuera de política.
5. **Registro completo**: cada mensaje, tool call y respuesta queda en `messages` + `audit_log`.

---

## 8. Adaptadores de ERP

Interfaz común (para no depender de un ERP particular):

```python
class ErpAdapter(Protocol):
    async def check_stock(self, sku: str) -> StockInfo: ...
    async def get_price(self, sku: str) -> PriceInfo: ...
    async def search_products(self, query: str) -> list[Product]: ...
    async def create_order(self, items: list[OrderItem]) -> OrderResult: ...
    async def get_order(self, order_id: str) -> OrderStatus: ...
    async def get_customer_history(self, customer_ref: str) -> list[Sale]: ...
```

| Adapter | Rol | Fase |
|---------|-----|------|
| `AliadosMovilAdapter` | Entorno de prueba / desarrollo | 1–2 |
| `StarsoftAdapter` | Primer ERP productivo (el más común) | 2 |

Los adapters viven en `src/agenta_whatsapp/integrations/erp/`. Cada uno autentica con sus credenciales (por tenant) y expone la misma interfaz.

---

## 9. Pagos

| Pasarela | Uso | Webhook |
|----------|-----|---------|
| **Bancard** | Cobro en cierre de venta | `POST /webhooks/payments/bancard` |
| **Pagopar** | Alternativa / multi-opción | `POST /webhooks/payments/pagopar` |

Flujo (fase 3):

1. Bot confirma pedido → `crear_pedido` en ERP.
2. Se genera link/cobro en la pasarela.
3. Webhook de confirmación → se actualiza `payments.status` → se notifica al cliente por WhatsApp.
4. Reintentos automáticos si la confirmación no llega (cola).

---

## 10. Disponibilidad y reintentos

- Servicio en VPS con **Docker Compose**: `api`, `worker`, `postgres`, `redis`, `nginx`.
- Webhook responde `200` en < 1 s; el trabajo real va a la cola.
- Reintentos con backoff exponencial (hasta N intentos) para: envío WhatsApp, llamadas al ERP, webhooks de pago.
- Healthcheck `GET /health` para monitoreo externo (UptimeRobot, etc.).
- Backups diarios de PostgreSQL.

---

## 11. Seguridad

- TLS obligatorio (Caddy o nginx + Let's Encrypt).
- Tokens de WhatsApp y pasarelas en variables de entorno / secret manager, nunca en el repo.
- Validación de firmas de webhooks (Meta, Bancard, Pagopar).
- RLS de PostgreSQL por `tenant_id`.
- Roles en el panel: `admin` (plataforma), `agent` (equipo de la empresa cliente).
- Rate limiting en webhooks y API del panel.
- Retención y exportación de `audit_log` / conversaciones (privacidad del cliente).

---

## 12. Métricas e informes

Calculadas desde `conversations`, `messages`, `orders`:

| Métrica | Definición |
|---------|------------|
| % resueltas sin humano | `conversations.resolved_by = 'bot'` / total |
| Conversión a ventas | conversaciones con `orders` creadas / total de conversaciones |
| Derivaciones | total de `escalations` (y tasa sobre conversaciones) |
| Tiempo de primera respuesta | media de latencia del primer mensaje del bot |

Se define desde el inicio **qué cuenta como conversación resuelta**: conversación con `status=resolved` y `resolved_by` seteado, sin escalación humana abierta al final.

---

## 13. Stack de datos para recomendación (fase 4)

- Features: historial de compras del cliente, categorías, frecuencia, precio medio.
- Modelo inicial: filtrado colaborativo simple / LightGBM sobre features de compra.
- Se entrena offline (job periódico) y se sirve vía tool `recomendar_productos`.
- No bloquea el MVP; el diseño de `customers` + `orders` ya guarda lo necesario.

---

## 14. Estructura del repositorio

```
agenta-whatsapp/
├── docs/
│   └── SPEC_TECNICA.md          ← este documento
├── src/agenta_whatsapp/
│   ├── main.py                  ← app FastAPI
│   ├── config.py                ← settings (pydantic-settings)
│   ├── api/                     ← rutas (webhooks, panel)
│   ├── core/                    ← LLMProvider, guardrails, prompts
│   ├── integrations/
│   │   ├── whatsapp/
│   │   ├── erp/                 ← ErpAdapter + Starsoft + Aliados
│   │   └── payments/            ← Bancard, Pagopar
│   ├── models/                  ← SQLAlchemy
│   ├── schemas/                 ← Pydantic
│   ├── services/                ← lógica de negocio
│   └── workers/                 ← tareas de cola
├── migrations/                  ← Alembic
├── tests/
├── pyproject.toml
├── .env.example
├── docker-compose.yml
└── README.md
```

---

## 15. Fases → entregables técnicos

| Fase | Producto | Componentes técnicos |
|------|----------|----------------------|
| **1. MVP** | Atención por WhatsApp con API oficial, catálogo/FAQ, derivación a humano desde panel | Webhook WhatsApp, worker de conversación, LLM con tools mínimas, catálogo/FAQ, panel de derivación, registro de conversaciones |
| **2. ERP lectura** | Stock y precios en tiempo real, recomendación de similares | `ErpAdapter`, tools `consultar_stock` / `consultar_precio` / `buscar_producto`, cache de catálogo |
| **3. Cierre de venta** | Pedidos + pago Bancard/Pagopar + confirmación | `crear_pedido`, integración pasarelas, webhooks de pago, notificación al cliente |
| **4. Retención** | Recomendación por historial + panel de seguimiento | ML de recomendación, panel "última venta / cuándo escribir", campañas manuales desde panel |
| **5. Escala** | Multiempresa, informes, monitoreo, seguridad reforzada | Onboarding de tenants, dashboards de métricas, hardening, backups, alertas |

---

## 16. Costo estimado de LLM (referencia 2026)

Uso moderado por empresa (~300 turnos/mes, 2k tokens entrada + 300 salida):

| Modelo | Costo aprox./mes/empresa |
|--------|--------------------------|
| OpenAI `gpt-6-luna` (elegido) | ~US$ 0,10–0,50 |
| DeepSeek Flash (alternativa) | ~US$ 0,15–0,50 |
| Claude Haiku 5.5 (alternativa) | ~US$ 0,10–0,50 |
| Claude Sonnet 5 (si se necesita más calidad) | ~US$ 2 |

Con mensualidad de Gs. 100.000 (≈ US$ 13–15), el costo de tokens **no condiciona** el modelo de negocio a volúmenes moderados. La capa `LLMProvider` permite migrar si el volumen o la calidad lo piden.

---

## 17. Decisiones abiertas (pendientes)

- [ ] Proveedor de VPS definitivo y tamaño.
- [ ] Cómo llega el catálogo/FAQ de la empresa piloto (CSV, panel, ERP).
- [ ] Si el panel de fase 1 es server-rendered (Jinja) o SPA.
- [ ] Esquema de autenticación del panel (JWT / session).
- [ ] Política concreta de descuentos y plazos que el bot debe respetar.
