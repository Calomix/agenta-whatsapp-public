"""Interfaz común de ERP. Cada implementación (Starsoft, Aliados Móvil) cumple este protocolo."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class StockInfo:
    sku: str
    available: bool
    quantity: float


@dataclass
class PriceInfo:
    sku: str
    price: float
    currency: str


@dataclass
class Product:
    sku: str
    name: str
    price: float
    category: str | None = None


@dataclass
class OrderItem:
    sku: str
    quantity: float
    unit_price: float


@dataclass
class OrderResult:
    order_id: str
    status: str


@dataclass
class Sale:
    order_id: str
    date: str
    items: list[OrderItem]
    total: float


class ErpAdapter(Protocol):
    async def check_stock(self, sku: str) -> StockInfo: ...
    async def get_price(self, sku: str) -> PriceInfo: ...
    async def search_products(self, query: str) -> list[Product]: ...
    async def create_order(self, items: list[OrderItem]) -> OrderResult: ...
    async def get_order(self, order_id: str) -> OrderResult: ...
    async def get_customer_history(self, customer_ref: str) -> list[Sale]: ...
