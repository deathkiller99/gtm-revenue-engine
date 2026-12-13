-- STAGING: clean and dedupe raw leads (CRM hygiene step). Meridune Payments (fictional), synthetic data.
-- Plain words: map every spelling of an emirate, vertical and channel to one standard value, tidy
-- names, emails and phones, then find duplicate submissions of the same merchant.

CREATE SCHEMA IF NOT EXISTS staging;

CREATE OR REPLACE TABLE staging.emirate_map AS
SELECT * FROM (VALUES
    ('dubai', 'Dubai'), ('dxb', 'Dubai'),
    ('abu dhabi', 'Abu Dhabi'), ('abu-dhabi', 'Abu Dhabi'), ('auh', 'Abu Dhabi'),
    ('sharjah', 'Sharjah'), ('shj', 'Sharjah'),
    ('ajman', 'Ajman'),
    ('ras al khaimah', 'Ras Al Khaimah'), ('rak', 'Ras Al Khaimah'),
    ('fujairah', 'Fujairah'), ('fuj', 'Fujairah'),
    ('umm al quwain', 'Umm Al Quwain'), ('uaq', 'Umm Al Quwain')
) AS t(alias, emirate);

CREATE OR REPLACE TABLE staging.vertical_map AS
SELECT * FROM (VALUES
    ('healthcare', 'healthcare'), ('health care', 'healthcare'),
    ('education', 'education'), ('edu', 'education'),
    ('automotive aftermarket', 'automotive_aftermarket'), ('auto aftermarket', 'automotive_aftermarket'),
    ('automotive', 'automotive_aftermarket'),
    ('beauty & wellness', 'beauty_wellness'), ('beauty and wellness', 'beauty_wellness'), ('beauty', 'beauty_wellness'),
    ('retail', 'retail'),
    ('restaurant', 'restaurant'), ('restaurants', 'restaurant'), ('f&b', 'restaurant'),
    ('omnichannel', 'omnichannel'), ('omni-channel', 'omnichannel')
) AS t(alias, vertical_key);

CREATE OR REPLACE TABLE staging.source_map AS
SELECT * FROM (VALUES
    ('inbound', 'inbound'), ('outbound', 'outbound'),
    ('partner referral', 'partner_referral'), ('partner_referral', 'partner_referral'), ('referral', 'partner_referral'),
    ('sector campaign', 'sector_campaign'), ('sector_campaign', 'sector_campaign'), ('campaign', 'sector_campaign')
) AS t(alias, source_key);

CREATE OR REPLACE TABLE staging.leads AS
WITH typed AS (
    SELECT
        l.lead_id,
        regexp_replace(trim(l.business_name), '\s+', ' ', 'g')                      AS business_name,
        lower(trim(l.vertical))                                                      AS vertical_raw,
        l.sub_segment,
        lower(trim(l.emirate))                                                       AS emirate_raw,
        try_cast(l.est_monthly_gmv_aed AS BIGINT)                                    AS est_monthly_gmv_aed,
        nullif(trim(l.incumbent_provider), '')                                       AS incumbent_provider,
        lower(trim(l.source_channel))                                                AS source_raw,
        l.partner_id,
        l.campaign_id,
        coalesce(try_strptime(l.lead_created_date, '%Y-%m-%d'),
                 try_strptime(l.lead_created_date, '%d/%m/%Y'))::DATE               AS lead_created_date,
        trim(l.contact_first_name)                                                   AS contact_first_name,
        trim(l.contact_last_name)                                                    AS contact_last_name,
        nullif(trim(l.contact_role), '')                                             AS contact_role,
        lower(trim(l.contact_email))                                                 AS contact_email,
        regexp_replace(coalesce(l.contact_phone, ''), '[^0-9+]', '', 'g')            AS contact_phone_digits,
        -- name key for matching: lower case, "L.L.C." spelled as "llc" first, then legal suffixes
        -- (FZ-LLC, Trading LLC, LLC) removed and punctuation collapsed
        trim(regexp_replace(
            regexp_replace(
                regexp_replace(lower(l.business_name), 'l\.l\.c\.?', 'llc', 'g'),
                '\b(fz-llc|trading llc|llc)\b', ' ', 'g'),
            '[^a-z0-9]+', ' ', 'g'))                                                 AS name_key
    FROM raw.leads l
)
SELECT
    t.* EXCLUDE (vertical_raw, emirate_raw, source_raw),
    vm.vertical_key,
    em.emirate,
    sm.source_key,
    CASE
        WHEN t.est_monthly_gmv_aed IS NULL THEN NULL
        WHEN t.est_monthly_gmv_aed < 1000000 THEN '0.5-1M'
        WHEN t.est_monthly_gmv_aed < 2500000 THEN '1-2.5M'
        WHEN t.est_monthly_gmv_aed < 5000000 THEN '2.5-5M'
        ELSE '5-10M'
    END AS gmv_band,
    (vm.vertical_key IS NULL OR sm.source_key IS NULL OR (t.emirate_raw IS NOT NULL AND em.emirate IS NULL))
        AS has_unmapped_value
FROM typed t
LEFT JOIN staging.vertical_map vm ON vm.alias = t.vertical_raw
LEFT JOIN staging.emirate_map em  ON em.alias = t.emirate_raw
LEFT JOIN staging.source_map sm   ON sm.alias = t.source_raw;

-- Duplicate detection: same cleaned name AND (same email OR same phone digits).
-- The earliest submission is the master record; later ones point to it.
CREATE OR REPLACE TABLE staging.lead_dedupe AS
WITH pairs AS (
    SELECT a.lead_id, b.lead_id AS earlier_id, b.lead_created_date AS earlier_date
    FROM staging.leads a
    JOIN staging.leads b
      ON a.name_key = b.name_key
     AND a.lead_id <> b.lead_id
     AND (a.contact_email = b.contact_email OR a.contact_phone_digits = b.contact_phone_digits)
     AND (b.lead_created_date < a.lead_created_date
          OR (b.lead_created_date = a.lead_created_date AND b.lead_id < a.lead_id))
),
first_match AS (
    SELECT lead_id, arg_min(earlier_id, earlier_date::VARCHAR || earlier_id) AS master_lead_id
    FROM pairs GROUP BY lead_id
)
SELECT l.lead_id,
       coalesce(f.master_lead_id, l.lead_id) AS master_lead_id,
       f.master_lead_id IS NOT NULL          AS is_duplicate
FROM staging.leads l
LEFT JOIN first_match f USING (lead_id);
