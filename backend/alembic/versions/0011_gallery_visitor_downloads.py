"""galleries: visitor download toggles for password galleries

Password galleries can now be opened by anyone with the password (no account).
These two flags decide what such visitors may download:

  allow_photo_downloads → single originals (lightbox download button)
  allow_zip_download    → the whole-gallery zip

Granted users and the admin are unaffected (they can always download in their
galleries). Both default to off, so existing password galleries stay view-only.

Revision ID: 0011_gallery_visitor_downloads
Revises: 0010_comments_capys
Create Date: 2026-11-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011_gallery_visitor_downloads"
down_revision: Union[str, None] = "0010_comments_capys"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "galleries",
        sa.Column(
            "allow_photo_downloads",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )
    op.add_column(
        "galleries",
        sa.Column(
            "allow_zip_download",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
    )


def downgrade() -> None:
    op.drop_column("galleries", "allow_zip_download")
    op.drop_column("galleries", "allow_photo_downloads")
