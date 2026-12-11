with src as (
    select * from {{ source('raw', 'rma_returns') }}
)
select
    serial_id,
    return_day,
    days_to_return,
    failure_code
from src
