# Data

The nine CSVs of the Olist public dataset ("Brazilian E-Commerce Public Dataset by Olist"), published on Kaggle and mirrored in Olist's own GitHub repository `olist/work-at-olist-data`.

- Source used: `https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets/<file>.csv`
- Files: orders, order items, payments, order reviews, customers, sellers, products (the geolocation and category-translation files are not needed for this analysis)
- Period: September 2016 to October 2018
- Captured: 28 December 2026

## Checksums

`download.sh` writes the files and prints their sha256 sums. The row counts the analysis expects are:

| Table | Rows |
| --- | --- |
| orders | 99,441 |
| order_items | 112,650 |
| payments | 103,886 |
| reviews | 99,224 |
| customers | 99,441 |
| sellers | 3,095 |
| products | 32,951 |

`analysis/build_db.py` prints the row count it loaded for each table, so a short file shows up immediately rather than as a strange result later.

The SQLite file is built locally and is not committed: it is about 85 MB and is reproducible from the CSVs in under three seconds.
