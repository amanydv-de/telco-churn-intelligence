# %% [markdown]
# # 02 - Churn prediction, business-cost threshold, explainability, scored output
# Run from the project root:  python python/02_model.py
# %%
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_predict, cross_validate
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.metrics import (roc_auc_score, average_precision_score, roc_curve, precision_recall_curve,
                             precision_score, recall_score, f1_score, confusion_matrix)
from sklearn.inspection import permutation_importance
from common import *
style(); SEED = 42
df = load()

# %% [markdown]
# ## Features
# Only information known BEFORE a customer leaves. `TotalCharges` is dropped: it is almost
# tenure x MonthlyCharges (redundant). The rule-based `risk_score` is kept OUT of the model
# so we can fairly compare it against the model afterwards.
# %%
df["charge_per_addon"] = df.MonthlyCharges / (1 + df.num_addons)
df["avg_charge_vs_current"] = np.where(df.tenure > 0, df.TotalCharges / df.tenure.clip(lower=1), df.MonthlyCharges) - df.MonthlyCharges
num = ["tenure", "MonthlyCharges", "num_addons", "is_autopay", "charge_per_addon", "avg_charge_vs_current", "SeniorCitizen"]
cat = ["gender", "Partner", "Dependents", "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity",
       "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies", "Contract",
       "PaperlessBilling", "PaymentMethod"]
X, y = df[num + cat], df.churn_flag
X_tr, X_te, y_tr, y_te, idx_tr, idx_te = train_test_split(X, y, df.index, test_size=0.2, stratify=y, random_state=SEED)

def pipe(model, scale=False):
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), cat),
                             ("num", StandardScaler() if scale else "passthrough", num)])
    return Pipeline([("pre", pre), ("m", model)])

models = {
    "Logistic Regression": pipe(LogisticRegression(max_iter=2000, C=0.5), scale=True),
    "Random Forest": pipe(RandomForestClassifier(n_estimators=400, min_samples_leaf=5,
                                                 n_jobs=-1, random_state=SEED)),
    "Gradient Boosting": pipe(HistGradientBoostingClassifier(learning_rate=0.05, max_iter=250, max_depth=3,
                                                             l2_regularization=1.0, random_state=SEED)),
}

# %% [markdown]
# ## Model comparison - 5-fold stratified CV on the training set (80%)
# %%
cv = StratifiedKFold(5, shuffle=True, random_state=SEED); res = []
for name, m in models.items():
    r = cross_validate(m, X_tr, y_tr, cv=cv, scoring=["roc_auc", "average_precision", "recall", "precision"], n_jobs=-1)
    res.append(dict(model=name, cv_roc_auc=r["test_roc_auc"].mean(), cv_roc_auc_std=r["test_roc_auc"].std(),
                    cv_pr_auc=r["test_average_precision"].mean(), cv_recall=r["test_recall"].mean(), cv_precision=r["test_precision"].mean()))
cvres = pd.DataFrame(res).round(3); print(cvres.to_string(index=False))
best_name = cvres.sort_values("cv_roc_auc", ascending=False).iloc[0].model
print("\nBest by CV ROC-AUC:", best_name)

# %% [markdown]
# ## Hold-out test set (20%, touched once)
# %%
test_rows, probs = [], {}
for name, m in models.items():
    m.fit(X_tr, y_tr); p = m.predict_proba(X_te)[:, 1]; probs[name] = p; pred = (p >= 0.5).astype(int)
    test_rows.append(dict(model=name, roc_auc=roc_auc_score(y_te, p), pr_auc=average_precision_score(y_te, p),
                          recall=recall_score(y_te, pred), precision=precision_score(y_te, pred), f1=f1_score(y_te, pred)))
base_auc = roc_auc_score(y_te, df.loc[idx_te, "risk_score"]); base_pr = average_precision_score(y_te, df.loc[idx_te, "risk_score"])
test_rows.append(dict(model="Your Power BI risk score (0-6)", roc_auc=base_auc, pr_auc=base_pr, recall=np.nan, precision=np.nan, f1=np.nan))
test = pd.DataFrame(test_rows).round(3); print(test.to_string(index=False))
print(f"No-skill PR-AUC baseline = churn rate = {y_te.mean():.3f}")
test.to_csv(os.path.join(OUT, "model_comparison.csv"), index=False)

