# %% [markdown]
# # 01 - EDA, hypothesis tests, survival analysis and customer segmentation
# Run from the project root:  python python/01_eda_survival_segments.py
# %%
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import chi2_contingency, mannwhitneyu
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from common import *
style(); pd.set_option("display.width", 200, "display.max_columns", 30)
df = load()
print("Rows:", len(df), "| churn rate:", round(df.churn_flag.mean() * 100, 2), "%")

# %% [markdown]
# ## 1. Which features are statistically associated with churn?
# Chi-square test + Cramer's V (effect size, 0-1) for categorical features,
# Mann-Whitney U for numeric features. Effect size matters more than p-value with 7,000 rows.
# %%
cats = ["gender", "SeniorCitizen", "Partner", "Dependents", "PhoneService", "MultipleLines", "InternetService",
        "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies",
        "Contract", "PaperlessBilling", "PaymentMethod"]
rows = []
for c in cats:
    ct = pd.crosstab(df[c], df.churn_flag)
    chi2, p, _, _ = chi2_contingency(ct)
    v = np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))
    rows.append((c, v, p))
assoc = pd.DataFrame(rows, columns=["feature", "cramers_v", "p_value"]).sort_values("cramers_v", ascending=False)
print(assoc.round(4).to_string(index=False))
for c in ["tenure", "MonthlyCharges", "TotalCharges"]:
    a, b = df.loc[df.churn_flag == 1, c], df.loc[df.churn_flag == 0, c]
    print(f"{c}: median churned={a.median():.1f} vs retained={b.median():.1f}, Mann-Whitney p={mannwhitneyu(a, b).pvalue:.2e}")
assoc.to_csv(os.path.join(OUT, "feature_association.csv"), index=False)

fig, ax = plt.subplots(figsize=(7, 5))
a = assoc.sort_values("cramers_v")
ax.barh(a.feature, a.cramers_v, color=[BLUE if v >= 0.15 else GRAY for v in a.cramers_v], height=0.65)
ax.set_title("Contract, internet type and payment method matter most; gender barely at all")
ax.set_xlabel("Cramer's V vs churn (effect size)"); ax.grid(axis="y", visible=False)
fig.savefig(os.path.join(OUT, "eda_feature_association.png")); plt.close(fig)

# %% [markdown]
# ## 2. Survival analysis (Kaplan-Meier + log-rank) by contract
# Treats `tenure` as time-to-event and `Churn` as the event. Customers still active are censored.
# %%
fig, ax = plt.subplots(figsize=(7.5, 4.6))
cols = {"Month-to-month": ORANGE, "One year": BLUE, "Two year": GREEN}
surv = {}
for k, col in cols.items():
    s = df[df.Contract == k]; t, sv = km(s.tenure, s.churn_flag); surv[k] = (s.tenure.values, s.churn_flag.values)
    ax.step(t, sv, where="post", color=col, lw=2)
    ax.text(t[-1] + 0.8, sv[-1], k, color=INK, va="center", fontsize=9)
    m = np.interp(12, t, sv); print(f"{k}: survival at 12m = {m:.3f}, at 24m = {np.interp(24, t, sv):.3f}")
ax.set_xlim(0, 88); ax.set_ylim(0, 1.02)
ax.set_title("Month-to-month customers fall away fast - half are gone by month 35")
ax.set_xlabel("Tenure (months)"); ax.set_ylabel("Share still subscribed")
fig.savefig(os.path.join(OUT, "survival_by_contract.png")); plt.close(fig)
c, p = logrank(*surv["Month-to-month"], *surv["Two year"]); print(f"Log-rank M2M vs Two year: chi2={c:.1f}, p={p:.2e}")
fiber, dsl = df[df.InternetService == "Fiber optic"], df[df.InternetService == "DSL"]
c, p = logrank(fiber.tenure, fiber.churn_flag, dsl.tenure, dsl.churn_flag); print(f"Log-rank Fiber vs DSL: chi2={c:.1f}, p={p:.2e}")
# Fiber vs DSL within month-to-month only (is fiber itself the problem, or the contract mix?)
m = df[df.Contract == "Month-to-month"]; f, d = m[m.InternetService == "Fiber optic"], m[m.InternetService == "DSL"]
c, p = logrank(f.tenure, f.churn_flag, d.tenure, d.churn_flag); print(f"Log-rank Fiber vs DSL (month-to-month only): chi2={c:.1f}, p={p:.2e}")

# %% [markdown]
# ## 3. Churn by key drivers (two-panel figure)
# %%
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
g = df.groupby("Contract").churn_flag.mean().sort_values() * 100
axes[0].bar(g.index, g.values, color=[GRAY, GRAY, BLUE], width=0.55)
for i, v in enumerate(g.values): axes[0].text(i, v + 1, f"{v:.1f}%", ha="center")
axes[0].set_title("Churn rate by contract"); axes[0].set_ylabel("Churn rate (%)")
g = df.groupby("tenure_group", observed=True).churn_flag.mean() * 100
axes[1].bar(g.index.astype(str), g.values, color=[BLUE, GRAY, GRAY, GRAY], width=0.55)
for i, v in enumerate(g.values): axes[1].text(i, v + 1, f"{v:.1f}%", ha="center")
axes[1].set_title("Churn rate by tenure group")
for a in axes: a.grid(axis="x", visible=False)
fig.savefig(os.path.join(OUT, "churn_by_contract_tenure.png")); plt.close(fig)

# %% [markdown]
# ## 4. Customer segmentation with K-Means
# Behavioural segments (not churn labels) so the business can design different offers per group.
# %%
X = pd.DataFrame({
    "tenure": df.tenure, "monthly": df.MonthlyCharges, "addons": df.num_addons,
    "contract_len": df.Contract.map({"Month-to-month": 0, "One year": 1, "Two year": 2}),
    "fiber": (df.InternetService == "Fiber optic").astype(int), "no_internet": (df.InternetService == "No").astype(int),
    "autopay": df.is_autopay})
Z = StandardScaler().fit_transform(X)
for k in range(3, 7):
    km_ = KMeans(k, n_init=10, random_state=42).fit(Z)
    print(f"k={k} silhouette={silhouette_score(Z, km_.labels_, sample_size=3000, random_state=42):.3f}")
K = 4
df["segment"] = KMeans(K, n_init=10, random_state=42).fit_predict(Z)
prof = df.groupby("segment").agg(customers=("customerID", "count"), avg_tenure=("tenure", "mean"),
        avg_monthly=("MonthlyCharges", "mean"), avg_addons=("num_addons", "mean"),
        pct_m2m=("Contract", lambda s: (s == "Month-to-month").mean() * 100),
        pct_fiber=("InternetService", lambda s: (s == "Fiber optic").mean() * 100),
        pct_no_internet=("InternetService", lambda s: (s == "No").mean() * 100),
        churn_rate_pct=("churn_flag", lambda s: s.mean() * 100)).round(1)
prof["revenue_lost"] = df[df.churn_flag == 1].groupby("segment").MonthlyCharges.sum().round(0)
print(prof.to_string())
prof.to_csv(os.path.join(OUT, "segment_profiles.csv"))
df[["customerID", "segment"]].to_csv(os.path.join(OUT, "customer_segments.csv"), index=False)
