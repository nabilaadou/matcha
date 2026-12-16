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

INSERT INTO user_locations (user_id, source, name, latitude, longitude, accuracy_m, gps_consent_at)
SELECT id, location_source, location_name, latitude, longitude, location_accuracy_m, gps_consent_at
FROM users
WHERE num_nonnulls(location_source, location_name, latitude, longitude,
                   location_accuracy_m, gps_consent_at) > 0;

ALTER TABLE users
    DROP COLUMN location_source,
    DROP COLUMN location_name,
    DROP COLUMN latitude,
    DROP COLUMN longitude,
    DROP COLUMN location_accuracy_m,
    DROP COLUMN gps_consent_at;

-- migrate:down
ALTER TABLE users
    ADD COLUMN location_source text,
    ADD COLUMN location_name text,
    ADD COLUMN latitude double precision,
    ADD COLUMN longitude double precision,
    ADD COLUMN location_accuracy_m double precision,
    ADD COLUMN gps_consent_at timestamptz;

UPDATE users
SET location_source = location.source,
    location_name = location.name,
    latitude = location.latitude,
    longitude = location.longitude,
    location_accuracy_m = location.accuracy_m,
    gps_consent_at = location.gps_consent_at
FROM user_locations AS location
WHERE users.id = location.user_id;

DROP TABLE user_locations;
