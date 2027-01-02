CREATE TABLE publications (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 actor uuid REFERENCES users ON DELETE SET NULL,
 path text NOT NULL,
 revision integer NOT NULL,
 repository text NOT NULL,
 repository_id bigint NOT NULL,
 installation bigint NOT NULL,
 base text NOT NULL,
 head text NOT NULL,
 mode text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 approved_at timestamptz,
 state text NOT NULL DEFAULT 'preview',
 commit_sha text,
 pr_number integer,
 remote_id bigint,
 FOREIGN KEY(workspace_id,project_id,path,revision) REFERENCES code_versions ON DELETE CASCADE
);
CREATE UNIQUE INDEX publication_once ON publications(project_id,path,revision,repository_id,base,head)
 WHERE state IN ('publishing','inspect','opened');
