"""Cliente de WhatsApp Cloud API. Con credenciales vacías, solo registra (modo simulado)."""

from __future__ import annotations

import logging

import httpx

from agenta_whatsapp.config import settings

logger = logging.getLogger(__name__)

GRAPH_URL = "https://graph.facebook.com/v21.0"


async def send_text(to_jid: str, body: str, phone_number_id: str | None = None) -> dict:
    """Envía un mensaje de texto. `to_jid` es el número sin @c.us."""
    numero = to_jid.split("@")[0]
    pn_id = phone_number_id or settings.wa_phone_number_id

    if not settings.wa_access_token or not pn_id:
        logger.info("[SIMULADO WhatsApp → %s] %s", numero, body)
        return {"simulado": True, "to": numero, "text": body}

    payload = {
        "messaging_product": "whatsapp",
        "to": numero,
        "type": "text",
        "text": {"body": body},
    }
    headers = {"Authorization": f"Bearer {settings.wa_access_token}"}

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{GRAPH_URL}/{pn_id}/messages", json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()
