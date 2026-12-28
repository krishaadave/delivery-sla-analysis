#!/usr/bin/env python3
"""Tests and derived numbers behind the delivery readout."""
import json, pathlib, sqlite3
import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "olist.sqlite"
con = sqlite3.connect(DB)

def q(sql):
    return pd.read_sql_query(sql, con)

def wilson(k, n, z=1.959963985):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h

out = {}

df = q("""
SELECT o.order_id, c.customer_state,
       CAST(julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_purchase_timestamp)) AS INTEGER) AS actual_days,
       CAST(julianday(date(o.order_estimated_delivery_date)) - julianday(date(o.order_purchase_timestamp)) AS INTEGER) AS promised_days,
       CAST(julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS INTEGER) AS days_vs_promise
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_status='delivered' AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
""")
df["late"] = df.days_vs_promise > 0
df["very_late"] = df.days_vs_promise >= 4
n = len(df)
out["orders"] = int(n)
out["late"] = int(df.late.sum())
out["late_pct"] = float(df.late.mean() * 100)
lo, hi = wilson(int(df.late.sum()), n)
out["late_pct_ci"] = [float(lo * 100), float(hi * 100)]
out["very_late"] = int(df.very_late.sum())
out["very_late_pct"] = float(df.very_late.mean() * 100)

pct = []
for state, g in df.groupby("customer_state"):
    if len(g) < 500:
        continue
    promised = g.promised_days.median()
    pct.append(dict(state=state, orders=int(len(g)),
                    median_promised=int(promised),
                    median_actual=int(g.actual_days.median()),
                    p90_actual=int(g.actual_days.quantile(0.90)),
                    p95_actual=int(g.actual_days.quantile(0.95)),
                    promise_percentile=float((g.actual_days <= promised).mean() * 100),
                    late_pct=float(g.late.mean() * 100),
                    very_late_pct=float(g.very_late.mean() * 100)))
pct = pd.DataFrame(pct).sort_values("late_pct", ascending=False)
pct.to_csv(ROOT / "analysis/results/state_promise_percentiles.csv", index=False)
out["national_promise_percentile"] = float((df.actual_days <= df.promised_days.median()).mean() * 100)
out["national_median_actual_days"] = int(df.actual_days.median())
out["national_median_promised_days"] = int(df.promised_days.median())
out["national_p90_actual_days"] = int(df.actual_days.quantile(0.90))
out["national_p95_actual_days"] = int(df.actual_days.quantile(0.95))
out["share_of_late_orders_4plus_days"] = float(df[df.late].very_late.mean() * 100)

rev = q("""SELECT order_id, AVG(review_score) AS score FROM reviews GROUP BY order_id""")
d = df.merge(rev, on="order_id", how="inner")
d["bucket"] = pd.cut(d.days_vs_promise, [-99, -1, 0, 3, 7, 14, 999],
                     labels=["early", "on_day", "late_1_3", "late_4_7", "late_8_14", "late_15_plus"])
tab = d.groupby("bucket", observed=True).agg(orders=("order_id", "size"),
                                             mean_score=("score", "mean"),
                                             low_share=("score", lambda s: (s <= 2).mean() * 100))
tab.to_csv(ROOT / "analysis/results/review_by_bucket.csv")
out["review_by_bucket"] = {k: dict(orders=int(v.orders), mean_score=round(float(v.mean_score), 2),
                                   pct_1_2_star=round(float(v.low_share), 1)) for k, v in tab.iterrows()}
ct = pd.crosstab(d.days_vs_promise > 0, d.score <= 2)
chi2, p_chi, _, _ = stats.chi2_contingency(ct)
out["review_chi2"] = float(chi2)
out["review_chi2_p"] = float(p_chi)
out["review_low_share_ontime_pct"] = round(float((d.loc[~d.late, "score"] <= 2).mean() * 100), 1)
out["review_low_share_late_pct"] = round(float((d.loc[d.late, "score"] <= 2).mean() * 100), 1)
out["review_mean_ontime"] = round(float(d.loc[~d.late, "score"].mean()), 2)
out["review_mean_late"] = round(float(d.loc[d.late, "score"].mean()), 2)

