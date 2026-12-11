with src as (
    select * from {{ source('raw', 'eol_test') }}
)
select
    serial_id,
    cast(test_margin as double) as test_margin,
    eol_result,
    case when eol_result = 1 then 'PASS' else 'FAIL' end as eol_status
from src
