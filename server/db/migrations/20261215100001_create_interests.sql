-- migrate:up
-- Earlier development databases already have these tables from the profile migration.
CREATE TABLE IF NOT EXISTS interest_tags (
    name text PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS user_interests (
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    tag_name text NOT NULL REFERENCES interest_tags (name),
    PRIMARY KEY (user_id, tag_name)
);

-- migrate:down
DROP TABLE user_interests, interest_tags;
