# Telco Customer Churn - SQL, Python, Prediction and Power BI

**Business question:** Which customers are leaving, why, what is it costing, and who should the retention team contact first?

Data: Telco Customer Churn (7,043 customers, 26.5% churned, $139k monthly revenue lost). Amounts are in the dataset's currency units (shown as $).

## Headline findings
| Finding | Evidence |
|---|---|
| Contract type is the dominant driver | Month-to-month churn 42.7% vs 11.3% (1-yr) vs 2.8% (2-yr). Month-to-month = 88.6% of all churners |
| One segment drives most of the loss | Month-to-month + electronic check = 55.6% of lost revenue. K-Means segment "fibre, month-to-month, high bill" = 53% churn and 73% of lost revenue |
| The first month is the danger zone | 36.6% of all first-year churners leave in month 1. Tenure 0-12 months churns at 47.4% vs 9.5% for 49+ |
| Add-on services go with retention | Churn falls from 52% (0 add-ons) to 5% (all 6), internet customers only |
| Tech support helps month-to-month customers, barely 1-year ones | 50.4% -> 30.7% vs 14.7% -> 13.6% (so check contract before crediting a service) |
| Your Risk Segments work | High Risk churns at 61.1% (47% of churners), Medium 34.7%, Low 7.0%. Low Risk still holds 12.9% of churners |
| Senior + high bill is the worst pocket | Senior customers paying 70+ churn at 44.4% vs 10.0% for non-senior low-bill customers |
| Gender and phone service do not matter | Cramer's V < 0.012, p > 0.3 |

## Prediction results (hold-out test set, 1,409 customers)
| Model | ROC-AUC | PR-AUC |
|---|---|---|
| Gradient Boosting (best) | 0.842 | 0.652 |
| Logistic Regression | 0.840 | 0.632 |
| Random Forest | 0.838 | 0.647 |
| Your Power BI risk score (0-6) | 0.815 | 0.552 |

- Your 4-factor risk score is already strong: its "High Risk" segment (20% of test customers) catches 46% of churners at 61% precision. The model contacting the same 284 customers catches 50% at 65% precision. The model's real gains are a calibrated probability per customer (needed for ROI) and ranking inside segments.
- The three models are within noise of each other. Logistic regression is almost as good and fully explainable.
- Riskiest 20% of customers (by predicted probability) contain 49.5% of all churners.
- Cost-optimal cutoff = 0.34. Contacting only customers above it reaches 73% of churners at 56% precision.
  Under the assumptions below, net benefit is about $26.0k on the test set vs -$5.1k if everyone were contacted.
- **Assumptions (edit `OFFER_COST`, `SUCCESS`, `HORIZON` in `python/02_model.py`):** $50 per offer, 20% of would-be churners saved, saved customer worth 12 months of MonthlyCharges. These are placeholders, not measured values.

## Structure
```
data/      Telco_Customer_Churn_Dataset.csv
sql/       00_clean_view.sql (single clean feature view), 01-03 analysis queries (19 queries), run_all.py
python/    01_eda_survival_segments.py, 02_model.py, common.py   ("# %%" cells - open in VS Code/Jupyter)
outputs/   charts, model_comparison.csv, feature_importance.csv, segment_profiles.csv, scored_customers.csv
app/       app.py (Streamlit scorer), scoring.py, churn_model.joblib
```
Run: `python sql/run_all.py`, `python python/01_eda_survival_segments.py`, `python python/02_model.py`, `streamlit run app/app.py`.

## Bringing the predictions back into Power BI
1. Get Data -> Text/CSV -> `outputs/scored_customers.csv` (also `customer_segments.csv`).
2. Model view: relate `customerID` one-to-one to your existing table.
3. New visuals: "Top 50 customers to contact" (filter `retention_priority_rank <= 50`), Churn probability by tier, Expected Monthly Revenue at Risk (`SUM(expected_monthly_revenue_at_risk)`), decile or lift page, feature-importance bar from `feature_importance.csv`.
4. Add a What-If parameter (offer cost, success rate) to mirror the ROI logic.
5. Show your Risk Segment next to `predicted_risk_tier`, and a matrix of the two to find customers the rule misses.

## Method notes and limits
- Probabilities in `scored_customers.csv` are out-of-fold (each customer scored by a model that never saw them).
- The data is a single snapshot with no calendar dates. "Revenue at risk" is a model estimate over an unspecified horizon, and the survival curves treat `tenure` as time-to-event.
- Everything here shows association, not causation. Whether an offer actually retains customers needs an A/B test.
- `risk_score`, `risk_segment`, `charge_band`, `customer_type`, `tenure_group` and `clv` were rebuilt from your Excel file and match your columns on all 7,043 rows.
- Your `CLV` = tenure x MonthlyCharges, i.e. revenue billed to date. It is not forward-looking, so it shows the value of customers already lost (41% of it in the 49+ month group) but not who is worth saving. The scored file adds `expected_12m_value_if_retained` for that.
- `app/app.py` was not run here because Streamlit is not installed in this environment. Its scoring function (`app/scoring.py`) was tested directly.

## Resume line
"Built an end-to-end churn analytics solution (SQL, Python, scikit-learn, Power BI): identified a fibre/month-to-month segment driving 73% of lost revenue, built a gradient-boosting model (ROC-AUC 0.84) with a cost-optimised targeting cutoff, and delivered scored customer lists and a risk-scoring app."

## Running in VS Code with PostgreSQL
See the step-by-step guide: install Python + PostgreSQL, create a `churn` database, run `psql -d churn -f sql_postgres/00_create_table_and_load.sql`
(creates and loads the table), then run `sql/00_clean_view.sql` followed by `sql/01..03`. All 19 queries were tested on PostgreSQL 16.
