CREATE TABLE projects (
 workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 160),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (workspace_id,id)
);
CREATE INDEX projects_recent ON projects(workspace_id,created_at DESC,id);

CREATE TABLE agents (
 workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
 role text NOT NULL CHECK(length(trim(role)) BETWEEN 1 AND 120),
 PRIMARY KEY(workspace_id,id),
 UNIQUE(workspace_id,name)
);

CREATE TYPE execution_status AS ENUM ('queued','running','paused','completed','failed','cancelled');
CREATE TABLE runs (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 status execution_status NOT NULL DEFAULT 'queued',
 created_at timestamptz NOT NULL DEFAULT now(),
 ended_at timestamptz,
 CHECK (ended_at IS NULL OR ended_at>=created_at),
 CHECK ((status IN ('completed','failed','cancelled')) = (ended_at IS NOT NULL)),
 PRIMARY KEY(workspace_id,project_id,id),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE INDEX runs_status ON runs(workspace_id,status,created_at DESC);

CREATE TABLE tasks (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 run_id uuid NOT NULL,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 agent_id uuid,
 title text NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 240),
 status execution_status NOT NULL DEFAULT 'queued',
 PRIMARY KEY(workspace_id,project_id,run_id,id),
 FOREIGN KEY(workspace_id,project_id,run_id) REFERENCES runs ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,agent_id) REFERENCES agents
);
CREATE INDEX tasks_assigned ON tasks(workspace_id,agent_id,status);

CREATE TABLE run_events (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 run_id uuid NOT NULL,
 sequence bigint NOT NULL CHECK(sequence>0),
 kind text NOT NULL,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,run_id,sequence),
 FOREIGN KEY(workspace_id,project_id,run_id) REFERENCES runs ON DELETE CASCADE
);

CREATE TABLE artifacts (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 run_id uuid NOT NULL,
 task_id uuid NOT NULL,
 id uuid NOT NULL DEFAULT gen_random_uuid(),
 name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 240),
 object_key uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,run_id,task_id,id),
 FOREIGN KEY(workspace_id,project_id,run_id,task_id) REFERENCES tasks ON DELETE CASCADE
);
