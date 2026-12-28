# Where a delivery promise breaks, and what it costs: 96,470 orders in SQL

A delivery-operations analysis on the Olist public dataset: 99,441 orders from a Brazilian marketplace, September 2016 to October 2018. The question is the one an operations or founder's-office team asks every week: **where are we missing the date we promised the customer, and what does missing it cost us?**

Everything below is computed in SQL against the raw CSVs (`analysis.sql`), with the tests in `stats.py`. No number is hand-entered.

## Summary

- **6.77% of the 96,470 delivered orders arrived after the promised date** (95% interval 6.62% to 6.93%), and **71% of those late orders were four or more days late**. The average hides the problem: the damage is in the tail, not in a small slip.
- **The promise is not loose.** The median promise is 24 days and the median delivery is 10 days, which looks like 14 days of slack. It isn't: the promise sits at the **91st percentile** of actual delivery time. The average earliness is the shape of a skewed distribution, not room to tighten.
- **A late parcel is the review.** Orders that arrived on time average **4.29 stars**, with 9.2% rated 1-2. Orders that arrived late average **2.27**, with **62.4%** rated 1-2. At four or more days late, **68% to 80%** of customers rate 1-2 stars.
- **Lateness is geographic and concentrated.** Maranhão is at 17.4%, Ceará 13.8%, Bahia 12.2%, Rio de Janeiro 12.1%, against Paraná at 4.0% and São Paulo at 4.5%. Two states, São Paulo and Rio, carry **51% of all late orders**.
- **The late states are also the ones promising closest to their own delivery times.** Rio's promise sits at the 87th percentile of its own delivery distribution, São Paulo's at the 95th. Fixing Rio is a capacity problem or an honest-promise problem, and the data can price both.
- **A late first delivery did not cost the next order** in this dataset: 2.10% of customers whose first order was late ordered again within 180 days, against 2.25% of those whose first order was on time (difference −0.15 points, 95% interval −0.51 to +0.22, p = 0.48). With a 2.2% repeat base, that test cannot see much. The review is where lateness shows up.

![Late share by state](fig-late_rate_by_state.svg)

## The question

A marketplace promises a delivery date at checkout. The promise is a conversion tool and an operational commitment at once: a longer promise sells less, a shorter promise breaks more often. This analysis asks three things a team can act on:

1. How often do we miss the promise, and by how much?
2. Which orders, states and sellers produce the misses?
3. What does a miss cost, in the one signal the customer gives us?

## The data and the definitions

Olist's public dataset, nine CSVs, loaded into one SQLite file by `build_db.py`:

| Table | Rows |
| --- | --- |
| orders | 99,441 |
| order items | 112,650 |
| payments | 103,886 |
| reviews | 99,224 |
| customers | 99,441 |
| sellers | 3,095 |
| products | 32,951 |

- **Delivered order with a promise:** status `delivered`, with both a delivered date and an estimated delivery date. That is **96,470 orders** out of 96,478 marked delivered: eight carry no delivery or estimate date and drop out. Cancellations and unavailable orders are excluded, so this is the late rate among parcels that arrived, not among all orders.
- **Late:** the delivery date is after the promised date, by calendar day. A parcel that arrives on the promised day is on time, whatever the hour.
- **Very late:** four or more days late. I chose four because the review data shows a cliff there, not because of a service-level convention.
- **Repeat:** a second delivered order from the same customer within 180 days of the first.

## Finding 1: the misses are few, and most of them are bad

| | Orders | Share |
| --- | --- | --- |
| Delivered with a promise | 96,470 | 100% |
| Late | 6,534 | 6.77% |
| Late by 1-3 days | 1,870 | 1.94% |
| Late by 4+ days | 4,664 | 4.83% |

Late orders average 10.6 days past the promise. **71% of late orders are four or more days late**, which matters because that is where the reviews fall apart. A team that only watches the late rate will treat a 6.8% problem as small; a team that watches the tail sees 4.8% of all deliveries landing in the band that produces one- and two-star reviews.

## Finding 2: the promise is already at the 91st percentile

