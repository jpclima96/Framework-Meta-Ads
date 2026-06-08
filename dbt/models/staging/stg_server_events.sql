-- Normaliza o log de eventos enviados via tracking server-side.
with source as (
    select * from {{ source('raw', 'raw_server_events') }}
)

select
    cast(date as date)                    as event_date,
    channel,
    event_id,
    event_name,
    cast(event_time as {{ dbt.type_bigint() }}) as event_time,
    cast(value as {{ dbt.type_float() }}) as value,
    currency,
    has_gclid,
    has_fbc,
    status
from source