rp = q("""
WITH delivered AS (
  SELECT o.order_id, c.customer_unique_id, o.order_purchase_timestamp AS purchased,
         julianday(date(o.order_delivered_customer_date)) - julianday(date(o.order_estimated_delivery_date)) AS days_vs_promise
  FROM orders o JOIN customers c ON c.customer_id = o.customer_id
  WHERE o.order_status='delivered' AND o.order_delivered_customer_date IS NOT NULL),
firsts AS (SELECT customer_unique_id, MIN(purchased) AS first_purchased FROM delivered GROUP BY customer_unique_id),
first_row AS (SELECT d.customer_unique_id, d.days_vs_promise, d.purchased FROM delivered d
              JOIN firsts f ON f.customer_unique_id=d.customer_unique_id AND f.first_purchased=d.purchased),
second_order AS (SELECT d.customer_unique_id, MIN(d.purchased) AS second_purchased FROM delivered d
                 JOIN firsts f ON f.customer_unique_id=d.customer_unique_id
                 WHERE d.purchased > f.first_purchased GROUP BY d.customer_unique_id)
SELECT CASE WHEN fr.days_vs_promise > 0 THEN 'late' ELSE 'on_time' END AS first_delivery,
       COUNT(*) AS customers,
       SUM(CASE WHEN s.second_purchased IS NOT NULL AND julianday(date(s.second_purchased)) - julianday(date(fr.purchased)) <= 180 THEN 1 ELSE 0 END) AS repeat_180
FROM first_row fr LEFT JOIN second_order s ON s.customer_unique_id=fr.customer_unique_id
GROUP BY first_delivery""")
rep = rp.set_index("first_delivery")
k1, n1 = int(rep.loc["late", "repeat_180"]), int(rep.loc["late", "customers"])
k2, n2 = int(rep.loc["on_time", "repeat_180"]), int(rep.loc["on_time", "customers"])
ct2 = [[k1, n1 - k1], [k2, n2 - k2]]
chi2b, pb, _, _ = stats.chi2_contingency(ct2)
r1, r2 = k1 / n1, k2 / n2
se = np.sqrt(r1 * (1 - r1) / n1 + r2 * (1 - r2) / n2)
out["repeat"] = dict(late_customers=n1, late_repeat=k1, late_pct=round(r1 * 100, 2),
                     ontime_customers=n2, ontime_repeat=k2, ontime_pct=round(r2 * 100, 2),
                     diff_pp=round((r1 - r2) * 100, 2),
                     diff_ci_pp=[round((r1 - r2 - 1.96 * se) * 100, 2), round((r1 - r2 + 1.96 * se) * 100, 2)],
                     chi2=round(float(chi2b), 2), p=round(float(pb), 4))

# what an honest promise would cost: the days you would have to promise to hold
# late rates at 10% or 5% in each state, against what is promised today
trade = []
for state, g in df.groupby("customer_state"):
    if len(g) < 500:
        continue
    promised = g.promised_days.median()
    trade.append(dict(state=state, orders=int(len(g)),
                      promised_today=int(promised),
                      late_pct_today=round(float(g.late.mean() * 100), 2),
                      promise_for_10pct_late=int(g.actual_days.quantile(0.90)),
                      promise_for_5pct_late=int(g.actual_days.quantile(0.95)),
                      extra_days_for_5pct=int(g.actual_days.quantile(0.95) - promised)))
pd.DataFrame(trade).sort_values("late_pct_today", ascending=False).to_csv(
    ROOT / "analysis/results/state_promise_tradeoff.csv", index=False)

dam = df.groupby("customer_state").agg(orders=("order_id", "size"),
                                       late=("late", "sum"),
                                       very_late=("very_late", "sum"))
dam["late_pct"] = dam.late / dam.orders * 100
dam = dam.sort_values("late", ascending=False).head(8)
out["worst_states_by_volume_of_late_orders"] = dam.round(2).to_dict(orient="index")

with open(ROOT / "analysis/results/stats.json", "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps(out, indent=2))
