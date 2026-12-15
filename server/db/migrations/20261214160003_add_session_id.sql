-- migrate:up
ALTER TABLE sessions ADD COLUMN id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid();

-- migrate:down
ALTER TABLE sessions DROP COLUMN id;
