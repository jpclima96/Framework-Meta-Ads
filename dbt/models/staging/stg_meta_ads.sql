-- Normaliza a tabela raw do Meta Ads para o schema comum entre canais.
with source as (
    select * from {{ source('raw', 'raw_meta_ads') }}
)

select
    cast(date as date)            as event_date,
    'meta'                        as channel,
    cast(account_id as string)    as account_id,
    cast(campaign_id as string)   as campaign_id,
    campaign_name,
    cast(ad_set_id as string)     as ad_set_id,
    ad_set_name,
    cast(ad_id as string)         as ad_id,
    ad_name,
    cast(impressions as int64)    as impressions,
    cast(clicks as int64)         as clicks,
    cast(spend as {{ dbt.type_float() }})        as spend,
    cast(conversions as {{ dbt.type_float() }})  as conversions,
    cast(conversion_value as {{ dbt.type_float() }}) as conversion_value
from source
