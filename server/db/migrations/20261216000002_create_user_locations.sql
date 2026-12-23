-- migrate:up
CREATE TABLE user_locations (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    source text,
    name text,
    latitude double precision,
    longitude double precision,
    accuracy_m double precision,
    gps_consent_at timestamptz
);

-- migrate:down
DROP TABLE user_locations;
