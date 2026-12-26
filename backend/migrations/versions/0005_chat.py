"""Searchable passages, conversations and summaries"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"
TABLES = ("passages", "conversations", "turns", "summaries")


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE papers ADD COLUMN indexed_version integer")
    op.execute("ALTER TABLE papers ADD COLUMN index_attempts integer NOT NULL DEFAULT 0")
    op.execute("""
        CREATE TABLE passages (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            position integer NOT NULL,
            last_position integer NOT NULL,
            page integer NOT NULL,
            section text NOT NULL,
            text text NOT NULL,
            embedding vector(384) NOT NULL,
            words tsvector NOT NULL
                GENERATED ALWAYS AS (to_tsvector('english', section || ' ' || text)) STORED,
            CONSTRAINT fk_passages_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    # No index on the vectors: comparing all passages of one paper takes under 1 ms (POC-02).
    op.execute("CREATE INDEX ix_passages_paper ON passages (owner_id, paper_id)")
    op.execute("CREATE INDEX ix_passages_words ON passages USING gin (words)")
    op.execute("""
        CREATE TABLE conversations (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            title text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_conversations_owner_id UNIQUE (owner_id, id),
            CONSTRAINT fk_conversations_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX ix_conversations_paper
            ON conversations (owner_id, paper_id, updated_at DESC)
    """)
    op.execute("""
        CREATE TABLE turns (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            conversation_id uuid NOT NULL,
            number integer NOT NULL,
            question text NOT NULL,
            passage jsonb,
            mode text NOT NULL,
            status text NOT NULL,
            answer text NOT NULL DEFAULT '',
            sources jsonb NOT NULL DEFAULT '[]',
            follow_ups jsonb NOT NULL DEFAULT '[]',
            problem text,
            model text,
            started_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_turns_number UNIQUE (conversation_id, number),
            CONSTRAINT ck_turns_mode CHECK (mode IN ('paper', 'sources')),
            CONSTRAINT ck_turns_status
                CHECK (status IN ('writing', 'complete', 'not_found', 'stopped', 'failed')),
            CONSTRAINT fk_turns_conversation FOREIGN KEY (owner_id, conversation_id)
                REFERENCES conversations (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE summaries (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            part text NOT NULL,
            version integer NOT NULL,
            items jsonb NOT NULL,
            coverage integer NOT NULL,
            model text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_summaries_part UNIQUE (owner_id, paper_id, part),
            CONSTRAINT fk_summaries_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY own_rows ON {table}
                USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
        """)
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(TABLES)} TO app_runtime")

    # Like claim_next_paper: the worker looks at papers of every user, and only gets IDs.
    # A paper that fails three times is left alone.
    op.execute("""
        CREATE FUNCTION next_paper_to_index(version integer)
        RETURNS TABLE (paper_id uuid, owner_id uuid, claim integer)
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
            UPDATE papers p
            SET index_attempts = p.index_attempts + 1
            WHERE p.id = (
                SELECT id FROM papers
                WHERE status IN ('ready', 'partial')
                    AND indexed_version IS DISTINCT FROM version
                    AND index_attempts < 3
                ORDER BY created_at DESC
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            RETURNING p.id, p.owner_id, p.claim
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION next_paper_to_index(integer) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION next_paper_to_index(integer) TO app_runtime")


def downgrade() -> None:
    op.execute("DROP FUNCTION next_paper_to_index(integer)")
    op.execute("DROP TABLE summaries, turns, conversations, passages")
    op.execute("ALTER TABLE papers DROP COLUMN index_attempts, DROP COLUMN indexed_version")
    # The "vector" extension stays: something else may use it.
