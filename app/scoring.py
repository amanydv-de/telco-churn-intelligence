"""Scoring helper used by the Streamlit app (kept free of streamlit so it can be tested)."""
import os, joblib, numpy as np, pandas as pd

_bundle = joblib.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "churn_model.joblib"))
ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"]

def build_row(c: dict) -> pd.DataFrame:
    r = dict(c)
    r["num_addons"] = sum(r[a] == "Yes" for a in ADDONS)
    r["is_autopay"] = int("automatic" in r["PaymentMethod"])
    r["charge_per_addon"] = r["MonthlyCharges"] / (1 + r["num_addons"])
    r["avg_charge_vs_current"] = 0.0   # unknown for a hypothetical customer: assume billing unchanged
    return pd.DataFrame([r])[_bundle["num"] + _bundle["cat"]]

def score(c: dict) -> dict:
    p = float(_bundle["model"].predict_proba(build_row(c))[0, 1])
    t = _bundle["threshold"]
    tier = "High" if p >= t else "Medium" if p >= t / 2 else "Low"
    return {"probability": p, "tier": tier, "threshold": t}
