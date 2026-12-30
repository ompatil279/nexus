-- Synthetic test records only. Run against an isolated database.
DO $fixture$
DECLARE
 org uuid;
 ws uuid;
 project uuid;
 agent uuid;
 run uuid;
 task uuid;
BEGIN
 INSERT INTO organizations(name) VALUES('Fixture studio') RETURNING id INTO org;
 INSERT INTO workspaces(organization_id,name) VALUES(org,'Sample') RETURNING id INTO ws;
 INSERT INTO workspaces(organization_id,name) VALUES(org,'Empty');
 INSERT INTO projects(workspace_id,name) VALUES(ws,'Sample recruitment pilot') RETURNING id INTO project;
 INSERT INTO agents(workspace_id,name,role) VALUES(ws,'Orion','Research') RETURNING id INTO agent;
 INSERT INTO runs(workspace_id,project_id,status) VALUES(ws,project,'running') RETURNING id INTO run;
 INSERT INTO tasks(workspace_id,project_id,run_id,title,status,agent_id)
 VALUES(ws,project,run,'Collect requirements','completed',agent) RETURNING id INTO task;
 INSERT INTO tasks(workspace_id,project_id,run_id,title,status,agent_id)
 VALUES(ws,project,run,'Draft pilot','running',agent);
 INSERT INTO run_events(workspace_id,project_id,run_id,sequence,kind,payload)
 VALUES(ws,project,run,1,'task.completed','{"fixture":true}');
 INSERT INTO artifacts(workspace_id,project_id,run_id,task_id,name)
 VALUES(ws,project,run,task,'Sample requirements (metadata only)');
END
$fixture$;
