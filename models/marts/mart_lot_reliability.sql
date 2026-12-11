-- Lot-level reliability: which production lots drive field returns.
-- Ranks lots by share of total returns and flags the top contributors.
with dev as (
    select * from {{ ref('mart_device_reliability') }}
),
by_lot as (
    select
        lot_code,
        count(*) as devices,
        sum(is_returned) as returns,
        cast(sum(is_returned) as double) / nullif(count(*), 0) as return_rate,
        avg(case when is_returned = 1 then fault_count end) as avg_fault_returned,
        avg(case when is_returned = 0 then fault_count end) as avg_fault_healthy
    from dev
    group by lot_code
),
total as (
    select sum(returns) as total_returns from by_lot
)
select
    l.lot_code,
    l.devices,
    l.returns,
    l.return_rate,
    100.0 * l.returns / nullif(t.total_returns, 0) as pct_of_total_returns,
    row_number() over (order by l.returns desc) as return_rank,
    l.avg_fault_returned,
    l.avg_fault_healthy
from by_lot l
cross join total t
order by l.returns desc
