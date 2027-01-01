CREATE TABLE workflow_revisions (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 revision integer NOT NULL CHECK (revision>0),
 author uuid REFERENCES users ON DELETE SET NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 graph jsonb NOT NULL,
 PRIMARY KEY(workspace_id,project_id,revision),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
