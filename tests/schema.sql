-- Deliberately invalid inserts must fail at the database boundary.
DO $checks$
DECLARE
 other_ws uuid;
 sample_run runs;
BEGIN
 SELECT id INTO STRICT other_ws FROM workspaces WHERE name='Empty';
 SELECT * INTO STRICT sample_run FROM runs;
 BEGIN
  INSERT INTO runs(workspace_id,project_id) VALUES(other_ws,sample_run.project_id);
  RAISE EXCEPTION 'cross-workspace run accepted';
 EXCEPTION WHEN foreign_key_violation THEN NULL;
 END;
 BEGIN
  INSERT INTO run_events SELECT * FROM run_events;
  RAISE EXCEPTION 'duplicate event accepted';
 EXCEPTION WHEN unique_violation THEN NULL;
 END;
 BEGIN
  UPDATE runs SET status='completed';
  RAISE EXCEPTION 'missing end time accepted';
 EXCEPTION WHEN check_violation THEN NULL;
 END;
 BEGIN
  INSERT INTO agents(workspace_id,name,role) VALUES(other_ws,'Foreign','Review');
  UPDATE tasks SET agent_id=(SELECT id FROM agents WHERE workspace_id=other_ws);
  RAISE EXCEPTION 'cross-workspace assignment accepted';
 EXCEPTION WHEN foreign_key_violation THEN NULL;
 END;
END
$checks$;
