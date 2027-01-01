CREATE TABLE notebooks (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 author uuid REFERENCES users ON DELETE SET NULL,
 focus text NOT NULL CHECK(length(focus) BETWEEN 2 AND 100),
 articles jsonb NOT NULL CHECK(jsonb_array_length(articles) BETWEEN 2 AND 6),
 sample boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE,
 UNIQUE(workspace_id,project_id,id)
);
CREATE INDEX notebook_history ON notebooks(workspace_id,project_id,created_at DESC);
