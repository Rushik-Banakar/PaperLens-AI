"""Reading position, and the user's notes, highlights and bookmarks"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE papers
            ADD COLUMN last_read_at timestamptz,
            ADD COLUMN read_position integer NOT NULL DEFAULT 0,
            ADD COLUMN read_percent integer NOT NULL DEFAULT 0
    """)
    # A note remembers the words it belongs to, not the ID of a block. So it can find its
    # place again after the paper is processed a second time. When the paper is deleted,
    # only "paper_id" becomes empty and the note itself stays.
    op.execute("""
        CREATE TABLE notes (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind text NOT NULL,
            body text NOT NULL DEFAULT '',
            paper_id uuid,
            paper_title text NOT NULL DEFAULT '',
            section text NOT NULL DEFAULT '',
            page integer,
            position integer,
            start_offset integer,
            end_offset integer,
            quote text NOT NULL DEFAULT '',
            revision integer NOT NULL DEFAULT 1,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_notes_kind CHECK (kind IN ('highlight', 'bookmark', 'note')),
            CONSTRAINT ck_notes_place CHECK (CASE kind
                WHEN 'highlight' THEN position IS NOT NULL
                    AND start_offset IS NOT NULL AND end_offset > start_offset
                WHEN 'bookmark' THEN position IS NOT NULL
                ELSE position IS NULL END),
            CONSTRAINT fk_notes_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE SET NULL (paper_id)
        )
    """)
    op.execute("CREATE INDEX ix_notes_newest ON notes (owner_id, updated_at DESC)")
    op.execute("CREATE INDEX ix_notes_paper ON notes (owner_id, paper_id)")
    op.execute("ALTER TABLE notes ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE notes FORCE ROW LEVEL SECURITY")
    op.execute(f"""
        CREATE POLICY own_rows ON notes
            USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON notes TO app_runtime")


def downgrade() -> None:
    op.execute("DROP TABLE notes")
    op.execute("""
        ALTER TABLE papers
            DROP COLUMN last_read_at, DROP COLUMN read_position, DROP COLUMN read_percent
    """)
