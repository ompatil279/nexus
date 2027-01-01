CREATE TABLE executions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 revision integer NOT NULL,
 owner_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 model text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 dispatched boolean NOT NULL DEFAULT false,
 status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','waiting','completed','rejected','failed')),
 pending text,
 preview text,
 outputs jsonb NOT NULL DEFAULT '{}',
 FOREIGN KEY(workspace_id,project_id,revision) REFERENCES workflow_revisions ON DELETE CASCADE
);
CREATE UNIQUE INDEX active_execution ON executions(workspace_id,project_id) WHERE status IN ('queued','running','waiting');
CREATE INDEX execution_queue ON executions(created_at) WHERE NOT dispatched;
CREATE TABLE execution_votes (
 execution_id uuid REFERENCES executions ON DELETE CASCADE,
 node text,
 approved boolean NOT NULL,
 reviewer uuid REFERENCES users ON DELETE SET NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(execution_id,node)
);
CREATE TABLE execution_files (
 execution_id uuid REFERENCES executions ON DELETE CASCADE,
 node text,
 content text NOT NULL,
 PRIMARY KEY(execution_id,node)
);