# %% [markdown]
# ## Your Power BI "High Risk" segment vs the model at the SAME contact volume
# %%
rb = (df.loc[idx_te, "risk_segment"] == "High Risk").values; k = rb.sum()
top_model = np.zeros(len(p_ := probs["Gradient Boosting"]), bool); top_model[np.argsort(-p_)[:k]] = True
for nm, flag in [("Power BI High Risk rule", rb), ("Model, same number contacted", top_model)]:
    print(f"{nm}: contacts {flag.sum()} ({flag.mean()*100:.0f}%), recall={recall_score(y_te, flag):.2f}, precision={precision_score(y_te, flag):.2f}")

# %% [markdown]
# ## Curves
# %%
cols = {"Logistic Regression": BLUE, "Random Forest": ORANGE, "Gradient Boosting": GREEN}
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
for n, p in probs.items():
    f, t, _ = roc_curve(y_te, p); ax[0].plot(f, t, color=cols[n], lw=2, label=f"{n} ({roc_auc_score(y_te, p):.3f})")
    pr, rc, _ = precision_recall_curve(y_te, p); ax[1].plot(rc, pr, color=cols[n], lw=2, label=n)
ax[0].plot([0, 1], [0, 1], color=GRAY, ls="--"); ax[0].set_title("ROC curve (hold-out test set)")
ax[0].set_xlabel("False positive rate"); ax[0].set_ylabel("True positive rate"); ax[0].legend(frameon=False, loc="lower right")
ax[1].axhline(y_te.mean(), color=GRAY, ls="--"); ax[1].set_title("Precision-recall curve")
ax[1].set_xlabel("Recall"); ax[1].set_ylabel("Precision"); ax[1].legend(frameon=False)
fig.savefig(os.path.join(OUT, "model_roc_pr.png")); plt.close(fig)

# %% [markdown]
# ## Business-cost threshold
# ASSUMPTIONS (edit these - they drive the answer):
# - contacting a customer with a retention offer costs `OFFER_COST` (agent time + discount)
# - the offer works on `SUCCESS` of customers who would otherwise churn
# (models are trained WITHOUT class re-weighting so probabilities stay close to real churn rates)
# - a saved customer is worth `MonthlyCharges x HORIZON` months of revenue
# Net benefit of contacting customer i = p_i x SUCCESS x value_i - OFFER_COST
# %%
OFFER_COST, SUCCESS, HORIZON = 50.0, 0.20, 12
best = models[best_name]; p = probs[best_name]
value = df.loc[idx_te, "MonthlyCharges"].values * HORIZON
ths = np.linspace(0.05, 0.95, 91); nb = []
for t in ths:
    sel = p >= t; nb.append(((y_te.values[sel]) * SUCCESS * value[sel]).sum() - OFFER_COST * sel.sum())
nb = np.array(nb); t_star = ths[nb.argmax()]
all_nb = ((y_te.values) * SUCCESS * value).sum() - OFFER_COST * len(y_te)   # contact everyone
print(f"Best model: {best_name}. Cost-optimal threshold = {t_star:.2f}")
sel = p >= t_star; pred = sel.astype(int)
print(f"At that threshold: contact {sel.sum()} of {len(sel)} customers ({sel.mean()*100:.0f}%), recall={recall_score(y_te, pred):.2f}, precision={precision_score(y_te, pred):.2f}")
print(f"Net benefit (test set): model-targeted = ${nb.max():,.0f} vs contact-everyone = ${all_nb:,.0f} vs do nothing = $0")
print("Confusion matrix [[TN FP],[FN TP]]:", confusion_matrix(y_te, pred).tolist())
fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(ths, nb / 1000, color=BLUE, lw=2); ax.axvline(t_star, color=ORANGE, ls="--"); ax.axhline(0, color=GRAY, lw=1)
ax.text(t_star + 0.01, nb.max() / 1000 * 0.35, f"best cutoff {t_star:.2f}", color=INK)
ax.set_title("Choose the cutoff by money, not by 0.5"); ax.set_xlabel("Churn-probability cutoff for contacting a customer")
ax.set_ylabel("Net benefit, $ thousands (test set)")
fig.savefig(os.path.join(OUT, "threshold_net_benefit.png")); plt.close(fig)

