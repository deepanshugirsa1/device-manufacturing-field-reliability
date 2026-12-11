-- One row per serial: how the device was built (lot, station, EOL result, firmware).
with build as (
    select * from {{ ref('stg_mes_build') }}
),
eol as (
    select * from {{ ref('stg_eol_test') }}
),
ota as (
    select serial_id, firmware_version as firmware_latest
    from {{ ref('stg_firmware_ota') }}
    where is_latest = 1
)
select
    b.serial_id,
    b.lot_code,
    b.build_station,
    b.build_day,
    b.firmware_at_build,
    coalesce(o.firmware_latest, b.firmware_at_build) as firmware_latest,
    e.test_margin,
    e.eol_status
from build b
left join eol e on b.serial_id = e.serial_id
left join ota o on b.serial_id = o.serial_id
