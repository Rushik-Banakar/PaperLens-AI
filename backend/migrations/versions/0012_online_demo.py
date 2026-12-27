"""Online demo"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

DEMO_ID = "00000000-0000-4000-8000-00000000de30"
TABLES = (
    "papers",
    "paper_files",
    "blocks",
    "block_pictures",
    "passages",
    "explanations",
    "summaries",
    "equation_parts",
    "figure_analyses",
    "figure_questions",
    "paper_concepts",
    "code_parts",
    "conversations",
    "turns",
    "comparisons",
    "comparison_papers",
    "comparison_questions",
)


def upgrade() -> None:
    # The rows of the demo account can be read, but only in a transaction that asks for it. So a
    # forgotten "WHERE owner_id" elsewhere still never shows them.
    for table in TABLES:
        op.execute(f"""
            CREATE POLICY demo_rows ON {table} FOR SELECT USING (
                owner_id = '{DEMO_ID}'::uuid
                AND current_setting('app.read_demo', true) = 'on'
            )
        """)


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP POLICY demo_rows ON {table}")
