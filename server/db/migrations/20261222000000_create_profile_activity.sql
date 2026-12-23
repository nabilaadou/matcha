-- migrate:up
ALTER TABLE sessions ADD COLUMN last_seen_at timestamptz;
CREATE TABLE profile_activity (
    actor_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('view', 'like', 'block', 'report')),
    happened_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (actor_id, target_id, kind),
    CHECK (actor_id <> target_id)
);
CREATE INDEX profile_activity_incoming ON profile_activity (target_id, kind, happened_at DESC, actor_id);

-- migrate:down
DROP TABLE profile_activity;
ALTER TABLE sessions DROP COLUMN last_seen_at;
