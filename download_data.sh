#!/usr/bin/env bash
# Fetch the Olist CSVs this analysis is built on.
set -euo pipefail
cd "$(dirname "$0")"
BASE="https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets"
FILES=(
  olist_orders_dataset.csv
  olist_order_items_dataset.csv
  olist_order_payments_dataset.csv
  olist_order_reviews_dataset.csv
  olist_customers_dataset.csv
  olist_sellers_dataset.csv
  olist_products_dataset.csv
)
for f in "${FILES[@]}"; do
  curl -sSL "$BASE/$f" -o "$f"
  printf '%-42s %8s rows  sha256 %s\n' "$f" "$(($(wc -l < "$f") - 1))" "$(sha256sum "$f" | cut -c1-16)"
done
