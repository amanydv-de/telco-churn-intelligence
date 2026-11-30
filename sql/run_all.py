"""Load the CSV into SQLite and run every .sql file, printing each query's result.
Usage: python sql/run_all.py   (from the project root)"""
import sqlite3, sys, re, glob, os
import pandas as pd

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
con = sqlite3.connect(os.path.join(root, "outputs", "churn.db"))
pd.read_csv(os.path.join(root, "data", "Telco_Customer_Churn_Dataset.csv"), dtype=str).astype(
    {"SeniorCitizen": int, "tenure": int, "MonthlyCharges": float}
).to_sql("telco", con, if_exists="replace", index=False)
pd.set_option("display.width", 200, "display.max_columns", 30)

for path in sorted(glob.glob(os.path.join(root, "sql", "*.sql"))):
    print("=" * 30, os.path.basename(path))
    text = open(path).read()
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        label = re.search(r"--\s*(Q\d+\.[^\n]*)", stmt)
        body = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
        if not body:
            continue
        if body.upper().startswith(("DROP", "CREATE")):
            con.execute(body); continue
        print("\n" + (label.group(1) if label else body[:60]))
        print(pd.read_sql(body, con).to_string(index=False))
