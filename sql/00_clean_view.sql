-- Table `telco` is the raw CSV loaded as-is (TotalCharges arrives as text).
-- This view is the single clean source for SQL analysis, Python and Power BI.
-- Written in standard SQL. Tested on both SQLite and PostgreSQL 16.
DROP VIEW IF EXISTS vw_churn_features;

CREATE VIEW vw_churn_features AS
SELECT
    customerID,
    gender,
    SeniorCitizen,
    Partner,
    Dependents,
    tenure,
    PhoneService,
    MultipleLines,
    InternetService,
    OnlineSecurity,
    OnlineBackup,
    DeviceProtection,
    TechSupport,
    StreamingTV,
    StreamingMovies,
    Contract,
    PaperlessBilling,
    PaymentMethod,
    MonthlyCharges,
    -- 11 brand-new customers (tenure = 0) have a blank TotalCharges: treat as 0
    CASE WHEN TRIM(TotalCharges) = '' THEN 0.0 ELSE CAST(TotalCharges AS NUMERIC) END AS TotalCharges,
    CASE WHEN Churn = 'Yes' THEN 1 ELSE 0 END AS churn_flag,
    CASE
        WHEN tenure <= 12 THEN '0-12 months'
        WHEN tenure <= 24 THEN '13-24 months'
        WHEN tenure <= 48 THEN '25-48 months'
        ELSE '49+ months'
    END AS tenure_group,
    CASE WHEN tenure <= 12 THEN 1 WHEN tenure <= 24 THEN 2 WHEN tenure <= 48 THEN 3 ELSE 4 END AS tenure_group_order,
    CASE WHEN MonthlyCharges < 35 THEN 'Low (<35)' WHEN MonthlyCharges < 70 THEN 'Medium (35-70)' ELSE 'High (70+)' END AS charge_band,
    CASE WHEN SeniorCitizen = 1 THEN 'Senior' ELSE 'Non-Senior' END AS customer_type,
    tenure * MonthlyCharges AS clv,
    -- number of paid add-on services (security, backup, protection, support, streaming)
    (CASE WHEN OnlineSecurity = 'Yes' THEN 1 ELSE 0 END) + (CASE WHEN OnlineBackup = 'Yes' THEN 1 ELSE 0 END)
      + (CASE WHEN DeviceProtection = 'Yes' THEN 1 ELSE 0 END) + (CASE WHEN TechSupport = 'Yes' THEN 1 ELSE 0 END)
      + (CASE WHEN StreamingTV = 'Yes' THEN 1 ELSE 0 END) + (CASE WHEN StreamingMovies = 'Yes' THEN 1 ELSE 0 END) AS num_addons,
    CASE WHEN PaymentMethod LIKE '%automatic%' THEN 1 ELSE 0 END AS is_autopay,
    -- Risk score exactly as in the Power BI report (0-6)
    (CASE WHEN Contract = 'Month-to-month' THEN 2 ELSE 0 END)
      + (CASE WHEN tenure <= 12 THEN 2 ELSE 0 END)
      + (CASE WHEN InternetService = 'Fiber optic' THEN 1 ELSE 0 END)
      + (CASE WHEN TechSupport = 'No' THEN 1 ELSE 0 END) AS risk_score,
    CASE WHEN (CASE WHEN Contract = 'Month-to-month' THEN 2 ELSE 0 END) + (CASE WHEN tenure <= 12 THEN 2 ELSE 0 END)
              + (CASE WHEN InternetService = 'Fiber optic' THEN 1 ELSE 0 END) + (CASE WHEN TechSupport = 'No' THEN 1 ELSE 0 END) >= 5 THEN 'High Risk'
         WHEN (CASE WHEN Contract = 'Month-to-month' THEN 2 ELSE 0 END) + (CASE WHEN tenure <= 12 THEN 2 ELSE 0 END)
              + (CASE WHEN InternetService = 'Fiber optic' THEN 1 ELSE 0 END) + (CASE WHEN TechSupport = 'No' THEN 1 ELSE 0 END) >= 3 THEN 'Medium Risk'
         ELSE 'Low Risk' END AS risk_segment
FROM telco;
