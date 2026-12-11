-- One row per serial: field telemetry rolled up into health and fault signals.
with tel as (
    select * from {{ ref('stg_field_telemetry') }}
)
select
    serial_id,
    count(*) as event_count,
    sum(is_fault) as fault_count,
    cast(sum(is_fault) as double) / nullif(count(*), 0) as fault_rate,
    count(distinct event_day) as active_days,
    cast(count(distinct event_day) as double) / {{ var('obs_window', 90) }} as uptime_score,
    avg(metric_value) as avg_metric
from tel
group by serial_id
