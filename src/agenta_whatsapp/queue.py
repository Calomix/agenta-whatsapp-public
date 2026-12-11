"""Encola trabajos en ARQ."""

from __future__ import annotations

import logging

from arq import create_pool
from arq.connections import RedisSettings

from agenta_whatsapp.config import settings

logger = logging.getLogger(__name__)

_pool = None


async def get_pool():
    global _pool
    if _pool is None:
        _pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    return _pool


async def encolar_procesamiento(id_mensaje: int) -> None:
    pool = await get_pool()
    await pool.enqueue_job("procesar_mensaje", id_mensaje)
    logger.info("Mensaje %s encolado para procesamiento", id_mensaje)
