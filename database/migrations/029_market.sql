CREATE TABLE packages (
 workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 role text NOT NULL,
 version integer NOT NULL CHECK(version>0),
 manifest jsonb NOT NULL,
 author uuid REFERENCES users ON DELETE SET NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,role,version)
);
CREATE TRIGGER package_immutable BEFORE UPDATE OF manifest,role,version ON packages FOR EACH ROW EXECUTE FUNCTION reject_revision_change();
CREATE TABLE package_installs (
 workspace_id uuid NOT NULL,
 role text NOT NULL,
 version integer NOT NULL,
 agent_id uuid NOT NULL,
 revision integer NOT NULL,
 installed_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,role,revision),
 FOREIGN KEY(workspace_id,role,version) REFERENCES packages ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,agent_id,revision) REFERENCES agent_revisions ON DELETE CASCADE
);
CREATE TABLE package_ratings(
 workspace_id uuid NOT NULL,
 role text NOT NULL,
 version integer NOT NULL,
 reviewer uuid REFERENCES users ON DELETE CASCADE,
 stars int NOT NULL CHECK(stars BETWEEN 1 AND 5),
 PRIMARY KEY(workspace_id,role,version,reviewer),
 FOREIGN KEY(workspace_id,role,version) REFERENCES packages ON DELETE CASCADE
);
