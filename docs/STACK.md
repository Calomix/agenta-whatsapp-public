# Stack — agenta-whatsapp

Documento técnico de referencia. La especificación completa está en [`SPEC_TECNICA.md`](./SPEC_TECNICA.md).

---

## Stack decidido

| Capa | Decisión | Notas |
|------|----------|-------|
| Backend | Python 3.12 + FastAPI | Async, Pydantic |
| Base de datos | PostgreSQL 16 | Multiempresa, RLS |
| Cola | Redis 7 + ARQ | Mensajes, reintentos, cron |
| LLM | OpenAI `gpt-6-luna` | Vía capa `LLMProvider` (intercambiable) |
| WhatsApp | Meta WhatsApp Cloud API | API oficial |
| Pagos | Bancard, Pagopar | Fase 3 |
| ERP | Adaptadores: Starsoft, Aliados Móvil | Interfaz `ErpAdapter` |
| Desarrollo | Docker Compose en laptop | API + worker + postgres + redis |
| Producción | VPS VMware ESXi 8.0 | Mismo docker-compose |
| Escala futura | Servidor alquilado | Misma imagen Docker |

---

## Modelo de datos (nomenclatura del usuario)

- Tablas: **plural español UPPERCASE** (nunca singular — `CATALOGOS` no `CATALOGO`)
- PK: `ID_SINGULAR` (singular del nombre de tabla) → `EMPRESAS.ID_EMPRESA`, `CONVERSACIONES.ID_CONVERSACION`
- FK: `ID_<tabla>`
- Columnas: español UPPERCASE
- **Toda tabla tiene campo `ACTIVO`** (boolean, default true)
- Código legible para humanos (prioridad del proyecto)

### Tablas actuales

| Tabla | PK | Contenido |
|-------|----|-----------|
| `EMPRESAS` | `ID_EMPRESA` | Empresas cliente (multiempresa) |
| `CLIENTES` | `ID_CLIENTE` | Clientes de WhatsApp por empresa |
| `CONVERSACIONES` | `ID_CONVERSACION` | Conversaciones (abierta/escalada/resuelta/cerrada) |
| `MENSAJES` | `ID_MENSAJE` | Mensajes entrantes/salientes |
| `CATALOGOS` | `ID_CATALOGO` | Productos, servicios y FAQ |

---

## Etapa 1 completada (webhook WhatsApp)

Flujo probado de punta a punta:

```
WhatsApp → POST /webhooks/whatsapp
         → firma HMAC verificada
         → mensaje guardado en MENSAJES (Postgres)  ← persistencia primero
         → encolado en Redis (ARQ)
         → worker procesa (FAQ/catálogo)
         → respuesta guardada + enviada por WhatsApp
```

- `GET /webhooks/whatsapp` — verificación del challenge de Meta
- `POST /webhooks/whatsapp` — recepción con firma `X-Hub-Signature-256`
- Worker `procesar_mensaje` — busca en FAQ/catálogo, responde
- Modo simulado si faltan credenciales (registra en vez de enviar)

Empresa de prueba: **Maria Beauty Salon** (seed con servicios + FAQ).

---

## Credenciales WhatsApp (en `.env`, no subir al repo)

```
WA_PHONE_NUMBER_ID=
WA_VERIFY_TOKEN=
WA_ACCESS_TOKEN=
```

- Test number: +1 (555) 634-9740
- Messaging account ID: 2406478650161795
- **Falta** `WA_APP_SECRET` (Configuración de la app → Básico)
- El access token temporal expira (~24h); para producción hay que generar uno permanente en Business Manager

---

## Entorno de desarrollo

```bash
cd C:\MyStuff\Coding\agenta-whatsapp
docker compose up -d --build   # api + worker + postgres + redis
curl http://localhost:8000/health
```

| Servicio | URL / puerto |
|----------|--------------|
| API | http://localhost:8000 |
| Docs Swagger | http://localhost:8000/docs |
| Postgres | localhost:5432 (agenta/agenta/agenta_whatsapp) |
| Redis | localhost:6379 |

---

## Pendientes inmediatos

1. Probar webhook con WhatsApp real (túnel ngrok/cloudflared + configurar webhook en Meta)
2. Conseguir `WA_APP_SECRET` y token permanente
3. Panel simple de derivación a agente humano (Etapa 1 del alcance)
4. Etapa 2: ERP en lectura (stock/precios) vía `ErpAdapter`

---

## Nice to have (futuro)

- **Servicio de correo propio** (dominio propio tipo `@agenta.com.py` en vez de Gmail).
  Hoy el contacto es `privacidad@example.com`. Conviene hacerlo antes de salir a
  clientes: da más confianza y permite correos transaccionales (confirmaciones de
  pedido, alertas del panel de derivación) desde un remitente propio.
