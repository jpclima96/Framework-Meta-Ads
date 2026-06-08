"""Schemas dos eventos de conversão recebidos pelo endpoint de tracking."""

from __future__ import annotations

import time

from pydantic import BaseModel, Field


class UserData(BaseModel):
    """Dados do usuário usados para matching. PII deve chegar já em texto puro;
    o hashing SHA-256 é feito no servidor antes de enviar às plataformas."""

    email: str | None = None
    phone: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    city: str | None = None
    country: str | None = None
    # Identificadores de clique (não são hasheados).
    fbc: str | None = Field(default=None, description="Cookie _fbc do Meta")
    fbp: str | None = Field(default=None, description="Cookie _fbp do Meta")
    fbclid: str | None = None
    gclid: str | None = None
    client_ip: str | None = None
    user_agent: str | None = None


class ConversionEvent(BaseModel):
    """Evento de conversão a ser enviado server-side."""

    event_name: str = Field(examples=["Purchase", "Lead"])
    event_id: str = Field(
        description="ID único para deduplicar com o Pixel/tag do browser"
    )
    event_time: int = Field(default_factory=lambda: int(time.time()))
    event_source_url: str | None = None
    value: float | None = None
    currency: str = "BRL"
    user_data: UserData = Field(default_factory=UserData)

    # Destinos: por padrão envia para ambos quando configurados.
    send_to_meta: bool = True
    send_to_ga4: bool = True


class DispatchResult(BaseModel):
    """Resultado do envio para cada plataforma."""

    meta: dict | None = None
    ga4: dict | None = None
