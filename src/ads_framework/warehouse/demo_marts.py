"""Construção dos marts diretamente no DuckDB (sem dbt em runtime).

Espelha, em SQL puro de DuckDB, os modelos do `dbt/` — que continuam sendo a
fonte canônica (usados por `ads-demo` e pelo CI). Este builder existe para o
**deploy do dashboard**, onde rodar o executável `dbt` por subprocesso é frágil
(PATH, versão de Python na nuvem etc.). Mantém o mesmo schema e os mesmos KPIs.

As tabelas raw (`raw_google_ads`, `raw_meta_ads`, `raw_server_events`) já devem
existir (criadas pela ingestão sintética em `pipelines.demo.seed_data`).
"""

from __future__ import annotations

import logging

from ads_framework.config import Settings, get_settings
from ads_framework.warehouse import duckdb_loader

logger = logging.getLogger(__name__)

# Cada item é (nome, SQL). Ordem importa: staging -> intermediate -> marts.
_STATEMENTS: list[tuple[str, str]] = [
    (
        "raw_server_events (guard)",
        # Garante a tabela mesmo sem eventos (deploy sem tracking ainda).
        """
        create table if not exists raw_server_events (
            date varchar, event_id varchar, event_name varchar, event_time bigint,
            channel varchar, value double, currency varchar,
            has_gclid boolean, has_fbc boolean, status varchar
        )
        """,
    ),
    (
        "stg_google_ads",
        """
        create or replace view stg_google_ads as
        select
            cast(date as date)               as event_date,
            'google'                         as channel,
            cast(account_id as varchar)      as account_id,
            cast(campaign_id as varchar)     as campaign_id,
            campaign_name,
            cast(ad_group_id as varchar)     as ad_set_id,
            ad_group_name                    as ad_set_name,
            cast(ad_id as varchar)           as ad_id,
            cast(null as varchar)            as ad_name,
            cast(impressions as bigint)      as impressions,
            cast(clicks as bigint)           as clicks,
            cast(cost as double)             as spend,
            cast(conversions as double)      as conversions,
            cast(conversion_value as double) as conversion_value
        from raw_google_ads
        """,
    ),
    (
        "stg_meta_ads",
        """
        create or replace view stg_meta_ads as
        select
            cast(date as date)               as event_date,
            'meta'                           as channel,
            cast(account_id as varchar)      as account_id,
            cast(campaign_id as varchar)     as campaign_id,
            campaign_name,
            cast(ad_set_id as varchar)       as ad_set_id,
            ad_set_name,
            cast(ad_id as varchar)           as ad_id,
            ad_name,
            cast(impressions as bigint)      as impressions,
            cast(clicks as bigint)           as clicks,
            cast(spend as double)            as spend,
            cast(conversions as double)      as conversions,
            cast(conversion_value as double) as conversion_value
        from raw_meta_ads
        """,
    ),
    (
        "stg_server_events",
        """
        create or replace view stg_server_events as
        select
            cast(date as date)        as event_date,
            channel,
            event_id,
            event_name,
            cast(event_time as bigint) as event_time,
            cast(value as double)     as value,
            currency,
            has_gclid,
            has_fbc,
            status
        from raw_server_events
        """,
    ),
    (
        "int_unified_spend",
        """
        create or replace view int_unified_spend as
        select * from stg_google_ads
        union all
        select * from stg_meta_ads
        """,
    ),
    (
        "fct_campaign_daily",
        """
        create or replace table fct_campaign_daily as
        with aggregated as (
            select
                event_date, channel, account_id, campaign_id, campaign_name,
                sum(impressions)      as impressions,
                sum(clicks)           as clicks,
                sum(spend)            as spend,
                sum(conversions)      as conversions,
                sum(conversion_value) as conversion_value
            from int_unified_spend
            group by 1, 2, 3, 4, 5
        )
        select
            *,
            spend / nullif(clicks, 0)             as cpc,
            clicks / nullif(impressions, 0)       as ctr,
            spend / nullif(impressions, 0) * 1000 as cpm,
            spend / nullif(conversions, 0)        as cpa,
            conversion_value / nullif(spend, 0)   as roas
        from aggregated
        """,
    ),
    (
        "dim_campaign",
        """
        create or replace table dim_campaign as
        with aggregated as (
            select
                campaign_id, channel, account_id,
                min(event_date) as first_active_date,
                max(event_date) as last_active_date,
                sum(spend)      as lifetime_spend
            from int_unified_spend
            group by 1, 2, 3
        ),
        ranked_names as (
            select campaign_id, campaign_name,
                   row_number() over (partition by campaign_id order by event_date desc) as rn
            from int_unified_spend
        ),
        latest_name as (
            select campaign_id, campaign_name from ranked_names where rn = 1
        )
        select a.campaign_id, a.channel, a.account_id, n.campaign_name,
               a.first_active_date, a.last_active_date, a.lifetime_spend
        from aggregated a
        left join latest_name n using (campaign_id)
        """,
    ),
    (
        "fct_conversion_reconciliation",
        """
        create or replace table fct_conversion_reconciliation as
        with platform as (
            select event_date, channel,
                   sum(conversions) as platform_conversions,
                   sum(conversion_value) as platform_value
            from int_unified_spend group by 1, 2
        ),
        server as (
            select event_date, channel,
                   count(*) as server_conversions,
                   sum(value) as server_value
            from stg_server_events group by 1, 2
        )
        select
            coalesce(p.event_date, s.event_date) as event_date,
            coalesce(p.channel, s.channel)       as channel,
            coalesce(p.platform_conversions, 0)  as platform_conversions,
            coalesce(s.server_conversions, 0)    as server_conversions,
            coalesce(p.platform_value, 0)        as platform_value,
            coalesce(s.server_value, 0)          as server_value,
            coalesce(s.server_conversions, 0) / nullif(p.platform_conversions, 0)
                as server_capture_rate
        from platform p
        full outer join server s
            on p.event_date = s.event_date and p.channel = s.channel
        """,
    ),
]


def build_marts(settings: Settings | None = None, con=None) -> None:
    """Cria staging/intermediate/marts no DuckDB a partir das tabelas raw."""
    settings = settings or get_settings()
    owns_con = con is None
    con = con or duckdb_loader.connect(settings)
    try:
        for name, sql in _STATEMENTS:
            logger.info("Construindo %s", name)
            con.execute(sql)
    finally:
        if owns_con:
            con.close()
