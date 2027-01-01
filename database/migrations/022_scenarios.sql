CREATE TABLE scenarios(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 author uuid REFERENCES users ON DELETE SET NULL,
 assumptions jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE INDEX scenario_history ON scenarios(workspace_id,project_id,created_at DESC);
