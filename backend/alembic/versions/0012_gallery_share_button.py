"""galleries.share_enabled: show a Share button on the gallery page

Link previews (Open Graph card) work for every gallery regardless; this only
decides whether visitors see a Share button. Off by default.

Revision ID: 0012_gallery_share_button
Revises: 0011_gallery_visitor_downloads
Create Date: 2026-11-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012_gallery_share_button"
down_revision: Union[str, None] = "0011_gallery_visitor_downloads"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "galleries",
        sa.Column("share_enabled", sa.Boolean(), nullable=False, server_default="false"),
    )


def downgrade() -> None:
    op.drop_column("galleries", "share_enabled")
