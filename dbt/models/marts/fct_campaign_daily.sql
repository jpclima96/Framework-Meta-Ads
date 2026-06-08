-- Tabela-fato pronta para dashboard: métricas + KPIs por canal/campanha/dia.
-- Agrega a granularidade de anúncio para campanha (nível mais usado em relatórios).
with unified as (
    select * from {{ ref('int_unified_spend') }}
),

aggregated as (
    select
        event_date,
        channel,
        account_id,
        campaign_id,
        campaign_name,
        sum(impressions)      as impressions,
        sum(clicks)           as clicks,
        sum(spend)            as spend,
        sum(conversions)      as conversions,
        sum(conversion_value) as conversion_value
    from unified
    group by 1, 2, 3, 4, 5
)

select
    *,
    -- KPIs canônicos (definições em docs/measurement-methodology.md).
    -- Protegidos contra divisão por zero com nullif().
    safe_divide(spend, nullif(clicks, 0))            as cpc,
    safe_divide(clicks, nullif(impressions, 0))      as ctr,
    safe_divide(spend, nullif(impressions, 0)) * 1000 as cpm,
    safe_divide(spend, nullif(conversions, 0))       as cpa,
    safe_divide(conversion_value, nullif(spend, 0))  as roas
from aggregated
