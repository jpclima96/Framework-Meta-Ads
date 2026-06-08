"""Conector do Google Ads.

Usa GAQL (Google Ads Query Language) para extrair métricas diárias por
campanha / grupo de anúncios / anúncio e devolve um DataFrame normalizado,
pronto para ser carregado na tabela `raw_google_ads` do BigQuery.

Referência GAQL: https://developers.google.com/google-ads/api/fields/v17/overview
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from ads_framework.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Métricas de custo no Google Ads vêm em micros (1.000.000 = 1 unidade da moeda).
MICROS = 1_000_000

# Colunas finais da tabela raw (contrato com o warehouse e com o dbt staging).
RAW_COLUMNS = [
    "date",
    "account_id",
    "campaign_id",
    "campaign_name",
    "ad_group_id",
    "ad_group_name",
    "ad_id",
    "impressions",
    "clicks",
    "cost",
    "conversions",
    "conversion_value",
]

GAQL_TEMPLATE = """
    SELECT
        segments.date,
        customer.id,
        campaign.id,
        campaign.name,
        ad_group.id,
        ad_group.name,
        ad_group_ad.ad.id,
        metrics.impressions,
        metrics.clicks,
        metrics.cost_micros,
        metrics.conversions,
        metrics.conversions_value
    FROM ad_group_ad
    WHERE segments.date BETWEEN '{start}' AND '{end}'
"""


def _build_client(settings: Settings):
    """Cria o GoogleAdsClient. Import tardio para a lib não ser obrigatória nos testes."""
    from google.ads.googleads.client import GoogleAdsClient

    return GoogleAdsClient.load_from_dict(settings.google_ads_config())


def _rows_to_dataframe(rows, account_id: str) -> pd.DataFrame:
    """Converte as linhas do GoogleAdsRow para o schema raw."""
    records = []
    for row in rows:
        records.append(
            {
                "date": str(row.segments.date),
                "account_id": str(account_id),
                "campaign_id": str(row.campaign.id),
                "campaign_name": row.campaign.name,
                "ad_group_id": str(row.ad_group.id),
                "ad_group_name": row.ad_group.name,
                "ad_id": str(row.ad_group_ad.ad.id),
                "impressions": int(row.metrics.impressions),
                "clicks": int(row.metrics.clicks),
                "cost": row.metrics.cost_micros / MICROS,
                "conversions": float(row.metrics.conversions),
                "conversion_value": float(row.metrics.conversions_value),
            }
        )
    return pd.DataFrame.from_records(records, columns=RAW_COLUMNS)


def fetch_insights(
    start: date,
    end: date,
    settings: Settings | None = None,
    client=None,
) -> pd.DataFrame:
    """Busca métricas diárias do Google Ads no intervalo [start, end].

    Args:
        start: data inicial (inclusive).
        end: data final (inclusive).
        settings: configuração; usa get_settings() se None.
        client: GoogleAdsClient injetável (facilita testes/mocks).

    Returns:
        DataFrame com as colunas de RAW_COLUMNS.
    """
    settings = settings or get_settings()
    customer_id = settings.google_ads_customer_id_clean
    if not customer_id:
        raise ValueError("GOOGLE_ADS_CUSTOMER_ID não configurado.")

    client = client or _build_client(settings)
    ga_service = client.get_service("GoogleAdsService")
    query = GAQL_TEMPLATE.format(start=start.isoformat(), end=end.isoformat())

    logger.info("Google Ads: consultando %s de %s a %s", customer_id, start, end)
    stream = ga_service.search_stream(customer_id=customer_id, query=query)

    rows = (row for batch in stream for row in batch.results)
    df = _rows_to_dataframe(rows, account_id=customer_id)
    logger.info("Google Ads: %d linhas coletadas", len(df))
    return df
