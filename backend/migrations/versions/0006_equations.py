"""Explanations, derivations and examples of equations"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE equation_parts (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            position integer NOT NULL,
            part text NOT NULL,
            version integer NOT NULL,
            content jsonb NOT NULL,
            model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_equation_parts UNIQUE (owner_id, paper_id, position, part),
            CONSTRAINT ck_equation_parts_part
                CHECK (part IN ('explanation', 'derivation', 'example')),
            CONSTRAINT fk_equation_parts_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("ALTER TABLE equation_parts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE equation_parts FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY own_rows ON equation_parts
            USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON equation_parts TO app_runtime")


def downgrade() -> None:
    op.execute("DROP TABLE equation_parts")
