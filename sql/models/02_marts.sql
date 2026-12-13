-- MARTS: one clean merchant table plus the funnel and commercial-metric tables behind the dashboard.
-- Meridune Payments (fictional), synthetic data. Assumptions come from mart.assumptions,
-- which src/pipeline.py writes from src/engine/policy.py.

CREATE SCHEMA IF NOT EXISTS mart;

-- One row per real merchant (duplicates removed), with the simulated enrichment facts and the deal journey
CREATE OR REPLACE TABLE mart.merchants AS
SELECT
    s.lead_id, s.business_name, s.vertical_key, v.display_name AS vertical, s.sub_segment, s.emirate,
    s.est_monthly_gmv_aed, s.gmv_band, s.incumbent_provider, s.source_key, s.partner_id, p.partner_name,
    s.campaign_id, s.lead_created_date, s.contact_first_name, s.contact_last_name, s.contact_role, s.contact_email,
    -- enrichment step (simulated): facts looked up from the synthetic enrichment source
    e.branches, e.has_website, e.has_online_checkout, e.years_in_business, e.trade_licence_status,
    d.current_stage, d.status, d.qualified_date, d.approved_date, d.signed_date, d.integrated_date,
    d.first_transaction_date, d.repeat_processing_date, d.lost_date, d.lost_reason, d.integration_type,
    d.days_since_last_contact, d.open_kyc_documents, d.pricing_exception_requested, d.open_integration_tickets,
    d.risk_review_status, d.settlement_query_open, d.rep_logged_blocker,
    d.first_transaction_date IS NOT NULL AS is_live
FROM staging.leads s
JOIN staging.lead_dedupe x USING (lead_id)
LEFT JOIN raw.deals d USING (lead_id)
LEFT JOIN raw.enrichment_source e USING (lead_id)
LEFT JOIN raw.verticals v ON v.vertical_key = s.vertical_key
LEFT JOIN raw.partners p ON p.partner_id = s.partner_id
WHERE NOT x.is_duplicate;

-- Funnel: merchants that ever reached each stage
CREATE OR REPLACE TABLE mart.funnel AS
SELECT * FROM (VALUES (1, 'Lead'), (2, 'Qualified'), (3, 'Approved'), (4, 'Signed'), (5, 'Integrated'),
                      (6, 'Live (first transaction)'), (7, 'Repeat processing')) AS s(stage_order, stage)
JOIN (
    SELECT 1 AS stage_order, count(*) AS merchants FROM mart.merchants
    UNION ALL SELECT 2, count(qualified_date) FROM mart.merchants
    UNION ALL SELECT 3, count(approved_date) FROM mart.merchants
    UNION ALL SELECT 4, count(signed_date) FROM mart.merchants
    UNION ALL SELECT 5, count(integrated_date) FROM mart.merchants
    UNION ALL SELECT 6, count(first_transaction_date) FROM mart.merchants
    UNION ALL SELECT 7, count(repeat_processing_date) FROM mart.merchants
) USING (stage_order)
ORDER BY stage_order;

-- Conversion by segment (source, vertical, GMV band).
-- "Mature" = qualified at least N days before the as-of date, so recent leads don't drag the rate down.
CREATE OR REPLACE TABLE mart.conversion_by_segment AS
WITH m AS (
    SELECT mm.*,
           mm.qualified_date <= a.as_of_date - a.mature_cohort_days AS mature_qualified
    FROM mart.merchants mm CROSS JOIN mart.assumptions a
),
long AS (
    SELECT 'Source' AS dimension, source_key AS segment, * FROM m
    UNION ALL SELECT 'Vertical', vertical_key, * FROM m
    UNION ALL SELECT 'GMV band', coalesce(gmv_band, 'unknown'), * FROM m
)
SELECT dimension, segment,
       count(*)                                AS leads,
       count(qualified_date)                   AS qualified,
       count(approved_date)                    AS approved,
       count(signed_date)                      AS signed,
       count(integrated_date)                  AS integrated,
       count(first_transaction_date)           AS live,
       count(first_transaction_date)::DOUBLE / count(*)                      AS lead_to_live,
       count(first_transaction_date)::DOUBLE / nullif(count(qualified_date), 0) AS qualified_to_live,
       count(*) FILTER (WHERE mature_qualified AND is_live)::DOUBLE
           / nullif(count(*) FILTER (WHERE mature_qualified), 0)              AS qualified_to_live_mature
