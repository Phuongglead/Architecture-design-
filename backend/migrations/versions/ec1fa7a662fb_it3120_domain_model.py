"""IT3120 domain model: quiz answers, attempt review state, password reset.

* ``quiz_answers`` — one row per answered question (composition of an attempt),
  holding the awarded mark (NULL = awaiting manual grading, UC16).
* ``quiz_attempts`` — gains ``status`` (pending_review | graded) and
  ``graded_at``; ``score`` becomes NULL until grading finishes (BR11). The old
  ``answers_json`` / ``pending_review`` columns are replaced by ``quiz_answers``.
* ``users`` — reset-token hash + expiry for UC04 (BR13).

Batch mode is used so the column changes also work on SQLite.

Revision ID: ec1fa7a662fb
Revises: 5e14abac2f64
Create Date: 2026-12-14 12:29:42.517850
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "ec1fa7a662fb"
down_revision: Union[str, Sequence[str], None] = "5e14abac2f64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "quiz_answers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("attempt_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("response", sa.JSON(), nullable=True),
        sa.Column("awarded", sa.Float(), nullable=True),
        sa.Column("auto_graded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("feedback", sa.Text(), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["attempt_id"], ["quiz_attempts.id"]),
        sa.ForeignKeyConstraint(["question_id"], ["quiz_questions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("quiz_attempts") as batch:
        batch.add_column(sa.Column("status", sa.String(length=16), nullable=False, server_default="graded"))
        batch.add_column(sa.Column("graded_at", sa.DateTime(), nullable=True))
        batch.alter_column("score", existing_type=sa.Float(), nullable=True)
    # legacy attempts with ungraded answers become "pending_review" without a score
    op.execute("UPDATE quiz_attempts SET status = 'pending_review', score = NULL WHERE pending_review > 0")
    op.execute("UPDATE quiz_attempts SET graded_at = created_at WHERE status = 'graded'")
    with op.batch_alter_table("quiz_attempts") as batch:
        batch.drop_column("answers_json")
        batch.drop_column("pending_review")
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("reset_token_hash", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("reset_token_expires_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("reset_token_expires_at")
        batch.drop_column("reset_token_hash")
    with op.batch_alter_table("quiz_attempts") as batch:
        batch.add_column(sa.Column("pending_review", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("answers_json", sa.JSON(), nullable=False, server_default="{}"))
    op.execute("UPDATE quiz_attempts SET pending_review = 1, score = 0 WHERE status = 'pending_review'")
    with op.batch_alter_table("quiz_attempts") as batch:
        batch.alter_column("score", existing_type=sa.Float(), nullable=False)
        batch.drop_column("graded_at")
        batch.drop_column("status")
    op.drop_table("quiz_answers")
