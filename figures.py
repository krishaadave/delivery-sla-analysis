#!/usr/bin/env python3
"""Figures for the delivery SLA readout. Light, print-friendly, SVG out."""
import pathlib, sqlite3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIG = ROOT / "figures"
INK, MUTED, GRID = "#1f2328", "#5b6570", "#e3e6ea"
ACCENT, ACCENT2 = "#5f8a95", "#c69b7b"

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white",
    "font.family": "DejaVu Sans", "font.size": 9,
    "axes.edgecolor": GRID, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False,
})

con = sqlite3.connect(ROOT / "data" / "olist.sqlite")

def save(fig, name):
    for ext in ("svg", "png"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200)
    plt.close(fig)

# 1. late rate by state
st = pd.read_csv(ROOT / "analysis/results/q3_late_rate_by_state.csv").sort_values("late_pct")
fig, ax = plt.subplots(figsize=(6.4, 4.2))
colours = [ACCENT2 if s in ("RJ", "BA", "CE", "MA") else ACCENT for s in st.customer_state]
ax.axvline(6.77, color=INK, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
ax.barh(st.customer_state, st.late_pct, color=colours, height=0.7, zorder=3)
for y, (pct, n) in enumerate(zip(st.late_pct, st.delivered_orders)):
    ax.text(pct + 0.25, y, f"{pct:.1f}%  ({n:,})", va="center", fontsize=7.5, color=MUTED,
            bbox=dict(facecolor="white", edgecolor="none", pad=0.8), zorder=5)
ax.text(6.95, len(st) - 0.35, "national 6.8%", va="top", fontsize=7.5, color=INK)
ax.set_xlim(0, 21)
ax.set_xlabel("Share of delivered orders that arrived after the promised date")
ax.xaxis.grid(True, color=GRID, linewidth=0.8, zorder=0)
ax.set_axisbelow(True)
ax.set_title("Lateness is a state problem, not a national one", loc="left", fontsize=11, color=INK)
fig.tight_layout()
save(fig, "late_rate_by_state")

# 2. reviews by lateness
rv = pd.read_csv(ROOT / "analysis/results/review_by_bucket.csv")
labels = ["Early", "On the\nday", "1-3 days\nlate", "4-7 days\nlate", "8-14 days\nlate", "15+ days\nlate"]
fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.bar(range(len(rv)), rv.low_share, color=[ACCENT, ACCENT, ACCENT2, ACCENT2, ACCENT2, ACCENT2],
       width=0.62, zorder=3)
for i, share in enumerate(rv.low_share):
    ax.text(i, share + 1.8, f"{share:.0f}%", ha="center", fontsize=9, color=INK)
ax.set_xticks(range(len(rv)), labels)
ax.set_ylim(0, 95)
ax.set_ylabel("Share of orders rated 1 or 2 stars")
ax.yaxis.grid(True, color=GRID, linewidth=0.8, zorder=0)
ax.set_axisbelow(True)
ax.set_title("4+ days late: 7 in 10 customers rate 1 or 2 stars", loc="left", fontsize=11, color=INK)
fig.tight_layout()
save(fig, "reviews_by_lateness")

# 3. actual vs promised days
df = pd.read_sql_query("""
SELECT CAST(julianday(date(order_delivered_customer_date)) - julianday(date(order_purchase_timestamp)) AS INTEGER) AS actual_days,
       CAST(julianday(date(order_estimated_delivery_date)) - julianday(date(order_purchase_timestamp)) AS INTEGER) AS promised_days
FROM orders WHERE order_status='delivered' AND order_delivered_customer_date IS NOT NULL
  AND order_estimated_delivery_date IS NOT NULL""", con)
fig, ax = plt.subplots(figsize=(6.4, 3.4))
for col, colour, label in [("actual_days", ACCENT, "Actual delivery days"),
                           ("promised_days", ACCENT2, "Promised delivery days")]:
    v = np.sort(df[col].clip(0, 80).to_numpy())
    ax.plot(v, np.arange(1, len(v) + 1) / len(v) * 100, color=colour, linewidth=1.8, label=label)
ax.axvline(df.actual_days.median(), color=ACCENT, linestyle=":", linewidth=1)
ax.axvline(df.promised_days.median(), color=ACCENT2, linestyle=":", linewidth=1)
ax.annotate("median actual 10 days", xy=(10, 50), xytext=(13, 34), fontsize=7.5, color=ACCENT,
            arrowprops=dict(arrowstyle="-", color=ACCENT, linewidth=0.8))
ax.annotate("median promise 24 days", xy=(24, 50), xytext=(28, 62), fontsize=7.5, color=ACCENT2,
            arrowprops=dict(arrowstyle="-", color=ACCENT2, linewidth=0.8))
ax.set_xlim(0, 80)
ax.set_ylim(0, 100)
ax.set_xlabel("Days from purchase (clipped at 80)")
ax.set_ylabel("Share of orders at or below")
ax.yaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="lower right", fontsize=8)
ax.set_title("The promise already sits at the 91st percentile of actual delivery",
             loc="left", fontsize=11, color=INK)
fig.tight_layout()
save(fig, "promise_vs_actual")

# 4. monthly trend
mo = pd.read_csv(ROOT / "analysis/results/q7_monthly_late_rate.csv")
fig, ax = plt.subplots(figsize=(6.4, 2.9))
ax.plot(mo.month, mo.late_pct, color=ACCENT, linewidth=1.8, marker="o", markersize=3, zorder=3)
for m, v in zip(mo.month, mo.late_pct):
    if v >= 12:
        ax.annotate(f"{v:.1f}%", xy=(m, v), xytext=(0, 7), textcoords="offset points",
                    ha="center", fontsize=7.5, color=INK)
ax.axhline(6.77, color=MUTED, linestyle=(0, (4, 3)), linewidth=1)
ax.set_ylim(0, 22)
ax.set_ylabel("Late share")
ax.set_xlabel("Month of purchase")
plt.setp(ax.get_xticklabels(), rotation=45, ha="right", fontsize=7.5)
ax.yaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
ax.set_title("Late share tracks peak volume", loc="left", fontsize=11, color=INK)
fig.tight_layout()
save(fig, "monthly_late_rate")
print("figures written")
