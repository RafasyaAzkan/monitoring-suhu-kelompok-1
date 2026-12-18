CREATE TABLE IF NOT EXISTS workflow_runs (
    run_id INTEGER PRIMARY KEY,
    trigger TEXT NOT NULL CHECK (trigger IN ('startup', 'scheduled', 'manual')),
    status TEXT NOT NULL CHECK (status IN ('running', 'retrying', 'success', 'failed')),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    rows_read INTEGER NOT NULL DEFAULT 0,
    accepted INTEGER NOT NULL DEFAULT 0,
    duplicate INTEGER NOT NULL DEFAULT 0,
    invalid INTEGER NOT NULL DEFAULT 0,
    duration_ms REAL,
    detail TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS batch_files (
    sha256 TEXT PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES workflow_runs(run_id)
);

CREATE TABLE IF NOT EXISTS raw_events (
    raw_id INTEGER PRIMARY KEY,
    source TEXT NOT NULL CHECK (source IN ('batch', 'stream')),
    received_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('pending', 'accepted', 'duplicate', 'invalid')),
    reason TEXT,
    processing_ms REAL,
    run_id INTEGER REFERENCES workflow_runs(run_id),
    csv_line INTEGER
);

CREATE TABLE IF NOT EXISTS measurements (
    event_id TEXT PRIMARY KEY,
    raw_id INTEGER NOT NULL UNIQUE REFERENCES raw_events(raw_id),
    source TEXT NOT NULL CHECK (source IN ('batch', 'stream')),
    room_id TEXT NOT NULL CHECK (room_id = 'R01'),
    observed_at TEXT NOT NULL,
    date_wib TEXT NOT NULL,
    temperature_c REAL NOT NULL CHECK (temperature_c BETWEEN 0 AND 60)
);

CREATE INDEX IF NOT EXISTS ix_measurements_source_time
ON measurements(source, observed_at DESC);
CREATE INDEX IF NOT EXISTS ix_measurements_source_date
ON measurements(source, date_wib);
CREATE INDEX IF NOT EXISTS ix_raw_events_source
ON raw_events(source, raw_id DESC);

CREATE TABLE IF NOT EXISTS daily_summary (
    date_wib TEXT PRIMARY KEY,
    samples INTEGER NOT NULL CHECK (samples > 0),
    avg_c REAL NOT NULL,
    min_c REAL NOT NULL,
    max_c REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS minute_summary (
    minute_wib TEXT PRIMARY KEY,
    samples INTEGER NOT NULL CHECK (samples > 0),
    sum_c REAL NOT NULL,
    min_c REAL NOT NULL,
    max_c REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    notification_id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL UNIQUE REFERENCES workflow_runs(run_id),
    created_at TEXT NOT NULL,
    message TEXT NOT NULL,
    resolved_at TEXT
);

-- Satu penanda untuk rekap harian. Database lama dimulai dari nol agar
-- pembacaan stream yang sudah tersimpan ikut direkap pada eksekusi pertama.
CREATE TABLE IF NOT EXISTS batch_progress (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_raw_id INTEGER NOT NULL CHECK (last_raw_id >= 0),
    run_id INTEGER REFERENCES workflow_runs(run_id)
);
INSERT OR IGNORE INTO batch_progress (id, last_raw_id) VALUES (1, 0);
CREATE INDEX IF NOT EXISTS ix_measurements_day ON measurements(date_wib);
