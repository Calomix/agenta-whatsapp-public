# agenta-whatsapp

Sistema de gestión de mensajes de WhatsApp para empresas: atención automatizada, integración con ERP, cierre de venta por chat y retención de clientes.

Multiempresa · API oficial de WhatsApp · LLM con tool calling hacia el ERP · Pagos (Bancard / Pagopar).

## Documentación

- [`docs/SPEC_TECNICA.md`](docs/SPEC_TECNICA.md) — arquitectura, stack, modelo de datos, seguridad e integraciones.

## Stack

| Capa | Tecnología |
|------|------------|
| Backend | Python 3.12, FastAPI |
| Base de datos | PostgreSQL 16 |
| Cola | Redis + ARQ |
| LLM | OpenAI `gpt-6-luna` (vía `LLMProvider`, intercambiable) |
| WhatsApp | Meta WhatsApp Cloud API |
| ERP | Adaptadores (Starsoft, Aliados Móvil Gestión) |
| Pagos | Bancard, Pagopar |
| Despliegue | Docker Compose en VPS 24/7 |

## Estructura

```
src/agenta_whatsapp/
  main.py            App FastAPI
  config.py          Configuración (env)
  api/               Webhooks y rutas del panel
  core/              LLMProvider, guardrails, prompts
  integrations/      WhatsApp, ERP, pagos
  models/            SQLAlchemy
  schemas/           Pydantic
  services/          Lógica de negocio
  workers/           Tareas de cola
docs/                Alcance y especificación técnica
migrations/          Alembic
tests/
```

Configurá los datos de contacto de ejemplo antes de publicar las páginas de privacidad.

## Estado actual

Repositorio inicializado con la especificación técnica y el esqueleto del proyecto. El desarrollo sigue las etapas del alcance:

1. **MVP** — atención por WhatsApp, catálogo/FAQ, derivación a humano.
2. **ERP en lectura** — stock y precios en tiempo real.
3. **Cierre de venta** — pedidos y pagos.
4. **Retención** — recomendaciones y seguimiento comercial.
5. **Escala** — multiempresa, informes, monitoreo.

## Puesta en marcha (esqueleto)

```bash
cp .env.example .env
# completar credenciales en .env

uv sync                    # instalar dependencias
uv run uvicorn agenta_whatsapp.main:app --reload
```

Con Docker:

```bash
docker compose up -d
```
