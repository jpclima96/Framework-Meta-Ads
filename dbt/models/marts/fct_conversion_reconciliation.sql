-- Reconciliação: compara conversões registradas server-side (tracking) com as
-- conversões reportadas pelas plataformas, por dia e canal. Evidencia
-- sub/super-contagem — peça central da metodologia de mensuração.
with platform as (
    select
        event_date,
        channel,
        sum(conversions)      as platform_conversions,
        sum(conversion_value) as platform_value
    from {{ ref('int_unified_spend') }}
    group by 1, 2
),

server as (
    select
        event_date,
        channel,
        count(*)   as server_conversions,
        sum(value) as server_value
    from {{ ref('stg_server_events') }}
    group by 1, 2
)

select
    coalesce(p.event_date, s.event_date) as event_date,
    coalesce(p.channel, s.channel)       as channel,
    coalesce(p.platform_conversions, 0)  as platform_conversions,
    coalesce(s.server_conversions, 0)    as server_conversions,
    coalesce(p.platform_value, 0)        as platform_value,
    coalesce(s.server_value, 0)          as server_value,
    -- fração das conversões da plataforma que o servidor também capturou
    {{ safe_divide('coalesce(s.server_conversions, 0)', 'p.platform_conversions') }}
        as server_capture_rate
from platform p
full outer join server s
    on p.event_date = s.event_date
   and p.channel = s.channel
