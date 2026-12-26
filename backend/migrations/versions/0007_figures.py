"""Explanations of figures and tables, and questions about them"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"
TABLES = ("figure_analyses", "figure_questions")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE figure_analyses (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            position integer NOT NULL,
            version integer NOT NULL,
            content jsonb NOT NULL,
            model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_figure_analyses UNIQUE (owner_id, paper_id, position),
            CONSTRAINT fk_figure_analyses_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE figure_questions (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            position integer NOT NULL,
            question text NOT NULL,
            answer jsonb NOT NULL,
            model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_figure_questions_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX ix_figure_questions_figure
            ON figure_questions (owner_id, paper_id, position, created_at)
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
