-- Return rate is a proportion; it must stay within [0, 1].
select lot_code, return_rate
from {{ ref('mart_lot_reliability') }}
where return_rate < 0 or return_rate > 1
