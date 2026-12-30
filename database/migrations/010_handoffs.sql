CREATE TABLE handoffs (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 run_id uuid NOT NULL,
 sequence bigint NOT NULL CHECK(sequence>0),
 correlation_id uuid NOT NULL,
 sender uuid NOT NULL,
 recipient uuid NOT NULL,
 artifact_id uuid,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,run_id,sequence),
 UNIQUE(workspace_id,project_id,run_id,correlation_id),
 CHECK (sender<>recipient),
 FOREIGN KEY(workspace_id,project_id,run_id,sender) REFERENCES tasks ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,project_id,run_id,recipient) REFERENCES tasks ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,project_id,run_id,sender,artifact_id) REFERENCES artifacts ON DELETE CASCADE
);
CREATE TABLE team_outbox (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 run_id uuid NOT NULL,
 sequence bigint NOT NULL,
 delivered_at timestamptz,
 PRIMARY KEY(workspace_id,project_id,run_id,sequence),
 FOREIGN KEY(workspace_id,project_id,run_id,sequence) REFERENCES handoffs ON DELETE CASCADE
);
CREATE INDEX pending_team_messages ON team_outbox(workspace_id,project_id,run_id,sequence) WHERE delivered_at IS NULL;
