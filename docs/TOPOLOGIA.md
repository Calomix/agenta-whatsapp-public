# Topología de datos — agenta-whatsapp

Para entender quién habla con quién, y por dónde viajan los datos.
Pensado para leerlo sin conocimientos previos de redes.

---

## 1. Los protagonistas

| Componente | Qué es | Dónde vive |
|------------|--------|------------|
| **Cliente** | La persona que manda WhatsApp desde el celular (el cliente de tu cliente) | En su celular |
| **WhatsApp (Meta)** | La app de mensajería y la nube de Meta que mueve los mensajes | Internet (Meta) |
| **WhatsApp Cloud API** | La API oficial de Meta para que un programa envíe/reciba WhatsApp | Internet (Meta) |
| **Túnel (cloudflared)** | Puente HTTPS entre Internet y tu laptop. En producción lo reemplaza el VPS | Tu laptop (solo en desarrollo) |
| **API (FastAPI)** | Tu servidor: recibe los webhooks, guarda, encola | Docker, contenedor `api` |
| **PostgreSQL** | La base de datos: todo lo que querés que persista | Docker, contenedor `postgres` |
| **Redis + ARQ** | La cola de trabajo: mensajes esperando ser procesados | Docker, contenedor `redis` |
| **Worker (ARQ)** | El que procesa cada mensaje y arma la respuesta | Docker, contenedor `worker` |
| **LLMProvider** | El modelo de IA que genera respuestas (intercambiable) | Internet (OpenAI) |
| **ErpAdapter** | Consulta de stock/precios/pedidos en el ERP del cliente | Internet (Starsoft, Aliados Móvil) |
| **Pagos** | Cobro por chat | Internet (Bancard, Pagopar) |

---

## 2. Mapa de la topología

```mermaid
flowchart TB
    U["CLIENTE<br/>celular con WhatsApp"]

    subgraph META["Meta"]
        WA["WhatsApp"]
        GRAPH["WhatsApp Cloud API<br/>Graph API"]
    end

    subgraph SISTEMA["Tu sistema"]
        TUN["Túnel HTTPS<br/>cloudflared en dev / VPS en prod"]

        subgraph DOCKER["Docker Compose"]
            API["API FastAPI<br/>recibe webhooks"]
            PG[("PostgreSQL<br/>MENSAJES · CLIENTES<br/>CONVERSACIONES · CATALOGOS")]
            REDIS[("Redis<br/>cola de trabajos")]
            WORKER["Worker ARQ<br/>procesa y responde"]
        end

        LLM["LLMProvider<br/>OpenAI"]
    end

    ERP["ERP del cliente<br/>Starsoft / Aliados Movil"]
    PAGO["Pagos<br/>Bancard / Pagopar"]

    U <--> WA
    WA <--> GRAPH
    GRAPH <--> TUN
    TUN <--> API
    API --> PG
    API --> REDIS
    REDIS --> WORKER
    WORKER <--> PG
    WORKER -.-> LLM
    WORKER -.-> ERP
    WORKER -.-> PAGO
    WORKER <--> GRAPH
```

Las líneas de puntos son las integraciones de la Etapa 2 en adelante.
Las continuas ya están funcionando.

---

## 3. El viaje de un mensaje (paso a paso)

Que el cliente mande **"hola"**:

1. **Cliente → WhatsApp.** El mensaje sale de su celular.
2. **WhatsApp → Cloud API.** Meta lo recibe y, como configuraste el webhook,
   te avisa.
3. **Cloud API → túnel → API.** Meta manda un `POST /webhooks/whatsapp` firmado
   con HMAC. Tu API verifica la firma con `WA_APP_SECRET`.
4. **API → PostgreSQL.** Se guarda la fila en `MENSAJES` (**primero se persiste,
   siempre**). Si se cae todo después de este punto, el mensaje no se pierde.
5. **API → Redis.** Se encola `procesar_mensaje`. La API no se queda esperando:
   responde `200 OK` a Meta al toque.
6. **Worker ← Redis.** El worker toma el trabajo y procesa.
7. **Worker → PostgreSQL.** Busca en FAQ/catálogo (y más adelante consulta al
   LLM, al ERP y a la pasarela de pago).
8. **Worker → PostgreSQL.** Guarda la respuesta como `MENSAJES` con
   `DIRECCION = saliente`.
9. **Worker → Cloud API.** Llama a `send_text` de la Graph API de Meta.
10. **Cloud API → WhatsApp → Cliente.** La respuesta aparece en el celular.

El mismo recorrido se hace con cada mensaje, en ambos sentidos.

---

## 4. Por qué el orden "guardar, después encolar"

Es la regla de oro del sistema:

> **Siempre se persiste en PostgreSQL antes de encolar en Redis.**

Si se cayera Redis o el worker en el medio, el mensaje ya está guardado y puede
re-procesarse. Si hicieras al revés (encolar y después guardar), un corte deja
el trabajo en la cola pero el mensaje perdido: el worker no tendría nada que
procesar.

---

## 5. Dónde quedan los datos

| Dato | Vive en | Se conserva |
|------|---------|-------------|
| Mensajes (texto, hora, dirección) | PostgreSQL | 12 meses (política de privacidad) |
| Número y nombre de perfil del cliente | PostgreSQL (tabla `CLIENTES`) | Mientras exista la conversación |
| Catálogo y FAQ de la empresa | PostgreSQL (`CATALOGOS`) | Hasta que la empresa los borde (`ACTIVO = false`) |
| Cola de trabajos pendientes | Redis | Se borra al procesarse |
| Historial de conversación para la IA | Va y viene a OpenAI al procesar | Según política del proveedor |
| Stock, precios, pedidos | En el ERP del cliente, nunca se copian | El ERP es la fuente de verdad |

---

## 6. El futuro: ERP, pagos y panel humano

Cuando avancen las etapas, el mapa no cambia de forma: solo se agregan
conexiones del worker hacia afuera.

- **Etapa 2 — ERP:** el worker consulta stock/precios vía `ErpAdapter`.
  Los precios y el stock **nunca los inventa el modelo**: siempre salen del ERP.
- **Etapa 3 — cierre de venta:** el worker crea el pedido en el ERP y genera el
  cobro vía Bancard/Pagopar. La confirmación de pago vuelve como webhook.
- **Panel humano:** cuando el bot no sabe, la conversación se marca `escalada`
  y un agente la ve desde un panel aparte. El panel lee la misma base de datos.
