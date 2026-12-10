from alembic import op

revision = "018"
down_revision = "017"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE identity.password_accounts (
            user_id uuid PRIMARY KEY REFERENCES identity.users(id) ON DELETE CASCADE,
            email text NOT NULL UNIQUE CHECK(email=lower(email)),
            salt bytea NOT NULL CHECK(octet_length(salt)=16),
            password_hash bytea NOT NULL CHECK(octet_length(password_hash)=32),
            version uuid NOT NULL DEFAULT gen_random_uuid()
        );
        CREATE FUNCTION identity.password_login(address text)
        RETURNS TABLE(issuer text, subject text, salt bytea, password_hash bytea, version uuid)
        LANGUAGE sql SECURITY DEFINER STABLE SET search_path=pg_catalog AS $$
            SELECT u.issuer,u.subject,p.salt,p.password_hash,p.version
            FROM identity.password_accounts p JOIN identity.users u ON p.user_id=u.id
            WHERE p.email=address
        $$;
        CREATE FUNCTION identity.password_version(i text,s text)
        RETURNS uuid LANGUAGE sql SECURITY DEFINER STABLE SET search_path=pg_catalog AS $$
            SELECT p.version FROM identity.password_accounts p JOIN identity.users u ON p.user_id=u.id
            WHERE u.issuer=i AND u.subject=s
        $$;
        REVOKE ALL ON FUNCTION identity.password_login(text), identity.password_version(text,text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION identity.password_login(text), identity.password_version(text,text) TO nexus_runtime;
    """)


def downgrade() -> None:
    op.execute(
        "DROP FUNCTION identity.password_login(text), identity.password_version(text,text); DROP TABLE identity.password_accounts"
    )
