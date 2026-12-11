-- Build-station reliability: return rate by the station that built the device.
with dev as (
    select * from {{ ref('mart_device_reliability') }}
)
select
    build_station,
    count(*) as devices,
    sum(is_returned) as returns,
    cast(sum(is_returned) as double) / nullif(count(*), 0) as return_rate
from dev
group by build_station
order by return_rate desc
