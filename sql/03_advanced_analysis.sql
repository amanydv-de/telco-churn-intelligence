-- Q12. Customer value quartiles with NTILE, and churn within each quartile
WITH q AS (
    SELECT *, NTILE(4) OVER (ORDER BY MonthlyCharges) AS charge_quartile
    FROM vw_churn_features
)
SELECT charge_quartile,
       ROUND(MIN(MonthlyCharges), 2) AS min_charge,
       ROUND(MAX(MonthlyCharges), 2) AS max_charge,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM q
GROUP BY charge_quartile
ORDER BY charge_quartile;

-- Q13. Who should retention call FIRST? Active, high-risk, high-value customers.
--      Priority = risk_score x MonthlyCharges
SELECT customerID, Contract, InternetService, PaymentMethod, tenure,
       MonthlyCharges, risk_score,
       ROUND(risk_score * MonthlyCharges, 1) AS priority_index
FROM vw_churn_features
WHERE churn_flag = 0 AND risk_segment = 'High Risk'
ORDER BY priority_index DESC
LIMIT 15;

-- Q14. Validate your Power BI risk score (0-6): does a higher score really mean more churn?
SELECT risk_score,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
GROUP BY risk_score
ORDER BY risk_score;

-- Q15. Kaplan-Meier style survival curve in pure SQL, by contract.
--      At each tenure month t: at_risk = customers with tenure >= t, events = churners leaving at t.
--      survival(t) = product over s<=t of (1 - events/at_risk), computed as EXP(SUM(LN(...))).
--      In PostgreSQL this is identical (EXP / LN / SUM OVER). Showing milestone months only.
WITH months AS (
    SELECT DISTINCT tenure AS t FROM vw_churn_features WHERE tenure > 0
),
km AS (
    SELECT c.Contract, m.t,
           (SELECT COUNT(*) FROM vw_churn_features f
             WHERE f.Contract = c.Contract AND f.tenure >= m.t) AS at_risk,
           (SELECT COUNT(*) FROM vw_churn_features f
             WHERE f.Contract = c.Contract AND f.tenure = m.t AND f.churn_flag = 1) AS events
    FROM (SELECT DISTINCT Contract FROM vw_churn_features) c
    CROSS JOIN months m
),
surv AS (
    SELECT Contract, t,
           EXP(SUM(LN(1.0 - 1.0 * events / at_risk))
               OVER (PARTITION BY Contract ORDER BY t
                     ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)) AS survival
    FROM km
    WHERE at_risk > 0
)
SELECT Contract,
       MAX(CASE WHEN t = 6  THEN ROUND(survival, 3) END) AS surv_6m,
       MAX(CASE WHEN t = 12 THEN ROUND(survival, 3) END) AS surv_12m,
       MAX(CASE WHEN t = 24 THEN ROUND(survival, 3) END) AS surv_24m,
       MAX(CASE WHEN t = 48 THEN ROUND(survival, 3) END) AS surv_48m,
       MAX(CASE WHEN t = 72 THEN ROUND(survival, 3) END) AS surv_72m
FROM surv
GROUP BY Contract;

-- Q16. First-year danger zone: which tenure MONTHS (1-12) lose the most customers?
SELECT tenure AS month_of_life,
       COUNT(*) AS customers_leaving,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_first_year_churn
FROM vw_churn_features
WHERE churn_flag = 1 AND tenure BETWEEN 1 AND 12
GROUP BY tenure
ORDER BY tenure;

-- Q17. Validate the three Risk Segments: size, churn rate, and share of all churners and revenue lost
SELECT risk_segment,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct,
       ROUND(100.0 * SUM(churn_flag) / SUM(SUM(churn_flag)) OVER (), 1) AS pct_of_all_churners,
       ROUND(SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END), 0) AS monthly_revenue_lost
FROM vw_churn_features
GROUP BY risk_segment
ORDER BY churn_rate_pct DESC;

-- Q18. Charge band x customer type (senior vs non-senior): where is churn concentrated?
SELECT charge_band, customer_type,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
GROUP BY charge_band, customer_type
ORDER BY churn_rate_pct DESC;

