-- One row per serial: did it return within the 90-day window, and why.
with r as (
    select * from {{ ref('stg_rma_returns') }}
    where days_to_return <= {{ var('obs_window', 90) }}
)
select
    serial_id,
    1 as is_returned,
    return_day,
    days_to_return,
    failure_code
from r
