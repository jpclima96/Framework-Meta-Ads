"""Envio de conversões para a Meta Conversions API (CAPI).

Faz o hashing SHA-256 dos dados de PII (exigido pelo Meta) e monta o payload
no formato esperado pelo endpoint /events. A deduplicação com o Pixel do
browser acontece via `event_id` + `event_name` iguais nos dois lados.

Referência: https://developers.facebook.com/docs/marketing-api/conversions-api
"""

from __future__ import annotations

import hashlib
import logging

import httpx

from ads_framework.config import Settings, get_settings
from ads_framework.tracking.schemas import ConversionEvent, UserData

logger = logging.getLogger(__name__)

GRAPH_URL = "https://graph.facebook.com/{version}/{pixel_id}/events"

# Campos que precisam de hashing SHA-256 antes do envio.
_HASHED_FIELDS = ("email", "phone", "first_name", "last_name", "city", "country")
# Mapa do nome interno -> chave esperada pela CAPI.
_USER_KEY_MAP = {
    "email": "em",
    "phone": "ph",
    "first_name": "fn",
    "last_name": "ln",
    "city": "ct",
    "country": "country",
}


def _hash(value: str) -> str:
    """Normaliza (lower/trim) e aplica SHA-256, como o Meta exige."""
    normalized = value.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def build_user_data(user: UserData) -> dict:
    """Monta o objeto user_data da CAPI com PII hasheada e IDs de clique crus."""
    data: dict[str, str] = {}
    for field in _HASHED_FIELDS:
        value = getattr(user, field)
        if value:
            data[_USER_KEY_MAP[field]] = _hash(value)

    # Identificadores de clique / device: enviados sem hashing.
    if user.fbc:
        data["fbc"] = user.fbc
    if user.fbp:
        data["fbp"] = user.fbp
    if user.client_ip:
        data["client_ip_address"] = user.client_ip
    if user.user_agent:
        data["client_user_agent"] = user.user_agent
    return data


def build_payload(event: ConversionEvent, settings: Settings) -> dict:
    """Monta o payload completo de um evento para a CAPI."""
    custom_data: dict[str, object] = {}
    if event.value is not None:
        custom_data["value"] = event.value
        custom_data["currency"] = event.currency

    event_data = {
        "event_name": event.event_name,
        "event_time": event.event_time,
        "event_id": event.event_id,
        "action_source": "website",
        "user_data": build_user_data(event.user_data),
        "custom_data": custom_data,
    }
    if event.event_source_url:
        event_data["event_source_url"] = event.event_source_url

    payload: dict[str, object] = {"data": [event_data]}
    if settings.meta_test_event_code:
        payload["test_event_code"] = settings.meta_test_event_code
    return payload


def send_event(
    event: ConversionEvent,
    settings: Settings | None = None,
    client: httpx.Client | None = None,
) -> dict:
    """Envia um evento para a Meta CAPI e retorna a resposta da API."""
    settings = settings or get_settings()
    if not settings.meta_pixel_id or not settings.meta_capi_access_token:
        raise ValueError("META_PIXEL_ID / META_CAPI_ACCESS_TOKEN não configurados.")

    url = GRAPH_URL.format(
        version=settings.meta_api_version, pixel_id=settings.meta_pixel_id
    )
    payload = build_payload(event, settings)
    params = {"access_token": settings.meta_capi_access_token}

    owns_client = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        resp = client.post(url, params=params, json=payload)
        resp.raise_for_status()
        logger.info("Meta CAPI: evento %s enviado", event.event_id)
        return resp.json()
    finally:
        if owns_client:
            client.close()
