-- Dimensão de campanhas: uma linha por campanha, com janela de atividade.
with unified as (
    select * from {{ ref('int_unified_spend') }}
)

select
    campaign_id,
    channel,
    account_id,
    -- nome mais recente observado para a campanha
    array_agg(campaign_name order by event_date desc limit 1)[offset(0)] as campaign_name,
    min(event_date) as first_active_date,
    max(event_date) as last_active_date,
    sum(spend)      as lifetime_spend
from unified
group by 1, 2, 3
