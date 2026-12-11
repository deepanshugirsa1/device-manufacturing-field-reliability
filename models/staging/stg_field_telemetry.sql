with src as (
    select * from {{ source('raw', 'field_telemetry') }}
)
select
    serial_id,
    event_day,
    cast(metric_value as double) as metric_value,
    is_fault
from src
