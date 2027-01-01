CREATE TABLE decks(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 scenario_id uuid NOT NULL REFERENCES scenarios ON DELETE CASCADE,
 notebook_id uuid NOT NULL,
 article integer NOT NULL CHECK(article BETWEEN 0 AND 5),
 approved_by uuid REFERENCES users ON DELETE SET NULL,
 approved_at timestamptz NOT NULL DEFAULT now(),
 outline jsonb NOT NULL,
 FOREIGN KEY(workspace_id,project_id,notebook_id) REFERENCES notebooks(workspace_id,project_id,id) ON DELETE CASCADE
);
CREATE INDEX deck_history ON decks(workspace_id,project_id,approved_at DESC);
