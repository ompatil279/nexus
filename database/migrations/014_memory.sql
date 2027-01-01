CREATE TABLE memories (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 kind text NOT NULL CHECK(kind IN ('session','project','preference','agent','episodic','semantic','procedural','organization')),
 content text NOT NULL CHECK(length(trim(content)) BETWEEN 1 AND 600),
 source_id uuid,
 agent_id uuid,
 session_digest bytea REFERENCES sessions ON DELETE CASCADE,
 revision integer NOT NULL DEFAULT 1 CHECK(revision>0),
 consent_at timestamptz NOT NULL DEFAULT now(),
 expires_at timestamptz NOT NULL,
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,project_id,source_id) REFERENCES sources ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,agent_id) REFERENCES agents ON DELETE CASCADE,
 CHECK((kind='session')=(session_digest IS NOT NULL)),
 CHECK((kind='agent')=(agent_id IS NOT NULL)),
 CHECK(kind NOT IN ('organization','preference') OR source_id IS NULL)
);
CREATE INDEX memory_lookup ON memories(workspace_id,owner_id,project_id,expires_at);
CREATE INDEX memory_expiry ON memories(expires_at);
