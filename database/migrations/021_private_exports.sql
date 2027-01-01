CREATE TABLE private_exports(
 digest bytea PRIMARY KEY,
 user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 filename text NOT NULL,
 content_type text NOT NULL,
 payload bytea NOT NULL CHECK(octet_length(payload)<=10485760),
 expires_at timestamptz NOT NULL DEFAULT now()+interval '5 minutes',
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE INDEX private_exports_expiry ON private_exports(expires_at);
