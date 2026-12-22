-- Applied at every start of Gaia, so every statement can be repeated.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SEQUENCE IF NOT EXISTS change_seq;

-- The current state of every entry. seq grows with every change: a device asks
-- for everything above the last one it has seen.
CREATE TABLE IF NOT EXISTS record (
    kind       text NOT NULL,
    key        text NOT NULL,
    data       jsonb NOT NULL,
    visibility text NOT NULL DEFAULT 'cloud' CHECK (visibility IN ('cloud', 'local')),
    seq        bigint NOT NULL UNIQUE,
    device     text NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, key)
);

-- Every version that ever was: nothing is overwritten without a trace,
-- except what the user wants forgotten.
CREATE TABLE IF NOT EXISTS record_version (
    seq        bigint PRIMARY KEY,
    kind       text NOT NULL,
    key        text NOT NULL,
    data       jsonb NOT NULL,
    device     text NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT now()
);

-- Search index, can be rebuilt from record at any time.
CREATE TABLE IF NOT EXISTS chunk (
    kind       text NOT NULL,
    key        text NOT NULL,
    n          int NOT NULL,
    seq        bigint NOT NULL,
    visibility text NOT NULL,
    title      text NOT NULL,
    body       text NOT NULL,
    written_at text NOT NULL,
    embedding  vector(768) NOT NULL,
    PRIMARY KEY (kind, key, n),
    FOREIGN KEY (kind, key) REFERENCES record ON DELETE CASCADE
);
-- The words of a piece, for names, codes and terms that vectors blur.
-- Generated as the last column, so the INSERT with nine values stays as it is.
ALTER TABLE chunk ADD COLUMN IF NOT EXISTS words tsvector
    GENERATED ALWAYS AS (to_tsvector('german', title || ' ' || body)) STORED;
CREATE INDEX IF NOT EXISTS chunk_words ON chunk USING gin (words);

CREATE TABLE IF NOT EXISTS device (
    name       text PRIMARY KEY,
    token_hash text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_seen  timestamptz
);

CREATE TABLE IF NOT EXISTS access_log (
    id     bigserial PRIMARY KEY,
    at     timestamptz NOT NULL DEFAULT now(),
    device text NOT NULL,
    action text NOT NULL,
    detail jsonb NOT NULL
);

-- Which chat version the local model has already filtered into proposals and knowledge.
CREATE TABLE IF NOT EXISTS chat_scan (
    key text PRIMARY KEY,
    seq bigint NOT NULL
);

-- Which sentences the user's LLM has already been asked about, see src/gaia/patterns.py. One row.
CREATE TABLE IF NOT EXISTS learn_state (
    one        boolean PRIMARY KEY DEFAULT true CHECK (one),
    seen       text[] NOT NULL DEFAULT '{}',
    claimed_at timestamptz,
    asked_at   timestamptz
);
INSERT INTO learn_state DEFAULT VALUES ON CONFLICT DO NOTHING;

-- What Gaia did by itself and why, see src/gaia/runs.py. Keys only, no contents.
CREATE TABLE IF NOT EXISTS run_log (
    id     bigserial PRIMARY KEY,
    at     timestamptz NOT NULL DEFAULT now(),
    step   text NOT NULL,
    kind   text NOT NULL,
    key    text NOT NULL,
    seq    bigint,
    model  text NOT NULL,
    ms     int,
    ok     boolean NOT NULL,
    detail jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS run_log_entry ON run_log (kind, key);
CREATE INDEX IF NOT EXISTS run_log_at ON run_log (at);

-- Devices work with this role. The database itself hides "local" entries from it.
DO $$ BEGIN CREATE ROLE iris_device NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
GRANT USAGE ON SEQUENCE change_seq, access_log_id_seq TO iris_device;
GRANT SELECT ON SEQUENCE change_seq TO iris_device;
GRANT SELECT, INSERT, UPDATE ON record TO iris_device;
GRANT SELECT ON chunk TO iris_device;
GRANT INSERT ON record_version, access_log TO iris_device;
GRANT DELETE, SELECT (kind, key) ON record_version TO iris_device;
ALTER TABLE record ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunk ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS device_access ON record;
CREATE POLICY device_access ON record TO iris_device USING (visibility = 'cloud') WITH CHECK (visibility = 'cloud');
DROP POLICY IF EXISTS device_access ON chunk;
CREATE POLICY device_access ON chunk TO iris_device USING (visibility = 'cloud');
