"""Comparisons of several papers"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"
TABLES = ("comparisons", "comparison_papers", "comparison_questions")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE comparisons (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now(),
            content jsonb,
            model text,
            version integer,
            written_at timestamptz,
            CONSTRAINT uq_comparisons_owner_id UNIQUE (owner_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_comparisons_newest ON comparisons (owner_id, created_at DESC)")
    op.execute("""
        CREATE TABLE comparison_papers (
            comparison_id uuid NOT NULL,
            number integer NOT NULL,
            owner_id uuid NOT NULL,
            paper_id uuid,
            title text NOT NULL,
            PRIMARY KEY (comparison_id, number),
            CONSTRAINT fk_comparison_papers_comparison FOREIGN KEY (owner_id, comparison_id)
                REFERENCES comparisons (owner_id, id) ON DELETE CASCADE,
            CONSTRAINT fk_comparison_papers_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE SET NULL (paper_id)
        )
    """)
    op.execute("CREATE INDEX ix_comparison_papers_paper ON comparison_papers (owner_id, paper_id)")
    op.execute("""
        CREATE TABLE comparison_questions (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            comparison_id uuid NOT NULL,
            question text NOT NULL,
            answer jsonb NOT NULL,
            model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_comparison_questions_comparison FOREIGN KEY (owner_id, comparison_id)
                REFERENCES comparisons (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX ix_comparison_questions
            ON comparison_questions (owner_id, comparison_id, created_at)
    """)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY own_rows ON {table}
                USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
        """)
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO app_runtime")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE {table}")
