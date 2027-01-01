CREATE TABLE claims (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 notebook_id uuid NOT NULL,
 author uuid REFERENCES users ON DELETE SET NULL,
 statement text NOT NULL CHECK(length(statement) BETWEEN 3 AND 600),
 assessment jsonb NOT NULL CHECK(assessment->>'status' IN ('supported','uncertain','conflict','contradicted')),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (workspace_id,project_id,notebook_id) REFERENCES notebooks(workspace_id,project_id,id) ON DELETE CASCADE,
 UNIQUE (notebook_id,statement)
);
CREATE INDEX claims_recent ON claims(notebook_id,created_at DESC);
