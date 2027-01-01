CREATE TABLE document_revisions (
 workspace_id uuid NOT NULL,
 project_id uuid NOT NULL,
 document_id uuid NOT NULL,
 revision integer NOT NULL CHECK(revision>0),
 title text NOT NULL CHECK(length(title) BETWEEN 1 AND 100),
 content jsonb NOT NULL,
 author uuid REFERENCES users ON DELETE SET NULL,
 saved_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,project_id,document_id,revision),
 FOREIGN KEY(workspace_id,project_id) REFERENCES projects ON DELETE CASCADE
);
