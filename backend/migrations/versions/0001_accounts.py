"""Users, sessions, profiles and AI consent"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# The user of the current transaction. Empty means "nobody", which matches no rows.
OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY,
            email text NOT NULL CONSTRAINT uq_users_email UNIQUE,
            password_hash text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_users_email_lowercase CHECK (email = lower(email))
        )
    """)
    op.execute("""
        CREATE TABLE profiles (
            owner_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            display_name text NOT NULL,
            proficiency text,
            interests text[] NOT NULL DEFAULT '{}',
            revision integer NOT NULL DEFAULT 1,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_profiles_proficiency
                CHECK (proficiency IN ('beginner', 'intermediate', 'advanced'))
        )
    """)
    op.execute("""
        CREATE TABLE consent_events (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            consent_kind text NOT NULL,
            granted boolean NOT NULL,
            policy_version text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_consent_events_kind CHECK (consent_kind IN ('external_ai'))
        )
    """)
    op.execute("""
        CREATE INDEX ix_consent_events_latest
            ON consent_events (owner_id, consent_kind, id DESC)
    """)
    op.execute("""
        CREATE TABLE refresh_tokens (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            session_id uuid NOT NULL,
            token_hash bytea NOT NULL CONSTRAINT uq_refresh_tokens_token_hash UNIQUE,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            rotated_at timestamptz,
            revoked_at timestamptz
        )
    """)
    op.execute("CREATE INDEX ix_refresh_tokens_session ON refresh_tokens (owner_id, session_id)")
    op.execute("""
        CREATE TABLE login_attempts (
            email_hash bytea PRIMARY KEY,
            attempts integer NOT NULL,
            window_started_at timestamptz NOT NULL
        )
    """)

    # Private tables: each transaction sees only the rows of its own user.
    for table in ("profiles", "consent_events", "refresh_tokens"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY own_rows ON {table}
                USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
        """)

    # Login must find a user by email before we know who it is, so reading is open to
    # the API. Creating and deleting still work only for the current user.
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE users FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY find_user ON users FOR SELECT USING (true)")
    op.execute(f"CREATE POLICY create_self ON users FOR INSERT WITH CHECK (id = {OWNER})")
    op.execute(f"CREATE POLICY delete_self ON users FOR DELETE USING (id = {OWNER})")

    # Give the API only what it needs. Consent history can be added to, never edited.
    op.execute("GRANT USAGE ON SCHEMA public TO app_runtime")
    op.execute("GRANT SELECT, INSERT, DELETE ON users TO app_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE ON profiles TO app_runtime")
    op.execute("GRANT SELECT, INSERT ON consent_events TO app_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON refresh_tokens TO app_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON login_attempts TO app_runtime")


def downgrade() -> None:
    op.execute("DROP TABLE login_attempts, refresh_tokens, consent_events, profiles, users")
    op.execute("REVOKE USAGE ON SCHEMA public FROM app_runtime")
