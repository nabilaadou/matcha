-- migrate:up
CREATE TABLE profile_pictures (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    is_profile_picture boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX profile_pictures_owner ON profile_pictures(user_id);
CREATE UNIQUE INDEX profile_pictures_primary ON profile_pictures(user_id) WHERE is_profile_picture;

-- migrate:down
DROP TABLE profile_pictures;
