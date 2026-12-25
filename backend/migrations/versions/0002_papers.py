"""Papers, their PDF files, and the text and pictures read from them"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('app.owner_id', true), '')::uuid"
PRIVATE_TABLES = ("papers", "paper_files", "blocks", "block_pictures")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE papers (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title text NOT NULL,
            authors text[] NOT NULL DEFAULT '{}',
            file_name text NOT NULL,
            arxiv_id text,
            content_hash bytea NOT NULL,
            byte_count integer NOT NULL,
            page_count integer,
            created_at timestamptz NOT NULL DEFAULT now(),

            status text NOT NULL DEFAULT 'queued',
            stage text,
            problem text,
            attempts integer NOT NULL DEFAULT 0,
            claim integer NOT NULL DEFAULT 0,
            claimed_until timestamptz,

            CONSTRAINT uq_papers_owner_id UNIQUE (owner_id, id),
            CONSTRAINT uq_papers_content UNIQUE (owner_id, content_hash),
            CONSTRAINT ck_papers_status CHECK (status IN
                ('queued', 'processing', 'ready', 'partial', 'failed', 'canceled')),
            CONSTRAINT ck_papers_stage CHECK (stage IN ('checking', 'reading', 'saving'))
        )
    """)
    op.execute("CREATE INDEX ix_papers_library ON papers (owner_id, created_at DESC)")
    op.execute("""
        CREATE INDEX ix_papers_waiting ON papers (created_at)
            WHERE status IN ('queued', 'processing')
    """)
    # Separate from "papers", so that listing papers never touches the large files.
    op.execute("""
        CREATE TABLE paper_files (
            paper_id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            content bytea NOT NULL,
            CONSTRAINT fk_paper_files_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    # A PDF is already compressed. EXTERNAL also lets us read a part of it quickly.
    op.execute("ALTER TABLE paper_files ALTER COLUMN content SET STORAGE EXTERNAL")
    op.execute("""
        CREATE TABLE blocks (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            paper_id uuid NOT NULL,
            position integer NOT NULL,
            kind text NOT NULL,
            level integer,
            text text NOT NULL,
            caption text NOT NULL DEFAULT '',
            page integer NOT NULL,
            CONSTRAINT uq_blocks_owner_id UNIQUE (owner_id, id),
            CONSTRAINT uq_blocks_position UNIQUE (paper_id, position),
            CONSTRAINT ck_blocks_kind CHECK (kind IN ('title', 'heading', 'paragraph',
                'list_item', 'equation', 'table', 'figure', 'code', 'footnote')),
            CONSTRAINT fk_blocks_paper FOREIGN KEY (owner_id, paper_id)
                REFERENCES papers (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE block_pictures (
            block_id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            png bytea NOT NULL,
            width integer NOT NULL,
            height integer NOT NULL,
            CONSTRAINT fk_block_pictures_block FOREIGN KEY (owner_id, block_id)
                REFERENCES blocks (owner_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("ALTER TABLE block_pictures ALTER COLUMN png SET STORAGE EXTERNAL")

    for table in PRIVATE_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY own_rows ON {table}
                USING (owner_id = {OWNER}) WITH CHECK (owner_id = {OWNER})
        """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON papers TO app_runtime")
    op.execute("GRANT SELECT, INSERT ON paper_files TO app_runtime")
    op.execute("GRANT SELECT, INSERT, DELETE ON blocks TO app_runtime")
    op.execute("GRANT SELECT, INSERT ON block_pictures TO app_runtime")

    # The worker must find waiting papers of every user, which the rules above forbid.
    # This function is the only exception, and it reveals nothing but IDs.
    # SKIP LOCKED lets several workers take different papers at the same time.
    op.execute("""
        CREATE FUNCTION claim_next_paper(claim_seconds integer)
        RETURNS TABLE (paper_id uuid, owner_id uuid, claim integer, attempts integer)
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public
        AS $$
            UPDATE papers p
            SET status = 'processing',
                stage = 'checking',
                attempts = p.attempts + 1,
                claim = p.claim + 1,
                claimed_until = now() + make_interval(secs => claim_seconds)
            WHERE p.id = (
                SELECT id FROM papers
                WHERE status = 'queued' OR (status = 'processing' AND claimed_until < now())
                ORDER BY created_at
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            RETURNING p.id, p.owner_id, p.claim, p.attempts
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION claim_next_paper(integer) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION claim_next_paper(integer) TO app_runtime")


def downgrade() -> None:
    op.execute("DROP FUNCTION claim_next_paper(integer)")
    op.execute("DROP TABLE block_pictures, blocks, paper_files, papers")
