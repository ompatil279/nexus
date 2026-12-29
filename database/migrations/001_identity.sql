CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text UNIQUE NOT NULL CHECK(email=lower(email)),
    password_hash text NOT NULL,
    display_name text CHECK(length(display_name) BETWEEN 1 AND 60),
    focus text CHECK(focus IN ('research','engineering','operations')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE sessions (
    digest bytea PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX sessions_expiry ON sessions(expires_at);
CREATE INDEX sessions_user ON sessions(user_id);
