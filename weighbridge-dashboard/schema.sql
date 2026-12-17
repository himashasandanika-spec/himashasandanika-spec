-- Example schema (demo only).
-- Your real weighbridge system has its own tables; you do NOT need to change them.
-- Instead, edit PURCHASES_QUERY / CONSUMPTION_QUERY in config.py so they return
-- these column names (or map the API's JSON fields in API_FIELD_MAP).

CREATE TABLE IF NOT EXISTS firewood_purchases (
    ticket_no     TEXT PRIMARY KEY,   -- weighbridge slip number
    weigh_time    TEXT NOT NULL,      -- 'YYYY-MM-DD HH:MM:SS'
    vehicle_no    TEXT NOT NULL,      -- e.g. CP KA 2241
    supplier      TEXT NOT NULL,
    wood_type     TEXT NOT NULL,      -- Gliricidia / Mango / Own
    supply_type   TEXT NOT NULL,      -- Long Distance / Short Distance / Own
    net_kg        REAL NOT NULL,      -- net firewood after deductions
    moisture_pct  REAL,               -- moisture % at intake
    amount        REAL NOT NULL,      -- LKR value of the load
    paid_amount   REAL DEFAULT 0,     -- LKR paid so far
    payment_date  TEXT,               -- 'YYYY-MM-DD', NULL if unpaid
    status        TEXT NOT NULL       -- COMPLETED / CANCELLED
);

CREATE TABLE IF NOT EXISTS firewood_consumption (
    cons_date      TEXT PRIMARY KEY,  -- 'YYYY-MM-DD'
    consumption_kg REAL NOT NULL      -- firewood fed to the boiler / plant that day
);
