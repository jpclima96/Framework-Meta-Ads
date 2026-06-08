"""Conector do Meta Ads (Facebook/Instagram).

Usa a Marketing API (endpoint Insights) com breakdown diário por
campanha / conjunto de anúncios / anúncio e devolve um DataFrame normalizado
no mesmo schema do conector do Google, pronto para a tabela `raw_meta_ads`.

Referência: https://developers.facebook.com/docs/marketing-api/insights
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from ads_framework.config import Settings, get_settings

logger = logging.getLogger(__name__)

RAW_COLUMNS = [
    "date",
    "account_id",
    "campaign_id",
    "campaign_name",
    "ad_set_id",
    "ad_set_name",
    "ad_id",
    "ad_name",
    "impressions",
    "clicks",
    "spend",
    "conversions",
    "conversion_value",
]

# Campos pedidos à Insights API.
INSIGHT_FIELDS = [
    "campaign_id",
    "campaign_name",
    "adset_id",
    "adset_name",
    "ad_id",
    "ad_name",
    "impressions",
    "clicks",
    "spend",
    "actions",
    "action_values",
]

# Tipos de ação que contam como conversão (ajuste conforme seu objetivo).
CONVERSION_ACTION_TYPES = {
    "purchase",
    "offsite_conversion.fb_pixel_purchase",
    "omni_purchase",
    "lead",
    "offsite_conversion.fb_pixel_lead",
}


def _init_api(settings: Settings):
    """Inicializa o SDK do Meta. Import tardio para não exigir a lib nos testes."""
    from facebook_business.api import FacebookAdsApi

    FacebookAdsApi.init(
        access_token=settings.meta_access_token,
        api_version=settings.meta_api_version,
    )


def _sum_actions(actions: list[dict] | None) -> float:
    """Soma os valores das ações cujo tipo conta como conversão."""
    if not actions:
        return 0.0
    total = 0.0
    for action in actions:
        if action.get("action_type") in CONVERSION_ACTION_TYPES:
            total += float(action.get("value", 0) or 0)
    return total


def _records_to_dataframe(records: list[dict], account_id: str) -> pd.DataFrame:
    """Converte os dicts crus da Insights API para o schema raw."""
    rows = []
    for r in records:
        rows.append(
            {
                "date": r.get("date_start"),
                "account_id": str(account_id),
                "campaign_id": str(r.get("campaign_id", "")),
                "campaign_name": r.get("campaign_name", ""),
                "ad_set_id": str(r.get("adset_id", "")),
                "ad_set_name": r.get("adset_name", ""),
                "ad_id": str(r.get("ad_id", "")),
                "ad_name": r.get("ad_name", ""),
                "impressions": int(r.get("impressions", 0) or 0),
                "clicks": int(r.get("clicks", 0) or 0),
                "spend": float(r.get("spend", 0) or 0),
                "conversions": _sum_actions(r.get("actions")),
                "conversion_value": _sum_actions(r.get("action_values")),
            }
        )
    return pd.DataFrame.from_records(rows, columns=RAW_COLUMNS)


def fetch_insights(
    start: date,
    end: date,
    settings: Settings | None = None,
    account=None,
) -> pd.DataFrame:
    """Busca métricas diárias do Meta Ads no intervalo [start, end].

    Args:
        start: data inicial (inclusive).
        end: data final (inclusive).
        settings: configuração; usa get_settings() se None.
        account: AdAccount injetável (facilita testes/mocks).

    Returns:
        DataFrame com as colunas de RAW_COLUMNS.
    """
    settings = settings or get_settings()
    if not settings.meta_ad_account:
        raise ValueError("META_AD_ACCOUNT_ID não configurado.")

    if account is None:
        from facebook_business.adobjects.adaccount import AdAccount

        _init_api(settings)
        account = AdAccount(settings.meta_ad_account)

    params = {
        "level": "ad",
        "time_range": {"since": start.isoformat(), "until": end.isoformat()},
        "time_increment": 1,  # uma linha por dia
        "limit": 500,
    }

    logger.info(
        "Meta Ads: consultando %s de %s a %s",
        settings.meta_ad_account,
        start,
        end,
    )
    cursor = account.get_insights(fields=INSIGHT_FIELDS, params=params)
    records = [dict(item) for item in cursor]

    df = _records_to_dataframe(records, account_id=settings.meta_ad_account)
    logger.info("Meta Ads: %d linhas coletadas", len(df))
    return df
