-- Q1. Row count and duplicate customer IDs
SELECT COUNT(*) AS total_rows, COUNT(DISTINCT customerID) AS distinct_ids,
       COUNT(*) - COUNT(DISTINCT customerID) AS duplicate_ids
FROM telco;

-- Q2. Blank or non-numeric TotalCharges (and what kind of customer they are)
SELECT tenure, COUNT(*) AS customers
FROM telco
WHERE TRIM(TotalCharges) = ''
GROUP BY tenure;

-- Q3. Is TotalCharges roughly tenure x MonthlyCharges? Flag big mismatches
SELECT COUNT(*) AS rows_off_by_over_50pct
FROM vw_churn_features
WHERE tenure > 0
  AND ABS(TotalCharges - tenure * MonthlyCharges) > 0.5 * tenure * MonthlyCharges;

-- Q4. Label consistency: "No internet service" must only appear when InternetService = 'No'
SELECT InternetService, OnlineSecurity, COUNT(*) AS customers
FROM telco
GROUP BY InternetService, OnlineSecurity
ORDER BY InternetService, OnlineSecurity;
 