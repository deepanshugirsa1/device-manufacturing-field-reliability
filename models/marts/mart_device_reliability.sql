-- The core join: how a device was built + how it behaved in the field + whether
-- it returned. One row per serial, the reusable grain for reliability analysis.
with build as (
    select * from {{ ref('int_device_build_profile') }}
),
health as (
    select * from {{ ref('int_device_field_health') }}
),
returns as (
    select * from {{ ref('int_device_returns') }}
)
select
    b.serial_id,
    b.lot_code,
    b.build_station,
    b.build_day,
    b.firmware_at_build,
    b.firmware_latest,
    b.test_margin,
    b.eol_status,
    coalesce(h.event_count, 0) as event_count,
    coalesce(h.fault_count, 0) as fault_count,
    coalesce(h.fault_rate, 0) as fault_rate,
    coalesce(h.uptime_score, 0) as uptime_score,
    coalesce(r.is_returned, 0) as is_returned,
    r.days_to_return,
    r.failure_code
from build b
left join health h on b.serial_id = h.serial_id
left join returns r on b.serial_id = r.serial_id
