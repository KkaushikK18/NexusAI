from alembic import op

revision = "019"
down_revision = "018"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE identity.workspace_invites (
            digest text PRIMARY KEY CHECK(length(digest)=64),
            workspace_id uuid NOT NULL REFERENCES identity.workspaces(id) ON DELETE CASCADE,
            issued_by uuid NOT NULL REFERENCES identity.users(id),
            email text NOT NULL CHECK(email=lower(email)),
            role text NOT NULL REFERENCES identity.roles(name),
            expires_at timestamptz NOT NULL DEFAULT now()+interval '24 hours',
            redeemed_at timestamptz
        );
        ALTER TABLE identity.workspace_invites ENABLE ROW LEVEL SECURITY;
        CREATE POLICY admin_issue ON identity.workspace_invites FOR INSERT TO nexus_runtime
          WITH CHECK (issued_by=identity.actor() AND identity.allowed(workspace_id,'workspace:admin'));
        GRANT INSERT(digest,workspace_id,issued_by,email,role) ON identity.workspace_invites TO nexus_runtime;
        CREATE FUNCTION identity.redeem_workspace_invite(invite_digest text,address text,new_salt bytea,new_hash bytea)
        RETURNS TABLE(subject text, version uuid)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
        DECLARE inv identity.workspace_invites%ROWTYPE; uid uuid; sub text; stamp uuid;
        BEGIN
          SELECT * INTO inv FROM identity.workspace_invites i
          WHERE i.digest=invite_digest AND i.email=address
            AND i.redeemed_at IS NULL AND i.expires_at>now()
          FOR UPDATE;
          IF NOT FOUND OR NOT EXISTS (
             SELECT FROM identity.workspace_members m JOIN identity.role_permissions rp ON rp.role=m.role
             WHERE m.workspace_id=inv.workspace_id AND m.user_id=inv.issued_by AND rp.permission='workspace:admin'
          ) OR EXISTS(SELECT FROM identity.password_accounts p WHERE p.email=address) THEN
            RETURN;
          END IF;
          sub := gen_random_uuid()::text;
          uid := identity.resolve_user('nexus-password',sub);
          INSERT INTO identity.password_accounts(user_id,email,salt,password_hash)
          VALUES(uid,address,new_salt,new_hash) RETURNING password_accounts.version INTO stamp;
          INSERT INTO identity.workspace_members(workspace_id,user_id,role)
          VALUES(inv.workspace_id,uid,inv.role);
          UPDATE identity.workspace_invites SET redeemed_at=now() WHERE digest=inv.digest;
          RETURN QUERY SELECT sub,stamp;
        END $$;
        REVOKE ALL ON FUNCTION identity.redeem_workspace_invite(text,text,bytea,bytea) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION identity.redeem_workspace_invite(text,text,bytea,bytea) TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute("""
        DROP FUNCTION identity.redeem_workspace_invite(text,text,bytea,bytea);
        DROP TABLE identity.workspace_invites;
    """)
