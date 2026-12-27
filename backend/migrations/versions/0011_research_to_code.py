"""Research-to-Code"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE code_parts (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            part text NOT NULL,
            version integer NOT NULL,
            content jsonb NOT NULL,
            model text,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_code_parts_part UNIQUE (owner_id, paper_id, part),
            CONSTRAINT fk_code_parts_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("ALTER TABLE code_parts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE code_parts FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY own_rows ON code_parts
            USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON code_parts TO app_runtime")


def downgrade() -> None:
    op.execute("DROP TABLE code_parts")
