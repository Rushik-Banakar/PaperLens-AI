"""The concept graph"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"
TABLES = ("paper_concepts", "concept_statuses")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE paper_concepts (
            paper_id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            version integer NOT NULL,
            concepts jsonb NOT NULL,
            links jsonb,
            model text,
            linked_at timestamptz,
            CONSTRAINT fk_paper_concepts_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE concept_statuses (
            owner_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            key text NOT NULL,
            status text NOT NULL,
            changed_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (owner_id, key),
            CONSTRAINT ck_concept_statuses_status CHECK (status IN ('learning', 'understood'))
        )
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
