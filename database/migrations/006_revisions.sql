CREATE TABLE agent_revisions (
 workspace_id uuid NOT NULL,
 agent_id uuid NOT NULL,
 revision integer NOT NULL CHECK(revision>0),
 definition jsonb NOT NULL CHECK(jsonb_typeof(definition)='object'),
 published_by uuid REFERENCES users ON DELETE SET NULL,
 published_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,agent_id,revision),
 FOREIGN KEY(workspace_id,agent_id) REFERENCES agents ON DELETE CASCADE
);

CREATE TABLE run_agents (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 run_id uuid NOT NULL,
 agent_id uuid NOT NULL,
 revision integer NOT NULL,
 PRIMARY KEY(workspace_id,project_id,run_id,agent_id),
 FOREIGN KEY(workspace_id,project_id,run_id) REFERENCES runs ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,agent_id,revision) REFERENCES agent_revisions DEFERRABLE INITIALLY DEFERRED
);

CREATE FUNCTION reject_revision_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' AND pg_trigger_depth()>1 THEN RETURN OLD; END IF;
 RAISE EXCEPTION 'Agent revisions and run bindings are immutable';
END;
$$;
CREATE TRIGGER immutable_config BEFORE UPDATE OF workspace_id,agent_id,revision,definition,published_at OR DELETE ON agent_revisions
FOR EACH ROW EXECUTE FUNCTION reject_revision_change();
CREATE TRIGGER immutable_assignment BEFORE UPDATE OR DELETE ON run_agents
FOR EACH ROW EXECUTE FUNCTION reject_revision_change();
