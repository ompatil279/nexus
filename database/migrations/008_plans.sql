CREATE TABLE project_plans (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 revision integer NOT NULL CHECK(revision>0),
 plan jsonb NOT NULL CHECK(jsonb_typeof(plan)='object'),
 author uuid REFERENCES users ON DELETE SET NULL,
 accepted_by uuid REFERENCES users ON DELETE SET NULL,
 accepted_at timestamptz,
 PRIMARY KEY(workspace_id,project_id,revision),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE TRIGGER plan_history BEFORE UPDATE OF workspace_id,project_id,revision,plan OR DELETE ON project_plans
FOR EACH ROW EXECUTE FUNCTION reject_revision_change();
