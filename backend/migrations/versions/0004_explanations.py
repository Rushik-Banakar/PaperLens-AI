"""AI explanations, hidden terms and a record of AI calls"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE explanations (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            term text NOT NULL,
            term_key text NOT NULL,
            depth text NOT NULL,
            version integer NOT NULL,
            definition text NOT NULL,
            role text NOT NULL,
            example text NOT NULL,
            prerequisites jsonb NOT NULL,
            evidence jsonb NOT NULL,
            model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            reported_at timestamptz,
            CONSTRAINT ck_explanations_depth
                CHECK (depth IN ('beginner', 'intermediate', 'advanced')),
            CONSTRAINT fk_explanations_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    # Only one explanation can be in use. Reported ones do not count.
    op.execute("""
        CREATE UNIQUE INDEX uq_explanations_current
            ON explanations (owner_id, paper_id, term_key, depth, version)
            WHERE reported_at IS NULL
    """)
    op.execute("""
        CREATE TABLE hidden_terms (
            paper_id uuid NOT NULL,
            term_key text NOT NULL,
            owner_id uuid NOT NULL,
            PRIMARY KEY (paper_id, term_key),
            CONSTRAINT fk_hidden_terms_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE ai_calls (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            task text NOT NULL,
            model text NOT NULL,
            outcome text NOT NULL,
            prompt_tokens integer NOT NULL DEFAULT 0,
            answer_tokens integer NOT NULL DEFAULT 0,
            milliseconds integer NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_ai_calls_recent ON ai_calls (owner_id, created_at DESC)")
    for table in ("explanations", "hidden_terms", "ai_calls"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY own_rows ON {table}
                USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
        """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON explanations, hidden_terms TO app_runtime")
    # The app can add to this record, but never change it.
    op.execute("GRANT SELECT, INSERT ON ai_calls TO app_runtime")


def downgrade() -> None:
    op.execute("DROP TABLE ai_calls, hidden_terms, explanations")
