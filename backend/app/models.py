import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    original_path: Mapped[str] = mapped_column(Text, nullable=False)
    thumb_path: Mapped[str] = mapped_column(Text, nullable=False)
    # ~2560px lightbox derivative; nullable + generated lazily for old photos.
    display_path: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    caption: Mapped[str | None] = mapped_column(Text)
    visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Stored aspect-ratio hint so the masonry grid can size cells before the
    # image loads (avoids layout shift / skeleton mis-sizing).
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)

    exif: Mapped[dict | None] = mapped_column(JSONB)
    # Freeform lowercase tags. The reserved "featured" tag drives the homepage
    # hero feed. Stored as a Postgres text[] with a GIN index for containment.
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default="{}", default=list
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # When the photo was actually shot (EXIF DateTimeOriginal). Null when the
    # file carries no date; feeds a "sort by taken date" that falls back to
    # uploaded_at for those.
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    gallery_links: Mapped[list["GalleryPhoto"]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )


class Gallery(Base):
    __tablename__ = "galleries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    cover_photo_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("photos.id", ondelete="SET NULL")
    )
    layout: Mapped[str] = mapped_column(
        String(20), default="masonry", nullable=False
    )  # masonry|grid|editorial|slideshow|moodboard
    force_theme: Mapped[str] = mapped_column(
        String(10), default="system", nullable=False
    )  # system|light|dark
    accent_color: Mapped[str | None] = mapped_column(String(9))  # hex, nullable
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # assigned: only users granted it (user_galleries) can see it
    # password: also openable by anyone who knows the password — no account
    #           needed (see routers/galleries.py unlock + visitor tokens)
    visibility: Mapped[str] = mapped_column(
        String(15), default="assigned", nullable=False
    )
    # bcrypt hash — populated only when visibility="password".
    password_hash: Mapped[str | None] = mapped_column(Text)
    # What password visitors may download. Granted users + admin always can.
    allow_photo_downloads: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    allow_zip_download: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    # Show a Share button on the gallery page (link previews work regardless).
    share_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    photo_links: Mapped[list["GalleryPhoto"]] = relationship(
        back_populates="gallery", cascade="all, delete-orphan"
    )


class GalleryPhoto(Base):
    __tablename__ = "gallery_photos"

    gallery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("galleries.id", ondelete="CASCADE"),
        primary_key=True,
    )
    photo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("photos.id", ondelete="CASCADE"),
        primary_key=True,
    )
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    gallery: Mapped["Gallery"] = relationship(back_populates="photo_links")
    photo: Mapped["Photo"] = relationship(back_populates="gallery_links")


class Post(Base):
    """An Instagram-style multi-slide post. Each slide is a Collage (reusing the
    whole collage editor + renderer); a Post is just an ordered set of them.
    Exporting a Post renders every slide and zips the images."""

    __tablename__ = "posts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(10), default="draft", nullable=False
    )  # draft|exported
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    slides: Mapped[list["Collage"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        order_by="Collage.slide_order",
    )


class Collage(Base):
    """A collage draft/project built in the admin Collage Maker.

    Layer geometry is stored normalized: pos/size are fractions of the canvas
    width/height (0..1), so the editor (working resolution) and the export
    renderer (full 1080x1080 / 1080x1920) share the same coordinates.

    A collage with `post_id` set is a *slide* of a Post; standalone collages
    (post_id NULL) are the classic single-image Collage Maker drafts.
    """

    __tablename__ = "collages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # story|post for standalone collages; square|portrait|landscape for slides.
    format: Mapped[str] = mapped_column(String(10), nullable=False)
    post_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE")
    )
    slide_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    background_color: Mapped[str] = mapped_column(
        String(9), default="#000000", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(10), default="draft", nullable=False
    )  # draft|exported
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    post: Mapped["Post | None"] = relationship(back_populates="slides")
    layers: Mapped[list["CollageLayer"]] = relationship(
        back_populates="collage",
        cascade="all, delete-orphan",
        order_by="CollageLayer.z_index",
    )


class CollageLayer(Base):
    __tablename__ = "collage_layers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    collage_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("collages.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Exactly one of photo_id / one_off_path is set per layer.
    photo_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("photos.id", ondelete="CASCADE")
    )
    one_off_path: Mapped[str | None] = mapped_column(Text)

    pos_x: Mapped[float] = mapped_column(Float, nullable=False)
    pos_y: Mapped[float] = mapped_column(Float, nullable=False)
    width: Mapped[float] = mapped_column(Float, nullable=False)
    height: Mapped[float] = mapped_column(Float, nullable=False)
    rotation: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    # Normalized 0-1 crop bounds on the source image.
    crop_x: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    crop_y: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    crop_width: Mapped[float] = mapped_column(Float, default=1, nullable=False)
    crop_height: Mapped[float] = mapped_column(Float, default=1, nullable=False)
    border_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    # When locked, the editor won't move/resize/rotate this layer. Persisted so
    # a locked composition stays locked when the draft is reopened.
    locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    z_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    collage: Mapped["Collage"] = relationship(back_populates="layers")
    photo: Mapped["Photo | None"] = relationship()


class User(Base):
    """Every account, admin included. New sign-ups start as `pending` and see
    only the landing hero until the admin promotes them:

      pending  → nothing beyond the landing hero
      client   → only galleries explicitly granted to them
      verified → the full portfolio + granted galleries
      admin    → everything, plus the admin panel

    `can_download` ("Elevated") is separate from the role: it lets the user
    download originals anywhere they can see. Without it, downloads are only
    allowed inside galleries granted to them.
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Uniqueness is case-insensitive (functional index on lower(username)).
    username: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(
        String(10), default="pending", nullable=False
    )  # pending|client|verified|admin
    can_download: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    # "Who are you" note from sign-up, so the admin knows who they're approving.
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Admin only: comments newer than this count as unread in the Comments tab.
    comments_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    gallery_grants: Mapped[list["UserGallery"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserGallery(Base):
    """Grants one user access to one gallery (any visibility, no password)."""

    __tablename__ = "user_galleries"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    gallery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("galleries.id", ondelete="CASCADE"),
        primary_key=True,
    )

    user: Mapped["User"] = relationship(back_populates="gallery_grants")


class Comment(Base):
    """A comment, scoped to *where* it was posted so private feedback never
    leaks into another context:

      gallery_id set, photo_id NULL  → on the gallery as a whole
      gallery_id set, photo_id set   → on a photo, inside that gallery
      gallery_id NULL, photo_id set  → on a photo, in the portfolio

    Replies (parent_id) are one level deep and share their parent's context.
    """

    __tablename__ = "comments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    gallery_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("galleries.id", ondelete="CASCADE")
    )
    photo_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("photos.id", ondelete="CASCADE")
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("comments.id", ondelete="CASCADE")
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship()
    gallery: Mapped["Gallery | None"] = relationship()
    photo: Mapped["Photo | None"] = relationship()


class PhotoCapy(Base):
    """A "capy" — the site's capybara-flavoured like. One per user per photo,
    counted globally (unlike comments, a count isn't sensitive)."""

    __tablename__ = "photo_capys"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    photo_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("photos.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
