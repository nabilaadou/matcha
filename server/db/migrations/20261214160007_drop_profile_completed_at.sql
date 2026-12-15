-- migrate:up
ALTER TABLE users DROP COLUMN profile_completed_at;

-- migrate:down
ALTER TABLE users ADD COLUMN profile_completed_at timestamptz;