FROM long
GROUP BY dimension, segment
ORDER BY dimension, segment;

-- Cohorts: merchants grouped by the month they qualified
CREATE OR REPLACE TABLE mart.cohort_conversion AS
SELECT date_trunc('month', m.qualified_date)::DATE AS qualified_month,
       count(*)                                                     AS qualified,
       count(m.first_transaction_date)                              AS live_to_date,
       count(*) FILTER (WHERE m.first_transaction_date - m.qualified_date <= 90) AS live_within_90_days,
       count(m.first_transaction_date)::DOUBLE / count(*)           AS qualified_to_live,
       max(date_trunc('month', m.qualified_date)::DATE) <= a.as_of_date - a.mature_cohort_days AS is_mature
FROM mart.merchants m CROSS JOIN mart.assumptions a
WHERE m.qualified_date IS NOT NULL
GROUP BY 1, a.as_of_date, a.mature_cohort_days
ORDER BY 1;

-- Time to first transaction (activation speed) by integration type
CREATE OR REPLACE TABLE mart.time_to_live AS
SELECT integration_type,
       count(*)                                                      AS live_merchants,
       median(first_transaction_date - signed_date)                  AS median_days_signed_to_live,
       quantile_cont(first_transaction_date - signed_date, 0.75)     AS p75_days_signed_to_live,
       median(first_transaction_date - qualified_date)               AS median_days_qualified_to_live
FROM mart.merchants
WHERE is_live
GROUP BY ROLLUP (integration_type)
ORDER BY integration_type NULLS LAST;

-- Processing over time: GMV, active merchants and new activations per month
CREATE OR REPLACE TABLE mart.monthly_processing AS
WITH proc AS (
    SELECT p.month, sum(p.gmv_processed_aed)::DOUBLE AS gmv_processed_aed, count(DISTINCT p.lead_id) AS active_merchants
    FROM raw.monthly_processing p JOIN mart.merchants m USING (lead_id) GROUP BY 1
),
acts AS (
    SELECT date_trunc('month', first_transaction_date)::DATE AS month, count(*) AS new_activations
    FROM mart.merchants WHERE is_live GROUP BY 1
)
SELECT coalesce(proc.month, acts.month) AS month,
       coalesce(gmv_processed_aed, 0)  AS gmv_processed_aed,
       coalesce(active_merchants, 0)   AS active_merchants,
       coalesce(new_activations, 0)    AS new_activations,
       coalesce(gmv_processed_aed, 0) * a.net_revenue_margin AS net_revenue_aed
FROM proc FULL OUTER JOIN acts ON proc.month = acts.month
CROSS JOIN mart.assumptions a
ORDER BY 1;

-- Channel economics: cost per active merchant, GMV, net revenue and contribution to date
CREATE OR REPLACE TABLE mart.channel_economics AS
WITH spend AS (
    SELECT channel AS source_key, sum(spend_aed)::DOUBLE AS spend_aed FROM raw.acquisition_costs GROUP BY 1
),
gmv AS (
    SELECT m.source_key, sum(p.gmv_processed_aed)::DOUBLE AS gmv_processed_aed
    FROM raw.monthly_processing p JOIN mart.merchants m USING (lead_id) GROUP BY 1
),
vol AS (
    SELECT source_key, count(*) AS leads, count(first_transaction_date) AS live FROM mart.merchants GROUP BY 1
)
SELECT vol.source_key, vol.leads, vol.live, spend.spend_aed,
       spend.spend_aed / nullif(vol.live, 0)                                 AS cost_per_active_merchant,
       coalesce(gmv.gmv_processed_aed, 0)                                    AS gmv_processed_aed,
       coalesce(gmv.gmv_processed_aed, 0) * a.net_revenue_margin             AS net_revenue_aed,
       coalesce(gmv.gmv_processed_aed, 0) * a.net_revenue_margin - spend.spend_aed AS contribution_aed
FROM vol
JOIN spend USING (source_key)
LEFT JOIN gmv USING (source_key)
CROSS JOIN mart.assumptions a
ORDER BY cost_per_active_merchant;
