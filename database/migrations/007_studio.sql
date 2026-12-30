CREATE TABLE studio_drafts (
 workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 content jsonb NOT NULL CHECK(jsonb_typeof(content)='object'),
 saved_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,user_id)
);
