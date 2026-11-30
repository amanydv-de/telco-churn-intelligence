-- Run with psql from the project root:
--   psql -d churn -f sql_postgres/00_create_table_and_load.sql
-- Column names are lowercase because PostgreSQL folds unquoted names to lowercase.
DROP VIEW IF EXISTS vw_churn_features;
DROP TABLE IF EXISTS telco;

CREATE TABLE telco (
    customerid        TEXT PRIMARY KEY,
    gender            TEXT,
    seniorcitizen     INTEGER,
    partner           TEXT,
    dependents        TEXT,
    tenure            INTEGER,
    phoneservice      TEXT,
    multiplelines     TEXT,
    internetservice   TEXT,
    onlinesecurity    TEXT,
    onlinebackup      TEXT,
    deviceprotection  TEXT,
    techsupport       TEXT,
    streamingtv       TEXT,
    streamingmovies   TEXT,
    contract          TEXT,
    paperlessbilling  TEXT,
    paymentmethod     TEXT,
    monthlycharges    NUMERIC(8,2),
    totalcharges      TEXT,      -- kept as text: 11 rows are blank, the view converts it
    churn             TEXT
);

-- \copy is a psql command (client-side, so no server file permissions needed). Must stay on ONE line.
\copy telco FROM 'data/Telco_Customer_Churn_Dataset.csv' WITH (FORMAT csv, HEADER true)

SELECT COUNT(*) AS rows_loaded FROM telco;
