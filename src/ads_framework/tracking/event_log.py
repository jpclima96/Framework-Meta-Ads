"""Persistência de eventos de conversão para auditoria/reconciliação.

Grava os eventos enviados (ou simulados em dry-run) na tabela
`raw_server_events`, via a fábrica de warehouse. Isso permite comparar, no dbt,
o que o servidor registrou contra o que as plataformas reportaram.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pandas as pd

from ads_framework.config import Settings, get_settings
from ads_framework.tracking.schemas import ConversionEvent
from ads_framework.warehouse.loader import append_dataframe, load_dataframe

TABLE = "raw_server_events"


def _event_to_row(event: ConversionEvent, status: str) -> dict:
    event_dt = datetime.fromtimestamp(event.event_time, tz=UTC)
    ud = event.user_data
    channel = "google" if ud.gclid else ("meta" if (ud.fbc or ud.fbp) else "unknown")
    return {
        "date": event_dt.date().isoformat(),
        "event_id": event.event_id,
        "event_name": event.event_name,
        "event_time": event.event_time,
        "channel": channel,
        "value": event.value,
        "currency": event.currency,
        "has_gclid": ud.gclid is not None,
        "has_fbc": ud.fbc is not None,
        "status": status,
    }


def log_events(
    events: list[ConversionEvent],
    status: str = "dry_run",
    settings: Settings | None = None,
    replace_window: bool = False,
) -> int:
    """Persiste uma lista de eventos em `raw_server_events`.

    - `replace_window=True` (backfill do demo): apaga a janela [min, max] das
      datas e reinsere — idempotente ao rodar `ads-demo` de novo.
    - `replace_window=False` (endpoint ao vivo): apenas faz append.
    """
    settings = settings or get_settings()
    if not events:
        return 0
    df = pd.DataFrame.from_records([_event_to_row(e, status) for e in events])

    if replace_window:
        start = date.fromisoformat(df["date"].min())
        end = date.fromisoformat(df["date"].max())
        return load_dataframe(df, TABLE, start, end, settings=settings)
    return append_dataframe(df, TABLE, settings=settings)


def log_event(event: ConversionEvent, status: str, settings: Settings | None = None) -> int:
    """Persiste um único evento (append)."""
    return log_events([event], status=status, settings=settings)
