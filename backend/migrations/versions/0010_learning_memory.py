"""The learning memory"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("ALTER TABLE profiles ADD COLUMN memory_enabled boolean NOT NULL DEFAULT false")
    # Who has already marked concepts in the graph wants them to be remembered. The policies
    # also apply to the owner of the tables, so they pause for this one change.
    op.execute("ALTER TABLE profiles NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE concept_statuses NO FORCE ROW LEVEL SECURITY")
    op.execute("""
        UPDATE profiles SET memory_enabled = true
        WHERE owner_id IN (SELECT owner_id FROM concept_statuses)
    """)
    op.execute("ALTER TABLE profiles FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE concept_statuses FORCE ROW LEVEL SECURITY")

    op.execute("""
        CREATE TABLE memory_notes (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            text text NOT NULL,
            changed_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_memory_notes_owner ON memory_notes (owner_id)")
    op.execute("ALTER TABLE memory_notes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE memory_notes FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY own_rows ON memory_notes
            USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON memory_notes TO app_runtime")

    # Explanations written with these notes are kept apart from the general ones.
    op.execute("ALTER TABLE explanations ADD COLUMN style text NOT NULL DEFAULT ''")
    op.execute("DROP INDEX uq_explanations_current")
    op.execute("""
        CREATE UNIQUE INDEX uq_explanations_current
            ON explanations (owner_id, paper_id, term_key, depth, version, style)
            WHERE reported_at IS NULL
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE explanations NO FORCE ROW LEVEL SECURITY")
    op.execute("DELETE FROM explanations WHERE style <> ''")
    op.execute("ALTER TABLE explanations FORCE ROW LEVEL SECURITY")
    op.execute("DROP INDEX uq_explanations_current")
    op.execute("ALTER TABLE explanations DROP COLUMN style")
    op.execute("""
        CREATE UNIQUE INDEX uq_explanations_current
            ON explanations (owner_id, paper_id, term_key, depth, version)
            WHERE reported_at IS NULL
    """)
    op.execute("DROP TABLE memory_notes")
    op.execute("ALTER TABLE profiles DROP COLUMN memory_enabled")
