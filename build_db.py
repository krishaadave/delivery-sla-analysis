#!/usr/bin/env python3
"""Load the Olist CSVs into one SQLite file so the analysis runs in SQL."""
import sqlite3, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "olist.sqlite"

TABLES = {
    "orders": ("olist_orders_dataset.csv", ["order_id","customer_id","order_status","order_purchase_timestamp",
        "order_approved_at","order_delivered_carrier_date","order_delivered_customer_date","order_estimated_delivery_date"]),
    "order_items": ("olist_order_items_dataset.csv", ["order_id","order_item_id","product_id","seller_id",
        "shipping_limit_date","price","freight_value"]),
    "payments": ("olist_order_payments_dataset.csv", ["order_id","payment_sequential","payment_type",
        "payment_installments","payment_value"]),
    "reviews": ("olist_order_reviews_dataset.csv", ["review_id","order_id","review_score","review_comment_title",
        "review_comment_message","review_creation_date","review_answer_timestamp"]),
    "customers": ("olist_customers_dataset.csv", ["customer_id","customer_unique_id","customer_zip_code_prefix",
        "customer_city","customer_state"]),
    "sellers": ("olist_sellers_dataset.csv", ["seller_id","seller_zip_code_prefix","seller_city","seller_state"]),
    "products": ("olist_products_dataset.csv", ["product_id","product_category_name","product_name_lenght",
        "product_description_lenght","product_photos_qty","product_weight_g","product_length_cm",
        "product_height_cm","product_width_cm"]),
}

def main():
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    for table, (fname, cols) in TABLES.items():
        path = ROOT / "data" / fname
        if not path.exists():
            sys.exit(f"missing {path}; run data/download.sh first")
        with open(path, newline="", encoding="utf-8") as f:
            header = [c.strip().strip('"') for c in f.readline().strip().split(",")]
        keep = [c for c in cols if c in header]
        con.execute(f"CREATE TABLE {table} ({', '.join(keep)})")
        con.executemany(
            f"INSERT INTO {table} VALUES ({', '.join('?' * len(keep))})",
            _rows(path, header, keep),
        )
        n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {n:,} rows, {len(keep)} columns")
    con.execute("CREATE INDEX idx_orders ON orders(order_id)")
    con.execute("CREATE INDEX idx_items_order ON order_items(order_id)")
    con.execute("CREATE INDEX idx_reviews_order ON reviews(order_id)")
    con.execute("CREATE INDEX idx_customers ON customers(customer_id)")
    con.execute("CREATE INDEX idx_customers_unique ON customers(customer_unique_id)")
    con.execute("CREATE INDEX idx_orders_customer ON orders(customer_id)")
    con.execute("CREATE INDEX idx_items_seller ON order_items(seller_id)")
    con.execute("CREATE INDEX idx_reviews_order2 ON reviews(order_id, review_score)")
    con.commit()
    con.close()

def _rows(path, header, keep):
    import csv
    idx = [header.index(c) for c in keep]
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        next(r)
        # csv.reader already strips the surrounding quotes
        for row in r:
            if len(row) < len(header):
                continue
            yield [row[i] if row[i] != "" else None for i in idx]

if __name__ == "__main__":
    main()
