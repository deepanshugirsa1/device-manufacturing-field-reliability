with src as (
    select * from {{ source('raw', 'firmware_ota') }}
),
ranked as (
    select
        serial_id,
        ota_day,
        firmware_version,
        row_number() over (partition by serial_id order by ota_day desc) as rn
    from src
)
select
    serial_id,
    ota_day,
    firmware_version,
    case when rn = 1 then 1 else 0 end as is_latest
from ranked
