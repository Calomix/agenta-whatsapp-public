from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agenta_whatsapp.db import Base


class Empresa(Base):
    __tablename__ = "EMPRESAS"

    id_empresa: Mapped[int] = mapped_column("ID_EMPRESA", primary_key=True)
    nombre: Mapped[str] = mapped_column("NOMBRE", String(120))
    wa_phone_number_id: Mapped[str | None] = mapped_column("WA_PHONE_NUMBER_ID", String(64), nullable=True)
    adaptador_erp: Mapped[str] = mapped_column("ADAPTADOR_ERP", String(40), default="aliados_movil")
    activo: Mapped[bool] = mapped_column("ACTIVO", Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column("CREADO_EN", DateTime(timezone=True), server_default=func.now())

    clientes: Mapped[list["Cliente"]] = relationship(back_populates="empresa", cascade="all, delete-orphan")


class Cliente(Base):
    __tablename__ = "CLIENTES"

    id_cliente: Mapped[int] = mapped_column("ID_CLIENTE", primary_key=True)
    id_empresa: Mapped[int] = mapped_column("ID_EMPRESA", ForeignKey("EMPRESAS.ID_EMPRESA", ondelete="CASCADE"))
    wa_jid: Mapped[str] = mapped_column("WA_JID", String(64))
    nombre: Mapped[str | None] = mapped_column("NOMBRE", String(120), nullable=True)
    telefono: Mapped[str | None] = mapped_column("TELEFONO", String(32), nullable=True)
    activo: Mapped[bool] = mapped_column("ACTIVO", Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column("CREADO_EN", DateTime(timezone=True), server_default=func.now())

    empresa: Mapped[Empresa] = relationship(back_populates="clientes")


class Conversacion(Base):
    __tablename__ = "CONVERSACIONES"

    id_conversacion: Mapped[int] = mapped_column("ID_CONVERSACION", primary_key=True)
    id_empresa: Mapped[int] = mapped_column("ID_EMPRESA", ForeignKey("EMPRESAS.ID_EMPRESA", ondelete="CASCADE"))
    id_cliente: Mapped[int] = mapped_column("ID_CLIENTE", ForeignKey("CLIENTES.ID_CLIENTE", ondelete="CASCADE"))
    estado: Mapped[str] = mapped_column("ESTADO", String(20), default="abierta")  # abierta | escalada | resuelta | cerrada
    activo: Mapped[bool] = mapped_column("ACTIVO", Boolean, default=True)
    iniciado_en: Mapped[datetime] = mapped_column("INICIADO_EN", DateTime(timezone=True), server_default=func.now())
    resuelto_en: Mapped[datetime | None] = mapped_column("RESUELTO_EN", DateTime(timezone=True), nullable=True)
    resuelto_por: Mapped[str | None] = mapped_column("RESUELTO_POR", String(20), nullable=True)  # bot | humano

    mensajes: Mapped[list["Mensaje"]] = relationship(back_populates="conversacion", cascade="all, delete-orphan")


class Mensaje(Base):
    __tablename__ = "MENSAJES"

    id_mensaje: Mapped[int] = mapped_column("ID_MENSAJE", primary_key=True)
    id_conversacion: Mapped[int] = mapped_column(
        "ID_CONVERSACION", ForeignKey("CONVERSACIONES.ID_CONVERSACION", ondelete="CASCADE")
    )
    id_empresa: Mapped[int] = mapped_column("ID_EMPRESA", ForeignKey("EMPRESAS.ID_EMPRESA", ondelete="CASCADE"))
    direccion: Mapped[str] = mapped_column("DIRECCION", String(10))  # entrante | saliente
    rol: Mapped[str] = mapped_column("ROL", String(20))  # usuario | asistente | sistema
    contenido: Mapped[str] = mapped_column("CONTENIDO", Text)
    wa_message_id: Mapped[str | None] = mapped_column("WA_MESSAGE_ID", String(64), nullable=True)
    activo: Mapped[bool] = mapped_column("ACTIVO", Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column("CREADO_EN", DateTime(timezone=True), server_default=func.now())

    conversacion: Mapped[Conversacion] = relationship(back_populates="mensajes")


class Catalogo(Base):
    __tablename__ = "CATALOGOS"

    id_catalogo: Mapped[int] = mapped_column("ID_CATALOGO", primary_key=True)
    id_empresa: Mapped[int] = mapped_column("ID_EMPRESA", ForeignKey("EMPRESAS.ID_EMPRESA", ondelete="CASCADE"))
    sku: Mapped[str | None] = mapped_column("SKU", String(40), nullable=True)
    nombre: Mapped[str] = mapped_column("NOMBRE", String(160))
    descripcion: Mapped[str | None] = mapped_column("DESCRIPCION", Text, nullable=True)
    precio: Mapped[float | None] = mapped_column("PRECIO", nullable=True)
    stock: Mapped[float | None] = mapped_column("STOCK", nullable=True)
    categoria: Mapped[str | None] = mapped_column("CATEGORIA", String(80), nullable=True)
    es_faq: Mapped[bool] = mapped_column("ES_FAQ", Boolean, default=False)
    activo: Mapped[bool] = mapped_column("ACTIVO", Boolean, default=True)
