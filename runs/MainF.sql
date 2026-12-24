BEGIN TRANSACTION;
CREATE TABLE event (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), seq INTEGER NOT NULL, turn INTEGER NOT NULL,
    type TEXT NOT NULL, payload_json TEXT NOT NULL, PRIMARY KEY (timeline_id, seq)
);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO "meta" VALUES('schema_version','4');
CREATE TABLE rng_checkpoint (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), turn INTEGER NOT NULL, stream TEXT NOT NULL,
    state TEXT NOT NULL, PRIMARY KEY (timeline_id, turn, stream)
);
CREATE TABLE snapshot (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), turn INTEGER NOT NULL, state_json TEXT NOT NULL,
    PRIMARY KEY (timeline_id, turn)
);
CREATE TABLE summary (
    timeline_id TEXT NOT NULL REFERENCES timeline(id),
    level TEXT NOT NULL CHECK (level IN ('scene', 'chapter')),
    span_start INTEGER NOT NULL, span_end INTEGER NOT NULL, text TEXT NOT NULL
);
CREATE TABLE timeline (
    id TEXT PRIMARY KEY, parent_id TEXT, fork_turn INTEGER, seed INTEGER NOT NULL,
    rng_state TEXT NOT NULL, rules_version TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE turn (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), turn INTEGER NOT NULL, player_input TEXT NOT NULL,
    narration TEXT NOT NULL, is_fallback INTEGER NOT NULL DEFAULT 0, tokens_in INTEGER, tokens_cached INTEGER,
    tokens_out INTEGER, PRIMARY KEY (timeline_id, turn)
);
CREATE UNIQUE INDEX summary_span ON summary (timeline_id, level, span_start);
COMMIT;
