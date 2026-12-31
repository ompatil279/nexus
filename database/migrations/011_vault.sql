CREATE TABLE sources (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 name text NOT NULL CHECK(length(name) BETWEEN 1 AND 180),
 version integer NOT NULL CHECK (version>0),
 digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
 bytes integer NOT NULL CHECK (bytes BETWEEN 1 AND 5242880),
 uploader uuid REFERENCES users ON DELETE SET NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 state text NOT NULL DEFAULT 'uploading' CHECK(state IN ('uploading','queued','ready','failed','deleting')),
 failure text,
 pages jsonb,
 PRIMARY KEY (workspace_id, project_id, id),
 FOREIGN KEY (workspace_id,project_id) REFERENCES projects ON DELETE RESTRICT,
 UNIQUE (workspace_id,project_id,name,version),
 UNIQUE (workspace_id,project_id,digest),
 CHECK ((state='ready')=(pages IS NOT NULL))
);
CREATE INDEX sources_jobs ON sources(created_at) WHERE state IN ('queued','uploading','deleting');
