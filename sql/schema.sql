-- Warehouse tables for the raw (as-received) synthetic data. Meridune Payments (fictional).
-- The "raw" schema keeps data exactly as it arrived, mess included. Cleaning happens in later
-- layers (Phase 2), because finding and fixing that mess is part of what the engine shows.

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS truth;   -- hidden answers, used ONLY to evaluate the engine, never as an input

-- Lead submissions as captured from forms, lists, partners and campaigns. All text, on purpose:
-- casing, aliases and blanks are preserved for the intake/cleaning step to handle.
CREATE TABLE raw.leads (
    lead_id VARCHAR, business_name VARCHAR, vertical VARCHAR, sub_segment VARCHAR, emirate VARCHAR,
    est_monthly_gmv_aed VARCHAR, incumbent_provider VARCHAR, source_channel VARCHAR, partner_id VARCHAR,
    campaign_id VARCHAR, lead_created_date VARCHAR, contact_first_name VARCHAR, contact_last_name VARCHAR,
    contact_role VARCHAR, contact_email VARCHAR, contact_phone VARCHAR
);

-- Rows that could not be read safely: quarantined with the reason, never silently dropped.
CREATE TABLE raw.rejected_rows (
    source_file VARCHAR, line_number INTEGER, reason VARCHAR, raw_line VARCHAR
);

CREATE TABLE raw.contacts (
    contact_id VARCHAR, lead_id VARCHAR, first_name VARCHAR, last_name VARCHAR, role VARCHAR,
    email VARCHAR, phone VARCHAR, is_primary BOOLEAN
);

-- CRM deal export: one row per merchant with the date each lifecycle stage was reached,
-- plus activity signals (evidence) for open deals.
CREATE TABLE raw.deals (
    lead_id VARCHAR, current_stage VARCHAR, status VARCHAR,
    qualified_date DATE, approved_date DATE, signed_date DATE, integrated_date DATE,
    first_transaction_date DATE, repeat_processing_date DATE, lost_date DATE, lost_reason VARCHAR,
    integration_type VARCHAR,
    days_since_last_contact INTEGER, open_kyc_documents INTEGER, pricing_exception_requested BOOLEAN,
    open_integration_tickets INTEGER, risk_review_status VARCHAR, settlement_query_open BOOLEAN,
    rep_logged_blocker VARCHAR
);

CREATE TABLE raw.lifecycle_events (event_id VARCHAR, lead_id VARCHAR, stage VARCHAR, event_date DATE);

CREATE TABLE raw.monthly_processing (
    lead_id VARCHAR, month DATE, gmv_processed_aed DECIMAL(14, 2), transaction_count INTEGER
);

CREATE TABLE raw.acquisition_costs (month DATE, channel VARCHAR, new_leads INTEGER, spend_aed DECIMAL(14, 2));

CREATE TABLE raw.partners (partner_id VARCHAR, partner_name VARCHAR, partner_type VARCHAR, vertical_focus VARCHAR);

CREATE TABLE raw.verticals (
    vertical_key VARCHAR, display_name VARCHAR, sub_segments VARCHAR,
    median_monthly_gmv_aed INTEGER, avg_ticket_aed INTEGER
);

CREATE TABLE raw.blockers (blocker VARCHAR, owner_team VARCHAR, recommended_action VARCHAR, needs_human BOOLEAN);

-- Simulated enrichment source: facts an enrichment step can look up about a lead (labelled simulated).
CREATE TABLE raw.enrichment_source (
    lead_id VARCHAR, branches INTEGER, has_website BOOLEAN, has_online_checkout BOOLEAN,
    years_in_business INTEGER, trade_licence_status VARCHAR
);

CREATE TABLE truth.merchant_truth (
    lead_id VARCHAR, vertical_key VARCHAR, gmv_band VARCHAR, source_key VARCHAR,
    true_stall_state VARCHAR, true_blocker VARCHAR, planted_p_live DOUBLE, churn_month DATE,
    duplicate_of VARCHAR
);

-- Reconciliation result of every load: file rows = loaded + rejected = generator manifest
CREATE TABLE raw.load_audit (
    source_file VARCHAR, file_rows INTEGER, loaded_rows INTEGER, rejected_rows INTEGER,
    manifest_rows INTEGER, reconciled BOOLEAN, loaded_at TIMESTAMP
);
