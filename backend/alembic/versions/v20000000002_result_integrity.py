"""Require complete, nonnegative immutable result values and positive session maxima."""
from alembic import op
revision='v20000000002'
down_revision='v20000000001'
branch_labels=None
depends_on=None


def upgrade():
    op.create_check_constraint('positive_points','quiz_sessions','max_points > 0 AND max_points <= 10000')
    op.create_check_constraint('counts','attempts','correct_count >= 0 AND incorrect_count >= 0 AND unanswered_count >= 0')
    op.create_check_constraint('complete_result','attempts',"status='in_progress' OR (max_points IS NOT NULL AND max_points > 0 AND grade_points IS NOT NULL AND grade_points BETWEEN 0 AND 4 AND correct_count+incorrect_count+unanswered_count>0)")
    op.create_check_constraint('revision','answers','revision >= 1')


def downgrade():
    for table,name in [('answers','revision'),('attempts','complete_result'),('attempts','counts'),('quiz_sessions','positive_points')]:
        op.drop_constraint(op.f(f'ck_{table}_{name}'),table,type_='check')
