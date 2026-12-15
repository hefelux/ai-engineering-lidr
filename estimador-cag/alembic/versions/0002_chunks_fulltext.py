"""Full-text search: generated tsvector column on chunks with a GIN index

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # The course corpus (data/budgets_sample.json) is written in English,
    # so the 'english' configuration is used for stemming and stop words.
    # GENERATED ... STORED: Postgres fills the column for existing rows and
    # keeps it in sync on every insert or update of "content".
    op.execute(
        """
        ALTER TABLE chunks
        ADD COLUMN content_tsv tsvector
        GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
        """
    )
    op.create_index("ix_chunks_content_tsv", "chunks", ["content_tsv"], postgresql_using="gin")


def downgrade():
    op.drop_index("ix_chunks_content_tsv", table_name="chunks")
    op.drop_column("chunks", "content_tsv")
