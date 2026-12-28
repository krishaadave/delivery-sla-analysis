#!/usr/bin/env python3
"""Run every named query in sql/analysis.sql and write one CSV per result."""
import csv, pathlib, re, sqlite3, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "olist.sqlite"
OUT = ROOT / "analysis" / "results"
OUT.mkdir(parents=True, exist_ok=True)

def main():
    if not DB.exists():
        sys.exit("build the database first: python3 analysis/build_db.py")
    sql = (ROOT / "sql" / "analysis.sql").read_text()
    blocks = re.split(r"^-- name: ", sql, flags=re.M)[1:]
    con = sqlite3.connect(DB)
    for block in blocks:
        name, _, body = block.partition("\n")
        name = name.strip()
        t0 = time.time()
        cur = con.execute(body)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        with open(OUT / f"{name}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
        print(f"\n== {name}  ({len(rows)} rows, {time.time() - t0:.2f}s)")
        print(" | ".join(cols))
        for r in rows[:30]:
            print(" | ".join("" if v is None else str(v) for v in r))
    con.close()

if __name__ == "__main__":
    main()
