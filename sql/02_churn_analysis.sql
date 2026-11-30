-- Q5. Headline KPIs
SELECT COUNT(*)                                       AS total_customers,
       SUM(churn_flag)                                AS churned,
       ROUND(100.0 * AVG(churn_flag), 2)              AS churn_rate_pct,
       ROUND(SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges END), 0) AS monthly_revenue_lost,
       ROUND(SUM(CASE WHEN churn_flag = 0 THEN MonthlyCharges END), 0) AS monthly_revenue_retained
FROM vw_churn_features;

-- Q6. Churn by contract, with each contract's share of ALL churners (window function)
SELECT Contract,
       COUNT(*)                                            AS customers,
       SUM(churn_flag)                                     AS churned,
       ROUND(100.0 * AVG(churn_flag), 1)                   AS churn_rate_pct,
       ROUND(100.0 * SUM(churn_flag) / SUM(SUM(churn_flag)) OVER (), 1) AS pct_of_all_churn
FROM vw_churn_features
GROUP BY Contract
ORDER BY churn_rate_pct DESC;

-- Q7. Churn by tenure group
SELECT tenure_group,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct,
       ROUND(AVG(MonthlyCharges), 2)     AS avg_monthly_charge
FROM vw_churn_features
GROUP BY tenure_group
ORDER BY MIN(tenure_group_order);

-- Q8. Contract x Internet service heat-map table (the two strongest drivers together)
SELECT Contract, InternetService,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
GROUP BY Contract, InternetService
ORDER BY churn_rate_pct DESC;

-- Q9. Rank every payment-method x contract segment by monthly revenue lost,
--     with a running cumulative share (Pareto: which few segments cause most of the loss?)
WITH seg AS (
    SELECT PaymentMethod, Contract,
           COUNT(*) AS customers,
           SUM(CASE WHEN churn_flag = 1 THEN MonthlyCharges ELSE 0 END) AS revenue_lost
    FROM vw_churn_features
    GROUP BY PaymentMethod, Contract
)
SELECT RANK() OVER (ORDER BY revenue_lost DESC) AS rnk,
       PaymentMethod, Contract, customers,
       ROUND(revenue_lost, 0) AS revenue_lost,
       ROUND(100.0 * SUM(revenue_lost) OVER (ORDER BY revenue_lost DESC
             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) / SUM(revenue_lost) OVER (), 1) AS cumulative_pct_of_loss
FROM seg
ORDER BY rnk;

-- Q10. Do add-ons protect against churn? Churn rate by number of add-on services (internet customers only)
SELECT num_addons,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
WHERE InternetService <> 'No'
GROUP BY num_addons
ORDER BY num_addons;

-- Q11. Tech support effect, controlling for contract (avoids Simpson's-paradox traps)
SELECT Contract, TechSupport,
       COUNT(*) AS customers,
       ROUND(100.0 * AVG(churn_flag), 1) AS churn_rate_pct
FROM vw_churn_features
WHERE InternetService <> 'No'
GROUP BY Contract, TechSupport
ORDER BY Contract, TechSupport;
