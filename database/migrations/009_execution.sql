ALTER TABLE runs ADD COLUMN plan_revision int,
 ADD COLUMN request_key uuid,
 ADD FOREIGN KEY(workspace_id,project_id,plan_revision) REFERENCES project_plans,
 ADD UNIQUE(workspace_id,project_id,request_key);
ALTER TABLE tasks ADD COLUMN step_key text, ADD COLUMN settings jsonb, ADD COLUMN result text,
 ADD UNIQUE(workspace_id,project_id,run_id,step_key);
ALTER TABLE artifacts ADD COLUMN body text, ADD COLUMN effect_key text,
 ADD UNIQUE(workspace_id,project_id,run_id,effect_key);
CREATE INDEX worker_queue ON runs(created_at) WHERE plan_revision IS NOT NULL AND status IN ('queued','running');
