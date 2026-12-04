"""Teacher-owned academic setup, preserving unclaimed legacy records.

Revision ID: 4b72c8d901ef
Revises: 1f65f78845a9
"""

import sqlalchemy as sa

from alembic import op

revision = "4b72c8d901ef"
down_revision = "1f65f78845a9"
branch_labels = None
depends_on = None


def upgrade():
    # Existing records remain NULL/unclaimed, never reassigned to a teacher.
    for table in ("academic_years", "semesters", "classes", "subjects"):
        op.add_column(table, sa.Column("created_by_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_created_by_id_users",
            table,
            "users",
            ["created_by_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        op.create_index(f"ix_{table}_created_by_id", table, ["created_by_id"])
    for table in ("academic_years", "subjects"):
        op.create_index(
            f"uq_{table}_legacy_name",
            table,
            ["name"],
            unique=True,
            postgresql_where=sa.text("created_by_id IS NULL"),
        )
        op.drop_constraint(f"uq_{table}_name", table, type_="unique")
        op.create_unique_constraint(
            f"uq_{table}_created_by_id_name", table, ["created_by_id", "name"]
        )


def downgrade():
    raise RuntimeError(
        "Removing ownership or merging teacher namespaces requires an explicit reviewed data migration."
    )
