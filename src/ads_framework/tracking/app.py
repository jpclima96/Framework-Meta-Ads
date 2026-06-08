"""API de tracking server-side (FastAPI).

Expõe um endpoint que recebe eventos de conversão do site/app e os repassa,
em paralelo de destinos, para a Meta Conversions API e o GA4 Measurement
Protocol. Falha em um destino não derruba o outro.

Rodar localmente:
    uvicorn ads_framework.tracking.app:app --reload
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request

from ads_framework.config import get_settings
from ads_framework.tracking import event_log, google_conv, meta_capi
from ads_framework.tracking.schemas import ConversionEvent, DispatchResult

logger = logging.getLogger(__name__)

app = FastAPI(title="Ads Framework — Tracking", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/events", response_model=DispatchResult)
def collect_event(event: ConversionEvent, request: Request) -> DispatchResult:
    """Recebe um evento e o despacha para os destinos configurados.

    Enriquecemos user_data com IP e user-agent da requisição quando o cliente
    não os informou (melhora o matching no Meta).
    """
    settings = get_settings()

    if not event.user_data.client_ip and request.client:
        event.user_data.client_ip = request.client.host
    if not event.user_data.user_agent:
        event.user_data.user_agent = request.headers.get("user-agent")

    result = DispatchResult()

    # Modo demo: não chama Meta/GA4, apenas valida e registra o evento localmente.
    if settings.tracking_dry_run:
        event_log.log_event(event, status="dry_run", settings=settings)
        simulated = {"dry_run": True, "event_id": event.event_id, "logged": True}
        if event.send_to_meta:
            result.meta = simulated
        if event.send_to_ga4:
            result.ga4 = simulated
        return result

    if event.send_to_meta:
        try:
            result.meta = meta_capi.send_event(event, settings=settings)
        except Exception as exc:  # noqa: BLE001 — isolar falha por destino
            logger.exception("Falha ao enviar para Meta CAPI")
            result.meta = {"error": str(exc)}

    if event.send_to_ga4:
        try:
            result.ga4 = google_conv.send_event(event, settings=settings)
        except Exception as exc:  # noqa: BLE001 — isolar falha por destino
            logger.exception("Falha ao enviar para GA4")
            result.ga4 = {"error": str(exc)}

    return result
