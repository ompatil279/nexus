ALTER TABLE sources
 ADD COLUMN attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0),
 ADD COLUMN retry_at timestamptz NOT NULL DEFAULT now();
