-- migrate:up
CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text UNIQUE,
    username text UNIQUE,
    first_name text,
    last_name text,
    password_hash text,
    google_subject text UNIQUE,
    email_verified_at timestamptz,
    birth_date date,
    gender text,
    sexual_preference text NOT NULL DEFAULT 'bisexual',
    biography text,
    fame_rating integer NOT NULL DEFAULT 0,
    location_source text,
    location_name text,
    latitude double precision,
    longitude double precision,
    gps_consent_at timestamptz,
    profile_completed_at timestamptz,
    last_seen_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- migrate:down
DROP TABLE users;
