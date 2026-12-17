-- Example weighbridge schema (demo only).
-- Your real system will have its own tables; you do NOT need to change them.
-- Instead, edit the TICKETS_QUERY in config.py so it returns these column names.

CREATE TABLE IF NOT EXISTS weigh_tickets (
    ticket_no     TEXT PRIMARY KEY,   -- WB ticket / slip number
    vehicle_no    TEXT NOT NULL,      -- e.g. WP LK-4521
    driver        TEXT,
    supplier      TEXT NOT NULL,      -- estate / supplier / dealer
    division      TEXT,               -- estate division / field
    product       TEXT NOT NULL,      -- Green Leaf, Rubber Latex, Coconut, FFB, Fertilizer ...
    direction     TEXT NOT NULL,      -- IN (receipt) / OUT (dispatch)
    first_weight  REAL,               -- kg, first weighing (gross for IN)
    second_weight REAL,               -- kg, second weighing (tare for IN)
    deduction_kg  REAL DEFAULT 0,     -- water / bag / moisture deduction
    time_in       TEXT NOT NULL,      -- ISO datetime 'YYYY-MM-DD HH:MM:SS'
    time_out      TEXT,               -- NULL while vehicle is still on site
    operator      TEXT,
    status        TEXT NOT NULL       -- OPEN / COMPLETED / CANCELLED
);
