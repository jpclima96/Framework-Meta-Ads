"""Gerador de dados sintéticos de mídia paga (Google + Meta).

Produz DataFrames diários **no mesmo schema** que os conectores reais
(`connectors.google_ads.RAW_COLUMNS` e `connectors.meta_ads.RAW_COLUMNS`),
para que o pipeline e o dbt não distingam dados reais de sintéticos.

Realismo (determinístico por seed):
- conjunto fixo de campanhas por canal, com qualidades diferentes;
- sazonalidade semanal (fim de semana mais fraco), tendência de crescimento
  leve e ruído log-normal;
- funil coerente: impressões → cliques (CTR) → custo (CPC) → conversões (CVR)
  → receita (ticket médio), gerando CPA/ROAS plausíveis e variados.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ads_framework.config import Settings, get_settings
from ads_framework.connectors.google_ads import RAW_COLUMNS as GOOGLE_COLUMNS
from ads_framework.connectors.meta_ads import RAW_COLUMNS as META_COLUMNS


@dataclass(frozen=True)
class CampaignSpec:
    """Define a 'personalidade' de uma campanha sintética."""

    campaign_id: str
    campaign_name: str
    base_impressions: float  # impressões/dia por anúncio (antes de fatores)
    ctr: float               # taxa de clique média
    cpc: float               # custo por clique médio (moeda)
    cvr: float               # taxa de conversão sobre cliques
    aov: float               # ticket médio por conversão
    n_ads: int = 2


# Campanhas do Google (search/PMax/shopping) — nomes seguem a convenção do
# docs/measurement-methodology.md.
GOOGLE_CAMPAIGNS = [
    CampaignSpec("g-0001", "google_search_branded_institucional", 1800, 0.085, 1.10, 0.12, 320),
    CampaignSpec("g-0002", "google_search_generica_aquisicao", 4200, 0.045, 2.40, 0.045, 280),
    CampaignSpec("g-0003", "google_pmax_catalogo_full", 9000, 0.012, 0.95, 0.030, 300),
    CampaignSpec("g-0004", "google_shopping_topsellers", 5200, 0.020, 1.30, 0.038, 260),
]

# Campanhas do Meta (prospecting/retargeting/lookalike).
META_CAMPAIGNS = [
    CampaignSpec("m-0001", "meta_conv_prospecting_interesses", 12000, 0.011, 0.70, 0.018, 290),
    CampaignSpec("m-0002", "meta_conv_retargeting_7d", 3000, 0.028, 0.55, 0.075, 310),
    CampaignSpec("m-0003", "meta_conv_lookalike_compradores", 8000, 0.015, 0.80, 0.030, 300),
]


def _weekday_factor(d: date) -> float:
    """Sazonalidade semanal: e-commerce cai um pouco no fim de semana."""
    # 0 = segunda ... 6 = domingo
    factors = [1.05, 1.08, 1.07, 1.06, 1.02, 0.85, 0.80]
    return factors[d.weekday()]


def _trend_factor(day_index: int, total_days: int) -> float:
    """Crescimento suave (~25%) do início ao fim do período."""
    if total_days <= 1:
        return 1.0
    return 1.0 + 0.25 * (day_index / (total_days - 1))


def _daterange(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def _generate_rows(
    specs: list[CampaignSpec],
    start: date,
    end: date,
    account_id: str,
    rng: np.random.Generator,
) -> list[dict]:
    """Gera linhas diárias por anúncio (granularidade comum aos dois canais)."""
    days = list(_daterange(start, end))
    total_days = len(days)
    rows: list[dict] = []

    for spec in specs:
        for ad_n in range(1, spec.n_ads + 1):
            ad_id = f"{spec.campaign_id}-ad{ad_n}"
            ad_share = rng.uniform(0.6, 1.0)  # cada anúncio tem peso próprio
            for i, d in enumerate(days):
                factor = (
                    _weekday_factor(d)
                    * _trend_factor(i, total_days)
                    * float(rng.lognormal(mean=0.0, sigma=0.18))
                )
                impressions = max(0, int(spec.base_impressions * ad_share * factor))
                if impressions == 0:
                    continue
                ctr = float(np.clip(spec.ctr * rng.lognormal(0, 0.12), 0, 1))
                clicks = int(rng.binomial(impressions, ctr))
                cpc = max(0.05, spec.cpc * float(rng.lognormal(0, 0.10)))
                spend = round(clicks * cpc, 2)
                cvr = float(np.clip(spec.cvr * rng.lognormal(0, 0.15), 0, 1))
                conversions = round(clicks * cvr, 4)
                aov = spec.aov * float(rng.lognormal(0, 0.08))
                conversion_value = round(conversions * aov, 2)

                rows.append(
                    {
                        "date": d.isoformat(),
                        "account_id": account_id,
                        "campaign_id": spec.campaign_id,
                        "campaign_name": spec.campaign_name,
                        "ad_id": ad_id,
                        "impressions": impressions,
                        "clicks": clicks,
                        "spend": spend,
                        "conversions": conversions,
                        "conversion_value": conversion_value,
                        # auxiliares para montar o schema de cada canal:
                        "_ad_n": ad_n,
                    }
                )
    return rows


def _to_google_df(rows: list[dict]) -> pd.DataFrame:
    records = []
    for r in rows:
        records.append(
            {
                "date": r["date"],
                "account_id": r["account_id"],
                "campaign_id": r["campaign_id"],
                "campaign_name": r["campaign_name"],
                "ad_group_id": f"{r['campaign_id']}-ag",
                "ad_group_name": f"{r['campaign_name']}__adgroup",
                "ad_id": r["ad_id"],
                "impressions": r["impressions"],
                "clicks": r["clicks"],
                "cost": r["spend"],
                "conversions": r["conversions"],
                "conversion_value": r["conversion_value"],
            }
        )
    return pd.DataFrame.from_records(records, columns=GOOGLE_COLUMNS)


def _to_meta_df(rows: list[dict]) -> pd.DataFrame:
    records = []
    for r in rows:
        records.append(
            {
                "date": r["date"],
                "account_id": r["account_id"],
                "campaign_id": r["campaign_id"],
                "campaign_name": r["campaign_name"],
                "ad_set_id": f"{r['campaign_id']}-set",
                "ad_set_name": f"{r['campaign_name']}__adset",
                "ad_id": r["ad_id"],
                "ad_name": f"{r['campaign_name']}__ad{r['_ad_n']}",
                "impressions": r["impressions"],
                "clicks": r["clicks"],
                "spend": r["spend"],
                "conversions": r["conversions"],
                "conversion_value": r["conversion_value"],
            }
        )
    return pd.DataFrame.from_records(records, columns=META_COLUMNS)


def fetch_insights(
    start: date,
    end: date,
    settings: Settings | None = None,
    channel: str = "google",
) -> pd.DataFrame:
    """Gera insights sintéticos para um canal no intervalo [start, end].

    Mesma assinatura lógica de `connectors.*.fetch_insights`, para o pipeline
    poder trocar a fonte de forma transparente.
    """
    settings = settings or get_settings()
    # Seed estável por canal para reprodutibilidade independente entre eles.
    seed = settings.mock_seed + (0 if channel == "google" else 1000)
    rng = np.random.default_rng(seed)

    if channel == "google":
        rows = _generate_rows(GOOGLE_CAMPAIGNS, start, end, "1234567890", rng)
        return _to_google_df(rows)
    if channel == "meta":
        rows = _generate_rows(META_CAMPAIGNS, start, end, "act_998877", rng)
        return _to_meta_df(rows)
    raise ValueError(f"Canal desconhecido: {channel!r}")


def default_history_window(settings: Settings | None = None) -> tuple[date, date]:
    """Janela do histórico sintético: de N meses atrás até ontem."""
    settings = settings or get_settings()
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=settings.mock_months * 30)
    return start, end
