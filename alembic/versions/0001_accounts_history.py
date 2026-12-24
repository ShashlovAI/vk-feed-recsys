"""Аккаунты API и история успешных прогнозов."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String, nullable=False, unique=True),
        sa.Column("password_hash", sa.String, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
    )
    op.create_table(
        "history",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("account_id", sa.Integer, sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("item_id", sa.BigInteger, nullable=False),
        sa.Column("predicted_watch_time", sa.Float, nullable=False),
        sa.Column("model_version", sa.String, nullable=False),
        sa.Column("cold_start", sa.Boolean, nullable=False),
    )
    op.create_index("ix_history_account_id", "history", ["account_id"])


def downgrade() -> None:
    op.drop_table("history")
    op.drop_table("accounts")