--Q19. revenue at stake in active customers, by risk segment
WITH seg AS (
    SELECT risk_segment,
           AVG(churn_flag) AS churn_rate,
           SUM(CASE WHEN churn_flag = 0 THEN 1 ELSE 0 END) AS active_customers,
           SUM(CASE WHEN churn_flag = 0 THEN MonthlyCharges ELSE 0 END) AS active_monthly_revenue
    FROM vw_churn_features
    GROUP BY risk_segment
)
SELECT risk_segment,
       active_customers,
       ROUND(active_monthly_revenue, 0) AS active_monthly_revenue,
       ROUND(100.0 * churn_rate, 1) AS historical_churn_rate_pct,
       ROUND(active_monthly_revenue * churn_rate, 0) AS expected_monthly_loss
FROM seg
ORDER BY expected_monthly_loss DESC;

--Q20. payment method within each contract type
SELECT Contract, PaymentMethod,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct,
       ROUND(100.0 * AVG(churn_flag)
             - 100.0 * SUM(SUM(churn_flag)) OVER (PARTITION BY Contract)
                     / SUM(COUNT(*)) OVER (PARTITION BY Contract), 1) AS vs_contract_avg_pts
FROM vw_churn_features
GROUP BY Contract, PaymentMethod
ORDER BY Contract, churn_rate_pct DESC;

--Q21. fibre vs DSL on price, add-ons and churn
SELECT InternetService, Contract,
       COUNT(*) AS customers,
       ROUND(AVG(MonthlyCharges), 2) AS avg_monthly_charge,
       ROUND(AVG(num_addons), 2) AS avg_addons,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
WHERE InternetService <> 'No'
GROUP BY InternetService, Contract
ORDER BY Contract, InternetService;

--Q21(PART 2). fibre vs DSL inside the same price band (month-to-month only)
SELECT charge_band, InternetService,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
WHERE InternetService <> 'No' AND Contract = 'Month-to-month'
GROUP BY charge_band, InternetService
ORDER BY charge_band, InternetService;

--Q22.strategy sizing, one row per recommended action
WITH grp AS (
    SELECT 'A. Contract upgrade: month-to-month, first 12 months' AS action, customerID, MonthlyCharges, churn_flag
      FROM vw_churn_features WHERE Contract = 'Month-to-month' AND tenure <= 12
    UNION ALL
    SELECT 'B. Tech support bundle: internet customers without it', customerID, MonthlyCharges, churn_flag
      FROM vw_churn_features WHERE InternetService <> 'No' AND TechSupport = 'No'
    UNION ALL
    SELECT 'C. Autopay credit: electronic-check customers', customerID, MonthlyCharges, churn_flag
      FROM vw_churn_features WHERE PaymentMethod = 'Electronic check'
    UNION ALL
    SELECT 'D. Fibre review: fibre-optic customers', customerID, MonthlyCharges, churn_flag
      FROM vw_churn_features WHERE InternetService = 'Fiber optic'
    UNION ALL
    SELECT 'E. Call list: High Risk segment', customerID, MonthlyCharges, churn_flag
      FROM vw_churn_features WHERE risk_segment = 'High Risk'
),
sized AS (
    SELECT action,
           COUNT(*) AS customers,
           AVG(churn_flag) AS churn_rate,
           SUM(CASE WHEN churn_flag = 0 THEN MonthlyCharges ELSE 0 END) AS active_monthly_rev
    FROM grp
    GROUP BY action
)
SELECT action,
       customers,
       ROUND(100.0 * churn_rate, 1) AS churn_rate_pct,
       ROUND(active_monthly_rev, 0) AS active_monthly_rev,
       ROUND(active_monthly_rev * churn_rate, 0) AS expected_loss,
       ROUND(active_monthly_rev * churn_rate * 0.10, 0) AS saved_at_10pct,
       ROUND(active_monthly_rev * churn_rate * 0.20, 0) AS saved_at_20pct,
       ROUND(active_monthly_rev * churn_rate * 0.30, 0) AS saved_at_30pct
FROM sized
ORDER BY expected_loss DESC;






