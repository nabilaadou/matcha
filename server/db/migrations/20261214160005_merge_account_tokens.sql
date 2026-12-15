-- migrate:up
CREATE TABLE account_tokens (
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    purpose text NOT NULL,
    email text,
    token_hash bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (user_id, purpose),
    UNIQUE (purpose, token_hash)
);

INSERT INTO account_tokens (user_id, purpose, email, token_hash, created_at, expires_at)
SELECT user_id, 'email_verification', email, token_hash, created_at, expires_at
FROM email_verifications;

INSERT INTO account_tokens (user_id, purpose, token_hash, created_at, expires_at)
SELECT user_id, 'password_reset', token_hash, created_at, expires_at
FROM password_resets;

DROP TABLE email_verifications, password_resets;

-- migrate:down
CREATE TABLE email_verifications (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    email text NOT NULL,
    token_hash bytea NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

CREATE TABLE password_resets (
    user_id uuid PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    token_hash bytea NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

INSERT INTO email_verifications (user_id, email, token_hash, created_at, expires_at)
SELECT user_id, email, token_hash, created_at, expires_at
FROM account_tokens WHERE purpose = 'email_verification';

INSERT INTO password_resets (user_id, token_hash, created_at, expires_at)
SELECT user_id, token_hash, created_at, expires_at
FROM account_tokens WHERE purpose = 'password_reset';

DROP TABLE account_tokens;
