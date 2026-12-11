-- Reliability guardrail: the warehouse exists to surface lot concentration.
-- Fail the build if the top 3 lots do not account for a material (>50%) share of
-- returns -- that would mean the join or the aggregation has regressed.
with top3 as (
    select sum(pct_of_total_returns) as pct
    from {{ ref('mart_lot_reliability') }}
    where return_rank <= 3
)
select pct from top3 where pct < 50.0