The mean order is promised 24.4 days and delivered in 12.5, so the average parcel is 11.9 days early. That number is usually read as slack, and the obvious recommendation is "tighten the promise and win conversion".

The distribution says otherwise.

![Promised vs actual delivery days](fig-promise_vs_actual.svg)

Median actual delivery is 10 days, median promise 24 days, and **91.5% of orders arrive on or before the median promise**. In other words the promise is already set near the 91st percentile of actual delivery time. Set the promise at the median delivery (10 days) and half of all orders become late.

The 11.9-day average earliness is not slack. It is the right tail of delivery times doing the arithmetic: a small share of very slow parcels drags the promise out for everyone. That reframes the problem from "our promise is too generous" to "our delivery time has a long tail".

## Finding 3: it is a state problem, and two states carry half of it

| State | Delivered | Late | Late % | Median promise | Promise percentile | 4+ days late |
| --- | --- | --- | --- | --- | --- | --- |
| MA | 717 | 125 | 17.43% | 31 days | 86th | 92 |
| CE | 1,279 | 176 | 13.76% | 32 days | 88th | 146 |
| BA | 3,256 | 396 | 12.16% | 30 days | 89th | 303 |
| RJ | 12,350 | 1,495 | 12.11% | 25 days | 87th | 1,198 |
| SP | 40,494 | 1,820 | 4.49% | 19 days | 95th | 1,128 |
| PR | 4,923 | 199 | 4.04% | 25 days | 96th | 123 |

"Promise percentile" is the share of that state's orders that arrived on or before its median promised date: a higher number means a looser promise relative to how that state's deliveries actually go.

The pattern is the useful part. The states with the worst late rates are the ones promising closest to their own delivery distribution: Maranhão 86th percentile, Rio 87th, Bahia 89th. The states with the best late rates are promising near their 95th: Paraná 96th, São Paulo 95th.

Rio is the case worth working on. It has 12,350 orders, 1,495 late, and **80% of its late orders are four or more days late**. Bringing Rio to the national late rate would remove about **660 late orders**, and at its current mix roughly **530 of those would be in the 4+ day band**. Applying the 1-2 star rate of that band (74% across the three late buckets) implies **roughly 390 fewer one- and two-star reviews from Rio** over the period. That is an estimate from the observed mix, not a measured result.

There are two ways to get there, and this dataset prices both:

| State | Promise today | Late today | Promise needed for 5% late | Extra days |
| --- | --- | --- | --- | --- |
| RJ | 25 days | 12.11% | 38 days | +13 |
| MA | 31 days | 17.43% | 41 days | +10 |
| CE | 32 days | 13.76% | 45 days | +13 |
| BA | 30 days | 12.16% | 37 days | +7 |
| SP | 19 days | 4.49% | 20 days | +1 |

Rio cannot reach a 5% late rate without promising 38 days instead of 25, or without cutting 13 days out of its delivery tail. São Paulo is already there: one extra day of promise would take it to 5%. That is the difference between a capacity problem and a promise problem, and it is the kind of distinction that decides where a team spends a quarter.

## Finding 4: what a miss costs

| Arrival | Orders | Mean review | Rated 1-2 stars |
| --- | --- | --- | --- |
| Early by a day or more | 88,158 | 4.29 | 9.2% |
| On the promised day | 1,280 | 4.04 | 12.3% |
| Late 1-3 days | 1,852 | 3.29 | 32.2% |
| Late 4-7 days | 1,748 | 2.11 | 67.6% |
| Late 8-14 days | 1,446 | 1.67 | 80.1% |
| Late 15+ days | 1,335 | 1.73 | 78.2% |

![Reviews by lateness](fig-reviews_by_lateness.svg)

Chi-square on late versus not-late against rating 1-2 or better: 15,087 on one degree of freedom, p below 0.001. The gradient is the finding: being one to three days late already triples the share of one- and two-star reviews, and past four days the customer has effectively decided.

**Repeat purchase, the other candidate cost, does not show up.** Customers whose first order was late repeated at 2.10% within 180 days against 2.25% for on-time first orders, a difference of −0.15 points with a 95% interval from −0.51 to +0.22 (chi-square 0.51, p = 0.48). The honest reading is that this dataset cannot answer the question either way: with a 2.2% repeat base and 6,369 late-first customers, only a difference of about half a point or more would have been visible. I am not going to call that "no effect" when the test could not have seen a small one.

