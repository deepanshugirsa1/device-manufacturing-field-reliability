with src as (
    select * from {{ source('raw', 'mes_build') }}
)
select
    serial_id,
    lot_code,
    build_station,
    build_day,
    firmware_at_build
from src
