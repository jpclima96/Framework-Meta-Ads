"""Envio de conversões para o Google via GA4 Measurement Protocol.

O GA4 MP é o caminho mais direto para tracking server-side com Google: os
eventos podem ser importados como conversões no Google Ads (via GA4 linkado).
Para Enhanced Conversions diretas no Google Ads via API, veja docs/setup.md —
exige upload de ConversionAdjustment, deixado como evolução futura.

Referência: https://developers.google.com/analytics/devguides/collection/protocol/ga4
"""

from __future__ import annotations

import logging

import httpx

from ads_framework.config import Settings, get_settings
from ads_framework.tracking.schemas import ConversionEvent

logger = logging.getLogger(__name__)

GA4_URL = "https://www.google-analytics.com/mp/collect"
GA4_DEBUG_URL = "https://www.google-analytics.com/debug/mp/collect"


def build_payload(event: ConversionEvent) -> dict:
    """Monta o payload do GA4 Measurement Protocol.

    Usa o gclid (quando disponível) como client_id para ajudar a casar a
    conversão com o clique de anúncio; senão cai no event_id.
    """
    client_id = event.user_data.gclid or event.event_id

    params: dict[str, object] = {}
    if event.value is not None:
        params["value"] = event.value
        params["currency"] = event.currency
    if event.event_source_url:
        params["page_location"] = event.event_source_url

    return {
        "client_id": client_id,
        "events": [
            {
                "name": event.event_name.lower(),
                "params": params,
            }
        ],
    }


def send_event(
    event: ConversionEvent,
    settings: Settings | None = None,
    client: httpx.Client | None = None,
    debug: bool = False,
) -> dict:
    """Envia um evento para o GA4 MP.

    O endpoint de produção responde 204 sem corpo; usamos `debug=True` durante
    a validação para receber a lista de validationMessages.
    """
    settings = settings or get_settings()
    if not settings.ga4_measurement_id or not settings.ga4_api_secret:
        raise ValueError("GA4_MEASUREMENT_ID / GA4_API_SECRET não configurados.")

    url = GA4_DEBUG_URL if debug else GA4_URL
    params = {
        "measurement_id": settings.ga4_measurement_id,
        "api_secret": settings.ga4_api_secret,
    }
    payload = build_payload(event)

    owns_client = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        resp = client.post(url, params=params, json=payload)
        resp.raise_for_status()
        logger.info("GA4 MP: evento %s enviado (status %s)", event.event_id, resp.status_code)
        # Produção retorna 204 sem corpo.
        return resp.json() if resp.content else {"status": resp.status_code}
    finally:
        if owns_client:
            client.close()
