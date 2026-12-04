"""Request fingerprints and normalized assessment-question uniqueness."""
import sqlalchemy as sa
from alembic import op
revision='v20000000004'
down_revision='v20000000003'
branch_labels=None
depends_on=None


def upgrade():
    op.add_column('quiz_sessions',sa.Column('request_hash',sa.String(64),nullable=False))
    op.create_index('uq_question_stem','questions',['quiz_id',sa.text('lower(btrim(text))')],unique=True)


def downgrade():
    op.drop_index('uq_question_stem',table_name='questions')
    op.drop_column('quiz_sessions','request_hash')
