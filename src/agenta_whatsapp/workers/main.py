"""Worker de cola (ARQ): procesa mensajes entrantes y envía respuesta por WhatsApp."""

from __future__ import annotations

import logging

from arq.connections import RedisSettings
from arq.cron import cron
from sqlalchemy import select

from agenta_whatsapp.db import SessionLocal
from agenta_whatsapp.integrations.whatsapp.client import send_text
from agenta_whatsapp.models import Catalogo, Cliente, Conversacion, Empresa, Mensaje

logger = logging.getLogger(__name__)


async def _noop(ctx: dict) -> None:
    return None


def _buscar_en_catalogo(texto: str, items: list[Catalogo]) -> str | None:
    t = texto.lower()

    # FAQ: coincidencia por nombre o por palabras clave del texto en nombre+descripción
    for item in items:
        if not item.es_faq:
            continue
        blob = f"{item.nombre} {item.descripcion or ''}".lower()
        if item.nombre.lower() in t or any(p in blob for p in t.split() if len(p) > 3):
            return item.descripcion or item.nombre

    for item in items:
        if item.es_faq:
            continue
        if item.nombre.lower() in t or (item.sku and item.sku.lower() in t):
            precio = f"Gs. {item.precio:,.0f}".replace(",", ".") if item.precio is not None else "consultar"
            stock = f" ({item.stock:.0f} disponibles)" if item.stock else ""
            return f"Tenemos *{item.nombre}* a {precio}{stock}.\n{item.descripcion or ''}".strip()

    palabras = [p for p in t.split() if len(p) > 3]
    for item in items:
        if item.es_faq:
            continue
        if any(p in item.nombre.lower() or p in (item.descripcion or "").lower() for p in palabras):
            precio = f"Gs. {item.precio:,.0f}".replace(",", ".") if item.precio is not None else "consultar"
            return f"Quizás te interese *{item.nombre}* ({precio}).\n{item.descripcion or ''}".strip()

    return None


async def procesar_mensaje(ctx: dict, id_mensaje: int) -> None:
    """Toma un mensaje entrante ya guardado, genera respuesta y la envía."""
    async with SessionLocal() as session:
        mensaje = await session.get(Mensaje, id_mensaje)
        if mensaje is None or mensaje.direccion != "entrante":
            return

        conversacion = await session.get(Conversacion, mensaje.id_conversacion)
        empresa = await session.get(Empresa, mensaje.id_empresa)
        cliente = await session.get(Cliente, conversacion.id_cliente) if conversacion else None

        ya_respondido = await session.execute(
            select(Mensaje).where(
                Mensaje.id_conversacion == mensaje.id_conversacion,
                Mensaje.direccion == "saliente",
                Mensaje.creado_en > mensaje.creado_en,
            )
        )
        if ya_respondido.scalars().first() is not None:
            return

        items = list(
            (
                await session.execute(
                    select(Catalogo).where(
                        Catalogo.id_empresa == mensaje.id_empresa,
                        Catalogo.activo == True,  # noqa: E712
                    )
                )
            ).scalars().all()
        )

        respuesta = _buscar_en_catalogo(mensaje.contenido, items)
        if respuesta is None:
            nombre_emp = empresa.nombre if empresa else "nuestro equipo"
            respuesta = (
                f"Gracias por escribir a {nombre_emp}. "
                "¿En qué podemos ayudarte? Puedo informarte sobre nuestros servicios y horarios."
            )

        session.add(
            Mensaje(
                id_conversacion=mensaje.id_conversacion,
                id_empresa=mensaje.id_empresa,
                direccion="saliente",
                rol="asistente",
                contenido=respuesta,
            )
        )
        await session.commit()

    if cliente:
        await send_text(
            cliente.wa_jid,
            respuesta,
            phone_number_id=empresa.wa_phone_number_id if empresa else None,
        )


class WorkerSettings:
    functions = [procesar_mensaje, _noop]
    cron_jobs = [cron(_noop, hour=3, minute=0, run_at_startup=False)]
    redis_settings = RedisSettings.from_dsn("redis://redis:6379/0")  # dentro de Docker Compose
