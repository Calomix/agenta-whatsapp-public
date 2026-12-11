from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agenta_whatsapp.db import get_session
from agenta_whatsapp.models import Cliente, Empresa
from agenta_whatsapp.schemas import ClienteCreate, ClienteOut, EmpresaCreate, EmpresaOut

router = APIRouter(prefix="/empresas", tags=["empresas"])


@router.get("", response_model=list[EmpresaOut])
async def listar_empresas(session: AsyncSession = Depends(get_session)) -> list[Empresa]:
    result = await session.execute(
        select(Empresa).options(selectinload(Empresa.clientes)).order_by(Empresa.id_empresa)
    )
    return list(result.scalars().all())


@router.post("", response_model=EmpresaOut, status_code=201)
async def crear_empresa(
    payload: EmpresaCreate, session: AsyncSession = Depends(get_session)
) -> Empresa:
    empresa = Empresa(**payload.model_dump())
    session.add(empresa)
    await session.commit()
    await session.refresh(empresa, attribute_names=["clientes"])
    return empresa


@router.get("/{id_empresa}", response_model=EmpresaOut)
async def obtener_empresa(id_empresa: int, session: AsyncSession = Depends(get_session)) -> Empresa:
    result = await session.execute(
        select(Empresa)
        .where(Empresa.id_empresa == id_empresa)
        .options(selectinload(Empresa.clientes))
    )
    empresa = result.scalar_one_or_none()
    if empresa is None:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    return empresa


@router.post("/{id_empresa}/clientes", response_model=ClienteOut, status_code=201)
async def crear_cliente(
    id_empresa: int, payload: ClienteCreate, session: AsyncSession = Depends(get_session)
) -> Cliente:
    empresa = await session.get(Empresa, id_empresa)
    if empresa is None:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    cliente = Cliente(id_empresa=id_empresa, **payload.model_dump())
    session.add(cliente)
    await session.commit()
    await session.refresh(cliente)
    return cliente
