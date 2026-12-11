from contextlib import asynccontextmanager

from fastapi import FastAPI

from agenta_whatsapp.api.empresas import router as empresas_router
from agenta_whatsapp.api.webhooks import router as webhooks_router
from agenta_whatsapp.config import settings
from agenta_whatsapp.db import SessionLocal, init_db
from agenta_whatsapp.models import Catalogo, Cliente, Empresa


async def _seed() -> None:
    from sqlalchemy import select

    async with SessionLocal() as session:
        existing = await session.execute(select(Empresa).limit(1))
        if existing.scalar_one_or_none() is not None:
            return

        maria = Empresa(
            nombre="Salón de ejemplo",
            wa_phone_number_id="demo",
            adaptador_erp="aliados_movil",
        )
        session.add(maria)
        await session.flush()
        session.add_all(
            [
                Cliente(
                    id_empresa=maria.id_empresa,
                    wa_jid="demo-1@c.us",
                    nombre="Cliente de ejemplo 1",
                    telefono=None,
                ),
                Cliente(
                    id_empresa=maria.id_empresa,
                    wa_jid="demo-2@c.us",
                    nombre="Cliente de ejemplo 2",
                    telefono=None,
                ),
                Catalogo(
                    id_empresa=maria.id_empresa,
                    nombre="Corte de cabello",
                    descripcion="Corte personalizado con lavado y peinado.",
                    precio=50000,
                    categoria="servicios",
                ),
                Catalogo(
                    id_empresa=maria.id_empresa,
                    nombre="Manicura semipermanente",
                    descripcion="Aplicación de esmalte semipermanente con diseño básico.",
                    precio=70000,
                    categoria="servicios",
                ),
                Catalogo(
                    id_empresa=maria.id_empresa,
                    nombre="Hidratación facial",
                    descripcion="Tratamiento hidratante profundo para todo tipo de piel.",
                    precio=90000,
                    categoria="servicios",
                ),
                Catalogo(
                    id_empresa=maria.id_empresa,
                    nombre="horarios",
                    descripcion="Atendemos de lunes a viernes de 8:00 a 18:00 y sábados de 8:00 a 12:00.",
                    es_faq=True,
                ),
                Catalogo(
                    id_empresa=maria.id_empresa,
                    nombre="ubicacion",
                    descripcion="Consultá la ubicación del salón de ejemplo.",
                    es_faq=True,
                ),
            ]
        )
        await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await _seed()
    yield


app = FastAPI(
    title="agenta-whatsapp",
    description="Sistema de gestión de mensajes de WhatsApp para empresas",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(empresas_router)
app.include_router(webhooks_router)


@app.get("/")
async def root() -> dict:
    return {
        "name": "agenta-whatsapp",
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "env": settings.app_env}
