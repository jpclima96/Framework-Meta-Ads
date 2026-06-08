-- Dimensão de campanhas: uma linha por campanha, com janela de atividade.
with unified as (
    select * from {{ ref('int_unified_spend') }}
),

aggregated as (
    select
        campaign_id,
        channel,
        account_id,
        min(event_date) as first_active_date,
        max(event_date) as last_active_date,
        sum(spend)      as lifetime_spend
    from unified
    group by 1, 2, 3
),

-- Nome mais recente observado por campanha (portável: row_number, sem array_agg).
ranked_names as (
    select
        campaign_id,
        campaign_name,
        row_number() over (
            partition by campaign_id order by event_date desc
        ) as rn
    from unified
),

latest_name as (
    select campaign_id, campaign_name
    from ranked_names
    where rn = 1
)

select
    a.campaign_id,
    a.channel,
    a.account_id,
    n.campaign_name,
    a.first_active_date,
    a.last_active_date,
    a.lifetime_spend
from aggregated a
left join latest_name n using (campaign_id)
