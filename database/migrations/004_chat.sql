CREATE TABLE conversations (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 PRIMARY KEY(workspace_id,project_id,user_id),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
CREATE TABLE chat_turns (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 user_id uuid NOT NULL,
 id uuid NOT NULL,
 prompt text NOT NULL CHECK(length(prompt) BETWEEN 1 AND 16000),
 reply text NOT NULL DEFAULT '',
 state text NOT NULL CHECK(state IN ('streaming','complete','stopped','failed')),
 attempt int NOT NULL DEFAULT 1 CHECK(attempt>0),
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,user_id,id),
 FOREIGN KEY(workspace_id,project_id,user_id) REFERENCES conversations ON DELETE CASCADE
);
CREATE INDEX chat_recent ON chat_turns(workspace_id,project_id,user_id,created_at DESC);
CREATE UNIQUE INDEX one_active_turn ON chat_turns(workspace_id,project_id,user_id) WHERE state='streaming';
