CREATE TABLE code_versions (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 path text NOT NULL,
 revision integer NOT NULL CHECK (revision > 0),
 source text NOT NULL,
 author uuid REFERENCES users ON DELETE SET NULL,
 saved_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,path,revision),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE TABLE code_drafts (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 path text NOT NULL,
 revision integer NOT NULL,
 author uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 token uuid NOT NULL DEFAULT gen_random_uuid(),
 source text NOT NULL,
 PRIMARY KEY(workspace_id,project_id,path,author),
 FOREIGN KEY(workspace_id,project_id,path,revision) REFERENCES code_versions ON DELETE CASCADE
);
