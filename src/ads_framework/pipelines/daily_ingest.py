"""Pipeline diário de ingestão: Google Ads + Meta Ads -> BigQuery.

Roda os dois conectores para uma janela móvel (últimos N dias, para capturar
ajustes retroativos de conversão) e carrega de forma idempotente nas tabelas
`raw_google_ads` e `raw_meta_ads`.

Uso:
    python -m ads_framework.pipelines.daily_ingest
    python -m ads_framework.pipelines.daily_ingest --start 2026-06-01 --end 2026-06-07
    python -m ads_framework.pipelines.daily_ingest --source google
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta

from ads_framework.config import Settings, get_settings
from ads_framework.connectors import google_ads, meta_ads
from ads_framework.mock import generator as mock_generator
from ads_framework.warehouse.loader import load_dataframe

logger = logging.getLogger(__name__)


def _default_window(settings: Settings) -> tuple[date, date]:
    """Janela padrão: de (hoje - lookback) até ontem."""
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=settings.ingest_lookback_days - 1)
    return start, end


def _fetch(channel: str, start: date, end: date, settings: Settings):
    """Escolhe a fonte (sintética ou API real) conforme settings.data_source."""
    if settings.data_source.lower() == "mock":
        return mock_generator.fetch_insights(start, end, settings=settings, channel=channel)
    connector = google_ads if channel == "google" else meta_ads
    return connector.fetch_insights(start, end, settings=settings)


def run_google(start: date, end: date, settings: Settings) -> int:
    df = _fetch("google", start, end, settings)
    return load_dataframe(df, "raw_google_ads", start, end, settings=settings)


def run_meta(start: date, end: date, settings: Settings) -> int:
    df = _fetch("meta", start, end, settings)
    return load_dataframe(df, "raw_meta_ads", start, end, settings=settings)


def run(
    start: date | None = None,
    end: date | None = None,
    source: str = "all",
    settings: Settings | None = None,
) -> dict[str, int]:
    """Executa a ingestão. Retorna {fonte: linhas_carregadas}.

    `source` aceita "all", "google" ou "meta".
    """
    settings = settings or get_settings()
    if start is None or end is None:
        start, end = _default_window(settings)

    logger.info("Ingestão de %s a %s (source=%s)", start, end, source)
    results: dict[str, int] = {}

    if source in ("all", "google"):
        results["google_ads"] = run_google(start, end, settings)
    if source in ("all", "meta"):
        results["meta_ads"] = run_meta(start, end, settings)

    logger.info("Ingestão concluída: %s", results)
    return results


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingestão diária Google + Meta Ads")
    parser.add_argument("--start", type=date.fromisoformat, default=None)
    parser.add_argument("--end", type=date.fromisoformat, default=None)
    parser.add_argument(
        "--source", choices=["all", "google", "meta"], default="all"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args(argv)
    run(start=args.start, end=args.end, source=args.source, settings=settings)


if __name__ == "__main__":
    main()
