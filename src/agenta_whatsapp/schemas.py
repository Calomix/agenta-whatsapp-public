from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WAMessageText(BaseModel):
    body: str | None = None


class WAMessage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str | None = None
    from_: str | None = Field(default=None, alias="from")
    type: str | None = None
    text: WAMessageText | None = None


class WAContact(BaseModel):
    wa_id: str | None = None
    phone: str | None = None
    profile: dict | None = None


class WAMetadata(BaseModel):
    phone_number_id: str | None = None


class WAValue(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    messaging_product: str | None = None
    metadata: WAMetadata = WAMetadata()
    contacts: list[WAContact] = []
    messages: list[WAMessage] | None = None


class WAChange(BaseModel):
    value: WAValue
    field: str | None = None


class WAEntry(BaseModel):
    id: str | None = None
    changes: list[WAChange] = []


class WebhookMessageIn(BaseModel):
    object: str | None = None
    entry: list[WAEntry] = []


class ClienteOut(BaseModel):
    id_cliente: int
    wa_jid: str
    nombre: str | None
    telefono: str | None

    model_config = {"from_attributes": True}


class EmpresaOut(BaseModel):
    id_empresa: int
    nombre: str
    wa_phone_number_id: str | None
    adaptador_erp: str
    creado_en: datetime
    clientes: list[ClienteOut] = []

    model_config = {"from_attributes": True}


class EmpresaCreate(BaseModel):
    nombre: str
    wa_phone_number_id: str | None = None
    adaptador_erp: str = "aliados_movil"


class ClienteCreate(BaseModel):
    wa_jid: str
    nombre: str | None = None
    telefono: str | None = None
