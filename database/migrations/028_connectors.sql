CREATE TABLE connectors (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 provider text NOT NULL,
 generation uuid NOT NULL DEFAULT gen_random_uuid(),
 config_version text NOT NULL,
 granted_by uuid REFERENCES users ON DELETE SET NULL,
 granted_at timestamptz NOT NULL DEFAULT now(),
 revoked_at timestamptz,
 state text NOT NULL DEFAULT 'ready',
 checked_at timestamptz,
 amount integer,
 attempts integer,
 PRIMARY KEY(workspace_id,project_id,provider),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE TABLE deliveries(
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 provider text NOT NULL DEFAULT 'webhook',
 delivery_id uuid NOT NULL,
 received_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,delivery_id),
 FOREIGN KEY(workspace_id,project_id,provider) REFERENCES connectors ON DELETE CASCADE
);