## Finding 5: it is not a long-tail seller problem

Sellers with at least 50 orders, split into five groups by volume:

| Volume quintile | Sellers | Orders | Late % |
| --- | --- | --- | --- |
| Largest | 85 | 41,564 | 7.07% |
| 2nd | 85 | 12,997 | 6.17% |
| 3rd | 85 | 8,479 | 6.32% |
| 4th | 85 | 6,177 | 6.77% |
| Smallest | 85 | 4,762 | 6.07% |

The largest sellers have the worst late rate, not the best. Lateness is not concentrated in a tail of bad small sellers that could be pruned; it is a property of the network the biggest sellers ship through. That kills the cheapest-looking fix before it is proposed.

## Finding 6: late share follows volume

![Late share by month](fig-monthly_late_rate.svg)

Late share runs at 2% to 6% in quiet months and spikes to **12.4% in November 2017**, **14.1% in February 2018** and **19.0% in March 2018**. Those are peak-volume months in this dataset, and the operational reading is capacity, not steady-state efficiency: an average month's staffing cannot absorb a peak month's volume. A team reviewing the annual late rate would see 6.8% and miss that a fifth of March's customers were late.

## What I would do with this

1. **Report the 4+ day late count, not the late rate.** 4,664 orders, 4.8% of deliveries, carry almost all of the review damage.
2. **Work Rio first, then Maranhão and Ceará.** Rio alone is 1,495 late orders and 80% of them are four or more days late.
3. **Decide per state whether the promise or the operation moves.** São Paulo needs one extra day of promise to reach 5%; Rio needs thirteen, so Rio's lever is capacity or a carrier change, not the promise.
4. **Plan capacity to the peak months**, because November and February-March are where the late share triples.
5. **Stop looking at the seller tail.** The largest sellers are the worse ones; this is a network and carrier question.

None of those five is a new idea in logistics. What the analysis adds is the size of each one and which one comes first, which is the part a review meeting argues about.

## What this does not show

- **Observational, not causal.** The review gap between on-time and late orders is a comparison of groups that were not randomly assigned. Slow deliveries also tend to be long-distance, heavier, or from slower sellers, and those factors are not separated here.
- **No carrier, warehouse or handling data.** The dataset has no shipping provider, no dispatch timestamps beyond the carrier handover, and no route information, so the cause of a slow tail cannot be attributed.
- **Reviews are self-selected.** Customers choose whether to review. If late customers review more often, the review gap is overstated; if they review less, understated.
- **Delivered orders only.** The late rate is among parcels that arrived. Canceled and unavailable orders (about 1.2% of the book) are a different failure and are excluded.
- **The counterfactuals are arithmetic, not experiments.** The "promise needed for 5% late" column applies that state's own delivery distribution to a different promise. It assumes delivery times would not change if the promise changed, which is exactly the assumption a real test would challenge.
- **2016 is thin.** Months before January 2017 are excluded from the monthly view because the volume is too small to read.

## Reproduce

```bash
pip install pandas numpy scipy matplotlib
bash download_data.sh            # the nine Olist CSVs, with checksums
python3 build_db.py     # builds data/olist.sqlite and the indexes
python3 run_queries.py  # runs every query in analysis.sql
python3 stats.py        # intervals, chi-square tests, counterfactual tables
python3 figures.py      # the four figures
```

## Files

The repository is flat: every file sits at the root, so the whole project is one commit and every link above resolves.

- `analysis.sql` — nine named queries: status mix, late rate overall, by state, reviews by lateness, repeat purchase, seller quintiles, monthly trend, promise buffer, freight share
- `build_db.py` — CSV to SQLite, with indexes
- `run_queries.py` — runs the SQL file, one CSV per result
- `stats.py` — Wilson intervals, chi-square tests, the promise counterfactuals
- `results-*.csv` — one result table per query
- `results-stats.json` — intervals, chi-square tests, the promise counterfactuals
- `download_data.sh`, `DATA.md` — source and checksums
