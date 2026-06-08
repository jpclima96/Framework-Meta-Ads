-- União dos dois canais num único modelo de granularidade anúncio/dia.
-- Esta é a "fonte da verdade" intermediária que alimenta os marts.
with google as (
    select * from {{ ref('stg_google_ads') }}
),

meta as (
    select * from {{ ref('stg_meta_ads') }}
),

unified as (
    select * from google
    union all
    select * from meta
)

select
    event_date,
    channel,
    account_id,
    campaign_id,
    campaign_name,
    ad_set_id,
    ad_set_name,
    ad_id,
    ad_name,
    impressions,
    clicks,
    spend,
    conversions,
    conversion_value
from unified
