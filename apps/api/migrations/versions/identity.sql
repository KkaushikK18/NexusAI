CREATE SCHEMA identity;
DO $$ BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='nexus_runtime') THEN
 CREATE ROLE nexus_runtime NOLOGIN;
 END IF;
END $$;
GRANT USAGE ON SCHEMA identity TO nexus_runtime;

CREATE TABLE identity.users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), issuer text NOT NULL, subject text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE (issuer,subject)
);
CREATE TABLE identity.workspaces (
 id uuid PRIMARY KEY, name text NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 100),
 creator uuid NOT NULL REFERENCES identity.users, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE identity.roles (name text PRIMARY KEY);
INSERT INTO identity.roles VALUES ('viewer'),('analyst'),('operator'),('administrator');
CREATE TABLE identity.permissions (name text PRIMARY KEY);
INSERT INTO identity.permissions VALUES ('workspace:read'),('workspace:admin'),('tools:execute_read');
CREATE TABLE identity.role_permissions (
 role text REFERENCES identity.roles, permission text REFERENCES identity.permissions,
 PRIMARY KEY(role,permission)
);
INSERT INTO identity.role_permissions SELECT name,'workspace:read' FROM identity.roles;
INSERT INTO identity.role_permissions SELECT name,'tools:execute_read' FROM identity.roles WHERE name <> 'viewer';
INSERT INTO identity.role_permissions VALUES ('administrator','workspace:admin');
CREATE TABLE identity.workspace_members (
 workspace_id uuid REFERENCES identity.workspaces, user_id uuid REFERENCES identity.users,
 role text NOT NULL REFERENCES identity.roles, PRIMARY KEY(workspace_id,user_id)
);
CREATE INDEX members_by_user ON identity.workspace_members(user_id,workspace_id);
CREATE FUNCTION identity.actor() RETURNS uuid LANGUAGE sql STABLE AS $$
 SELECT nullif(current_setting('nexus.actor',true),'')::uuid
$$;
CREATE FUNCTION identity.allowed(w uuid, p text) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog AS $$
 SELECT EXISTS (SELECT FROM identity.workspace_members m JOIN identity.role_permissions rp ON rp.role=m.role
 WHERE m.user_id=identity.actor() AND m.workspace_id=w AND rp.permission=p)
$$;
CREATE FUNCTION identity.is_creator(w uuid, u uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog AS $$ SELECT EXISTS (SELECT FROM identity.workspaces WHERE id=w AND creator=u) $$;
ALTER TABLE identity.workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE identity.workspace_members ENABLE ROW LEVEL SECURITY;
CREATE POLICY visible ON identity.workspaces FOR SELECT USING(identity.allowed(id,'workspace:read') OR creator=identity.actor());
CREATE POLICY new_space ON identity.workspaces FOR INSERT WITH CHECK(creator=identity.actor());
CREATE POLICY rename_space ON identity.workspaces FOR UPDATE USING(identity.allowed(id,'workspace:admin'));
CREATE POLICY members ON identity.workspace_members FOR SELECT USING(user_id=identity.actor() OR identity.allowed(workspace_id,'workspace:admin'));
CREATE POLICY add_member ON identity.workspace_members FOR INSERT WITH CHECK(
 identity.allowed(workspace_id,'workspace:admin') OR (user_id=identity.actor() AND role='administrator' AND identity.is_creator(workspace_id,user_id)));
CREATE POLICY change_member ON identity.workspace_members FOR UPDATE USING(identity.allowed(workspace_id,'workspace:admin') AND NOT identity.is_creator(workspace_id,user_id));
CREATE POLICY remove_member ON identity.workspace_members FOR DELETE USING(identity.allowed(workspace_id,'workspace:admin') AND NOT identity.is_creator(workspace_id,user_id));
GRANT SELECT,INSERT ON identity.workspaces,identity.workspace_members TO nexus_runtime;
GRANT UPDATE(name) ON identity.workspaces TO nexus_runtime;
GRANT UPDATE(role),DELETE ON identity.workspace_members TO nexus_runtime;
CREATE FUNCTION identity.resolve_user(i text,s text) RETURNS uuid LANGUAGE sql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog AS $$
 INSERT INTO identity.users(issuer,subject) VALUES(i,s) ON CONFLICT(issuer,subject) DO UPDATE SET subject=excluded.subject RETURNING id
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA identity FROM PUBLIC;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA identity TO nexus_runtime;

