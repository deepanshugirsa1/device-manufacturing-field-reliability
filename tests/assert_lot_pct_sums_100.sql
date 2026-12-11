-- Lot shares of total returns must sum to ~100%.
select sum(pct_of_total_returns) as total_pct
from {{ ref('mart_lot_reliability') }}
having abs(sum(pct_of_total_returns) - 100.0) > 0.5