# decile lift
d = pd.DataFrame({"p": p, "y": y_te.values}); d["decile"] = pd.qcut(d.p.rank(method="first", ascending=False), 10, labels=range(1, 11))
lift = d.groupby("decile", observed=True).y.mean() * 100
print("Churn rate by predicted-risk decile (1 = riskiest):", lift.round(1).to_dict())
fig, ax = plt.subplots(figsize=(7, 4)); ax.bar(lift.index.astype(int), lift.values, color=[BLUE if i <= 2 else GRAY for i in lift.index], width=0.65)
ax.axhline(y_te.mean() * 100, color=ORANGE, ls="--"); ax.text(10.4, y_te.mean() * 100 + 1.5, "average", ha="right")
share = d.groupby("decile", observed=True).y.sum().iloc[:2].sum() / d.y.sum() * 100
ax.set_title(f"Riskiest 20% of customers hold {share:.0f}% of all churners")
print(f"Share of all churners in top 2 deciles: {share:.1f}%"); ax.set_xlabel("Predicted-risk decile (1 = riskiest)"); ax.set_ylabel("Actual churn rate (%)")
ax.grid(axis="x", visible=False); fig.savefig(os.path.join(OUT, "decile_lift.png")); plt.close(fig)

# %% [markdown]
# ## Explainability - permutation importance on the raw columns (test set, ROC-AUC drop)
# %%
pi = permutation_importance(best, X_te, y_te, scoring="roc_auc", n_repeats=15, random_state=SEED, n_jobs=-1)
imp = pd.DataFrame({"feature": X_te.columns, "auc_drop": pi.importances_mean, "std": pi.importances_std}).sort_values("auc_drop", ascending=False)
print(imp.head(10).round(4).to_string(index=False)); imp.to_csv(os.path.join(OUT, "feature_importance.csv"), index=False)
top = imp.head(10).iloc[::-1]
fig, ax = plt.subplots(figsize=(7, 4.4)); ax.barh(top.feature, top.auc_drop, xerr=top["std"], color=BLUE, height=0.6, ecolor=GRAY)
ax.set_title("What the model relies on most"); ax.set_xlabel("Drop in ROC-AUC when the column is shuffled"); ax.grid(axis="y", visible=False)
fig.savefig(os.path.join(OUT, "feature_importance.png")); plt.close(fig)

# %% [markdown]
# ## Score every customer (out-of-fold, so no customer is scored by a model that saw them) + save model
# %%
oof = cross_val_predict(models[best_name], X, y, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
scored = df[["customerID", "Contract", "InternetService", "PaymentMethod", "tenure", "MonthlyCharges", "Churn", "risk_score", "risk_segment", "charge_band", "customer_type", "clv"]].copy()
scored["churn_probability"] = oof.round(4)
scored["predicted_risk_tier"] = pd.cut(oof, [-1, t_star / 2, t_star, 2], labels=["Low", "Medium", "High"])
scored["expected_monthly_revenue_at_risk"] = np.where(scored.Churn == "No", (oof * scored.MonthlyCharges).round(2), 0.0)
scored["expected_12m_value_if_retained"] = np.where(scored.Churn == "No", ((1 - oof) * scored.MonthlyCharges * 12).round(2), 0.0)
scored["retention_priority_rank"] = np.nan
act = scored.Churn == "No"
scored.loc[act, "retention_priority_rank"] = (scored.loc[act, "churn_probability"] * scored.loc[act, "MonthlyCharges"]).rank(ascending=False, method="first")
scored.to_csv(os.path.join(OUT, "scored_customers.csv"), index=False)
print("Tier counts (all):", scored.predicted_risk_tier.value_counts().to_dict())
print("Active customers expected monthly revenue at risk: $", round(scored.expected_monthly_revenue_at_risk.sum()))
print("Actual churn rate by predicted tier:", scored.groupby("predicted_risk_tier", observed=True).Churn.apply(lambda s: round((s == "Yes").mean() * 100, 1)).to_dict())
print("Actual monthly revenue lost (churned): $", round(scored.loc[~act, "MonthlyCharges"].sum()))
final = models[best_name].fit(X, y); joblib.dump({"model": final, "num": num, "cat": cat, "threshold": float(t_star), "model_name": best_name},
                                                   os.path.join(ROOT, "app", "churn_model.joblib"))
json.dump({"best_model": best_name, "threshold": float(t_star), "offer_cost": OFFER_COST, "success_rate": SUCCESS, "horizon_months": HORIZON,
           "test_roc_auc": float(test.loc[test.model == best_name, "roc_auc"].iloc[0])}, open(os.path.join(OUT, "model_summary.json"), "w"), indent=2)
