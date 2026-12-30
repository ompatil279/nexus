CREATE TABLE organizations (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80)
);
CREATE TABLE workspaces (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 organization_id uuid NOT NULL REFERENCES organizations ON DELETE CASCADE,
 name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
 UNIQUE(organization_id,name)
);
CREATE TABLE memberships (
 organization_id uuid REFERENCES organizations ON DELETE CASCADE,
 user_id uuid REFERENCES users ON DELETE CASCADE,
 role text NOT NULL CHECK (role IN ('owner','admin','member')),
 PRIMARY KEY (organization_id,user_id)
);
CREATE INDEX member_orgs ON memberships(user_id);
CREATE TABLE invitations (
 digest bytea PRIMARY KEY,
 organization_id uuid NOT NULL REFERENCES organizations ON DELETE CASCADE,
 email text NOT NULL,
 role text NOT NULL CHECK(role IN ('admin','member')),
 issuer uuid NOT NULL REFERENCES users,
 expires_at timestamptz NOT NULL DEFAULT now()+interval '24 hours'
);
CREATE INDEX invite_orgs ON invitations(organization_id);
