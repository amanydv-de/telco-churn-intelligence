"""Shared loading + feature engineering (mirrors sql/00_clean_view.sql)."""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "Telco_Customer_Churn_Dataset.csv")
OUT = os.path.join(ROOT, "outputs")

BLUE, ORANGE, GREEN, GRAY, INK = "#0072B2", "#E69F00", "#009E73", "#9AA0A6", "#222222"

def style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.dpi": 130, "savefig.dpi": 160, "savefig.bbox": "tight",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#BBBBBB", "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK, "axes.grid": True, "grid.color": "#EEEEEE",
        "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlesize": 12,
        "axes.titlelocation": "left", "font.size": 10,
    })

def load():
    df = pd.read_csv(DATA)
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"].str.strip().replace("", np.nan)).fillna(0.0)
    df["churn_flag"] = (df["Churn"] == "Yes").astype(int)
    df["tenure_group"] = pd.cut(df["tenure"], [-1, 12, 24, 48, 999],
                                labels=["0-12 months", "13-24 months", "25-48 months", "49+ months"])
    df["tenure_group_order"] = df["tenure_group"].cat.codes + 1
    addons = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"]
    df["num_addons"] = (df[addons] == "Yes").sum(axis=1)
    df["is_autopay"] = df["PaymentMethod"].str.contains("automatic").astype(int)
    # --- exact re-creation of the Power BI columns (verified: 100% match on all 7,043 rows) ---
    df["risk_score"] = (2 * (df.Contract == "Month-to-month") + 2 * (df.tenure <= 12)
                        + (df.InternetService == "Fiber optic") + (df.TechSupport == "No")).astype(int)   # 0-6
    df["risk_segment"] = pd.cut(df.risk_score, [-1, 2, 4, 6], labels=["Low Risk", "Medium Risk", "High Risk"])
    df["charge_band"] = pd.cut(df.MonthlyCharges, [0, 34.995, 69.995, 999], labels=["Low (<35)", "Medium (35-70)", "High (70+)"])
    df["customer_type"] = np.where(df.SeniorCitizen == 1, "Senior", "Non-Senior")
    df["clv"] = (df.tenure * df.MonthlyCharges).round(2)   # = revenue billed to date, NOT forward-looking value
    return df

def km(durations, events):
    """Kaplan-Meier estimate. Returns (times, survival)."""
    d = np.asarray(durations); e = np.asarray(events)
    times = np.unique(d[d > 0]); s = 1.0; out_t, out_s = [0], [1.0]
    for t in times:
        at_risk = (d >= t).sum(); ev = ((d == t) & (e == 1)).sum()
        s *= 1 - ev / at_risk; out_t.append(t); out_s.append(s)
    return np.array(out_t), np.array(out_s)

def logrank(d1, e1, d2, e2):
    """Two-group log-rank test. Returns (chi2, p)."""
    from scipy.stats import chi2
    d = np.concatenate([d1, d2]); e = np.concatenate([e1, e2]); g = np.r_[np.zeros(len(d1)), np.ones(len(d2))]
    O = E = V = 0.0
    for t in np.unique(d[e == 1]):
        n = (d >= t).sum(); n1 = ((d >= t) & (g == 0)).sum(); dt = ((d == t) & (e == 1)).sum()
        d1t = ((d == t) & (e == 1) & (g == 0)).sum()
        O += d1t; E += dt * n1 / n
        if n > 1: V += dt * (n1 / n) * (1 - n1 / n) * (n - dt) / (n - 1)
    stat = (O - E) ** 2 / V
    return stat, chi2.sf(stat, 1)
