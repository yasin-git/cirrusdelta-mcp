-- Optional BigQuery Standard SQL. Replace the table name and restrict months.
-- Running this query in your project can incur charges. Export its result to CSV.
WITH lines AS (
  SELECT invoice.month AS invoice_month, currency,
         COALESCE(NULLIF(service.description, ''), 'Unallocated') AS service,
         cost_type AS category, CAST(cost AS NUMERIC) AS cost,
         (SELECT SUM(CAST(c.amount AS NUMERIC)) FROM UNNEST(credits) AS c) AS credit
  FROM `your-project.billing.gcp_billing_export_v1_YOUR_ACCOUNT`
  WHERE invoice.month BETWEEN '202601' AND '202604'
), charges AS (
  SELECT invoice_month, currency, service, category, cost AS amount FROM lines
  UNION ALL
  SELECT invoice_month, currency, service, 'Credit', credit FROM lines WHERE credit IS NOT NULL
)
SELECT invoice_month, currency, service, category, SUM(amount) AS amount
FROM charges GROUP BY invoice_month, currency, service, category
ORDER BY invoice_month, currency, service, category;
