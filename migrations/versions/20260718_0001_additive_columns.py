"""Additive columns: can_bunker, plan included, date_finish.

Revision ID: 20260718_0001
Revises:
Create Date: 2026-07-18

Idempotent for existing shipboard DBs that already received hand-rolled ALTERs.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision: str = "20260718_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(table: str) -> set[str]:
    bind = op.get_bind()
    if table not in inspect(bind).get_table_names():
        return set()
    return {c["name"] for c in inspect(bind).get_columns(table)}


def upgrade() -> None:
    if "tank_capacities" in inspect(op.get_bind()).get_table_names():
        if "can_bunker" not in _cols("tank_capacities"):
            with op.batch_alter_table("tank_capacities") as batch:
                batch.add_column(
                    sa.Column(
                        "can_bunker",
                        sa.Boolean(),
                        nullable=False,
                        server_default=sa.false(),
                    )
                )

    if "bunker_plan_rows" in inspect(op.get_bind()).get_table_names():
        if "included" not in _cols("bunker_plan_rows"):
            with op.batch_alter_table("bunker_plan_rows") as batch:
                batch.add_column(
                    sa.Column(
                        "included",
                        sa.Boolean(),
                        nullable=False,
                        server_default=sa.true(),
                    )
                )

    if "bunker_info" in inspect(op.get_bind()).get_table_names():
        if "date_finish" not in _cols("bunker_info"):
            with op.batch_alter_table("bunker_info") as batch:
                batch.add_column(sa.Column("date_finish", sa.Date(), nullable=True))


def downgrade() -> None:
    # Additive-only project — do not drop columns on downgrade (data safety).
    pass
