CREATE TABLE schedules (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 revision integer NOT NULL,
 cron text NOT NULL,
 zone text NOT NULL,
 missed text NOT NULL CHECK(missed IN ('skip','once')),
 next_at timestamptz NOT NULL,
 paused boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(workspace_id,project_id,revision) REFERENCES workflow_revisions ON DELETE CASCADE
);
CREATE INDEX schedules_due ON schedules(next_at) WHERE NOT paused;
CREATE TABLE schedule_ticks (
 schedule_id uuid REFERENCES schedules ON DELETE CASCADE,
 due timestamptz,
 result text NOT NULL CHECK(result IN ('dispatched','overlap','missed','permission','invalid')),
 execution_id uuid REFERENCES executions ON DELETE SET NULL,
 PRIMARY KEY(schedule_id,due)
);
