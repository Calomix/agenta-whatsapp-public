"""Webhook de WhatsApp Cloud API: verificación y recepción de mensajes."""

from __future__ import annotations

import hashlib
import hmac
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agenta_whatsapp.config import settings
from agenta_whatsapp.db import get_session
from agenta_whatsapp.models import Cliente, Conversacion, Empresa, Mensaje
from agenta_whatsapp.queue import encolar_procesamiento
from agenta_whatsapp.schemas import WebhookMessageIn

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/whatsapp", tags=["whatsapp"])


def _verify_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not settings.wa_app_secret:
        logger.warning("WA_APP_SECRET no configurado; se omite verificación de firma")
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(settings.wa_app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature_header)


@router.get("")
async def verificar_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> Response:
    if mode == "subscribe" and token == settings.wa_verify_token and challenge is not None:
        logger.info("Webhook de WhatsApp verificado")
        # Meta exige el challenge como texto plano, sin serializar a JSON
        return Response(content=challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verificación fallida")


@router.post("")
async def recibir_webhook(request: Request, session: AsyncSession = Depends(get_session)) -> dict:
    raw = await request.body()
    firma = request.headers.get("X-Hub-Signature-256")

    if not _verify_signature(raw, firma):
        raise HTTPException(status_code=403, detail="Firma inválida")

    payload = await request.json()

    entrada = WebhookMessageIn.model_validate(payload)
    mensajes_guardados = 0

    for entry in entrada.entry:
        for cambio in entry.changes:
            value = cambio.value
            if value.messages is None:
                continue

            id_empresa = await _resolver_empresa(session, value.metadata.phone_number_id)
            if id_empresa is None:
                logger.warning("Mensaje para phone_number_id desconocido: %s", value.metadata.phone_number_id)
                continue

            for msg in value.messages:
                if msg.type not in (None, "text"):
                    logger.info("Tipo de mensaje no soportado aún: %s", msg.type)
                    continue

                texto = (msg.text.body if msg.text else "") or ""
                id_cliente = await _resolver_cliente(session, id_empresa, msg.from_, value.contacts)
                id_conversacion = await _resolver_conversacion(session, id_empresa, id_cliente)

                nuevo = Mensaje(
                    id_conversacion=id_conversacion,
                    id_empresa=id_empresa,
                    direccion="entrante",
                    rol="usuario",
                    contenido=texto,
                    wa_message_id=msg.id,
                )
                session.add(nuevo)
                await session.flush()
                await encolar_procesamiento(nuevo.id_mensaje)
                mensajes_guardados += 1

            await session.commit()

    return {"recibidos": mensajes_guardados}


async def _resolver_empresa(session: AsyncSession, phone_number_id: str | None) -> int | None:
    if not phone_number_id:
        return None
    result = await session.execute(
        select(Empresa).where(Empresa.wa_phone_number_id == phone_number_id).limit(1)
    )
    empresa = result.scalar_one_or_none()
    return empresa.id_empresa if empresa else None


async def _resolver_cliente(
    session: AsyncSession, id_empresa: int, wa_jid: str | None, contacts: list | None
) -> int:
    if not wa_jid:
        wa_jid = "desconocido"
    result = await session.execute(
        select(Cliente).where(Cliente.id_empresa == id_empresa, Cliente.wa_jid == wa_jid).limit(1)
    )
    cliente = result.scalar_one_or_none()
    if cliente:
        return cliente.id_cliente

    nombre = None
    if contacts:
        for c in contacts:
            if getattr(c, "wa_id", None) == wa_jid or getattr(c, "phone", None) == wa_jid:
                nombre = getattr(c, "profile", None) and getattr(c.profile, "name", None)
                break

    nuevo = Cliente(id_empresa=id_empresa, wa_jid=wa_jid, nombre=nombre)
    session.add(nuevo)
    await session.flush()
    return nuevo.id_cliente


async def _resolver_conversacion(session: AsyncSession, id_empresa: int, id_cliente: int) -> int:
    from datetime import datetime, timedelta, timezone

    desde = datetime.now(timezone.utc) - timedelta(hours=24)
    result = await session.execute(
        select(Conversacion)
        .where(
            Conversacion.id_empresa == id_empresa,
            Conversacion.id_cliente == id_cliente,
            Conversacion.estado == "abierta",
            Conversacion.iniciado_en >= desde,
        )
        .order_by(Conversacion.iniciado_en.desc())
        .limit(1)
    )
    conv = result.scalar_one_or_none()
    if conv:
        return conv.id_conversacion

    nueva = Conversacion(id_empresa=id_empresa, id_cliente=id_cliente, estado="abierta")
    session.add(nueva)
    await session.flush()
    return nueva.id_conversacion
