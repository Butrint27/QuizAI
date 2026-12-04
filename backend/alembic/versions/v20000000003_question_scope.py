"""Published questions must belong to their assessment curriculum snapshot."""
import sqlalchemy as sa
from alembic import op
revision='v20000000003'
down_revision='v20000000002'
branch_labels=None
depends_on=None


def upgrade():
    op.create_unique_constraint('uq_quiz_topics_id_quiz_id','quiz_topics',['id','quiz_id'])
    op.add_column('questions',sa.Column('scope_id',sa.Uuid(),nullable=False))
    op.create_foreign_key('fk_questions_scope_quiz','questions','quiz_topics',['scope_id','quiz_id'],['id','quiz_id'],ondelete='RESTRICT')


def downgrade():
    op.drop_constraint('fk_questions_scope_quiz','questions',type_='foreignkey')
    op.drop_column('questions','scope_id')
    op.drop_constraint('uq_quiz_topics_id_quiz_id','quiz_topics',type_='unique')
