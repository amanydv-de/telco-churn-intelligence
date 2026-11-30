# Telco Customer Churn Intelligence

**[Live demo: try the churn scoring app](https://amanydv-de-telco-churn-intelligence-appapp-zbcvgr.streamlit.app/)**

**Power BI + SQL + Python** | Sample Telco dataset (7,043 customers)

> **Business question:** Which customers are leaving, why, what is it costing, and who should the retention team contact first?

> **Note:** This uses a public *sample* dataset, not a real company's data. It is a single snapshot with no calendar dates, so `tenure` is in months and "churn rate" means the overall share of customers who left. Currency is shown as $. The retention cost figures and the recommended actions are **assumptions and suggestions to test**, not proven results.

## Power BI dashboard (3 pages)

The file is `ChurnAnalysisFinal.pbix`. Every page has slicers for Contract, Tenure Group and Internet Service.

**1. Customer Churn Intelligence Dashboard (overview)**: six KPI cards, churn split, and churn rate by contract, tenure group, payment method and internet service, plus a heatmap of contract by internet service.

![Overview](images/churn_1.png)

**2. Customer Profile**: churn by customer type (senior or not), dependents, partner and gender, with key takeaways.

![Customer Profile](images/churn_2.png)

**3. Risk and Retention Strategy**: churn by risk segment and tech support, a list of the active high-risk customers to target, and recommended actions.

![Risk and Retention Strategy](images/churn_3.png)

**Risk Score (0-6, calculated column):** +2 month-to-month contract, +2 tenure of 12 months or less, +1 fiber optic internet, +1 no tech support. High = 5-6, Medium = 3-4, Low = 0-2.

## Key findings

| Finding | Evidence |
|---|---|
| Overall churn | 1,869 of 7,043 customers left (26.5%), which is $139,131 of monthly revenue lost |
| Contract type is the biggest driver | Churn is 42.7% on month-to-month, 11.3% on one-year and 2.8% on two-year contracts. Month-to-month customers are 88.6% of all churners |
| The first year is the danger zone | Customers with 0-12 months of tenure churn at 47.4%, against 9.5% for 49+ months |
| Fiber and month-to-month is the worst mix | Month-to-month fiber customers churn at 54.6% |
| Payment method | Electronic check customers churn at 45.3%, against 15-19% for the other methods. Within month-to-month contracts they churn at 53.7%, 11 points above that contract's average |
| Tech support | Customers without tech support churn at 41.6%, against 15.2% with it |
| Senior citizens | Seniors churn at 41.7%, against 23.6% for non-seniors |
| The risk score works | High Risk customers churn at 61.1%, Medium at 34.7% and Low at 7.0% |
| Active high-risk customers | 563 active customers are High Risk, with $35,769 in monthly charges |
| One segment drives most of the loss | A K-Means segment of fiber, mostly month-to-month, high-bill customers churns at 53.3% and holds 73% of lost revenue ($101,840 of $139,131) |
| Gender and phone service barely matter | Churn is 26.9% for female and 26.2% for male customers |

*These are associations, not proof of cause. Whether an offer actually retains customers would need an A/B test.*

![Churn by contract and tenure](outputs/churn_by_contract_tenure.png)

## SQL analysis

22 analysis queries in `sql/` (SQLite, also tested on PostgreSQL), built on one clean feature view (`00_clean_view.sql`). They use CTEs, window functions (`NTILE`, `RANK`, `SUM() OVER`), `CASE` logic, `UNION ALL`, a `CROSS JOIN`, and a view. The dataset is a single table, so there are no multi-table joins.

Topics covered: data quality checks, overall churn and revenue lost, churn by contract, tenure, payment method and internet service, rule-based risk segments, customer value quartiles, survival-style retention curves, and sizing of the recommended actions.

I cross-checked the key results against the Power BI dashboard, including the 26.5% churn rate, $139,131 monthly revenue lost, the risk segment churn rates (61.1% / 34.7% / 7.0%), and the 563 active high-risk customers with $35,769 in monthly charges.

Examples of what the queries showed:
- Fiber customers churn more than DSL customers on every contract type, and also within the same price band (a pattern, not proof of cause).
- Medium Risk customers hold the largest estimated monthly loss ($31.3k, against $21.8k for High Risk), because there are many more of them. This is an estimate from historical churn rates.

Run them all with `python sql/run_all.py`.

## Python analysis

`python/01_eda_survival_segments.py`: chi-square tests with Cramer's V, Kaplan-Meier survival curves by contract with log-rank tests, and K-Means customer segments.

| Which columns link to churn | Survival by contract |
|---|---|
| ![Association](outputs/eda_feature_association.png) | ![Survival](outputs/survival_by_contract.png) |

## Prediction model

`python/02_model.py`: three models trained on an 80/20 stratified split, compared with 5-fold cross-validation.

| Model | Test ROC-AUC | Test PR-AUC |
|---|---|---|
| Gradient Boosting | 0.842 | 0.652 |
| Logistic Regression | 0.840 | 0.632 |
| Random Forest | 0.838 | 0.647 |
| My Power BI risk score (0-6) | 0.815 | 0.552 |

![ROC and precision-recall curves](outputs/model_roc_pr.png)

- The three models are close to each other. The simple rule-based risk score already gets most of the value, and the model adds a modest gain.
- The riskiest 20% of customers by predicted probability hold about 49% of all churners.
- Contract and tenure are the features the model relies on most.
- Predicted risk tiers match actual churn: Low 6.2%, Medium 26.4%, High 56.6%.
- Churn probabilities in `outputs/scored_customers.csv` are **out-of-fold**, so no customer is scored by a model that saw them.
- **Cost-based cutoff:** instead of the default 0.5, the cutoff of 0.34 maximises estimated net benefit. It contacts 34% of customers and catches 73% of churners at 56% precision. This rests on **assumed** inputs: a $50 offer cost, 20% of would-be churners saved, and 12 months of revenue per saved customer. Change `OFFER_COST`, `SUCCESS` and `HORIZON` in `python/02_model.py` to test other values.
- Expected monthly revenue at risk among active customers is about $67,158 (a model estimate, different from the $35,769 rule-based figure on the dashboard).

| Lift by decile | What the model relies on |
|---|---|
| ![Lift](outputs/decile_lift.png) | ![Importance](outputs/feature_importance.png) |

## Streamlit scoring app

`app/app.py` scores one hypothetical customer and shows a churn probability, a risk tier and a suggested action. It is a demo.

```
python -m streamlit run app/app.py
```

## Project structure

```
data/      Sample dataset (CSV)
sql/       00_clean_view.sql, analysis queries, run_all.py
python/    01_eda_survival_segments.py, 02_model.py, common.py
outputs/   charts, model results, scored_customers.csv
app/       Streamlit app, scoring.py, saved model
images/    Dashboard screenshots
ChurnAnalysisFinal.pbix   Power BI dashboard
```

## How to run

```
pip install -r requirements.txt
python sql/run_all.py
python python/01_eda_survival_segments.py
python python/02_model.py
python -m streamlit run app/app.py
```
Run every command from the project root.

## Limitations

- Sample dataset, a single snapshot, no dates.
- Retention cost numbers are assumptions.
- The model is only slightly better than the rule-based score.
- Findings show association, not causation.
- The model's predictions are in `outputs/scored_customers.csv` and are not yet part of the Power BI dashboard.

## Tools

Power BI (DAX), SQL (SQLite, PostgreSQL), Python (pandas, scikit-learn, scipy, matplotlib), Streamlit.
