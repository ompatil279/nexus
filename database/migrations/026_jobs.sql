CREATE TABLE code_jobs(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 path text NOT NULL,
 revision int NOT NULL,
 actor uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 request_id uuid NOT NULL,
 approved_at timestamptz NOT NULL DEFAULT now(),
 started_at timestamptz,
 state text NOT NULL DEFAULT 'queued',
 output text NOT NULL DEFAULT '',
 truncated boolean NOT NULL DEFAULT false,
 exit_code integer,
 UNIQUE(actor,request_id),
 FOREIGN KEY(workspace_id,project_id,path,revision) REFERENCES code_versions ON DELETE CASCADE
);
CREATE INDEX code_queue ON code_jobs(approved_at) WHERE state='queued';
CREATE INDEX code_limits ON code_jobs(workspace_id,project_id,approved_at DESC);
