import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ── Auth ──
UserRole = Literal["pending", "client", "verified", "admin"]


class LoginRequest(BaseModel):
    username: str
    password: str
    turnstile_token: str | None = None


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=200)
    note: str | None = Field(default=None, max_length=300)
    turnstile_token: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class MeOut(BaseModel):
    id: uuid.UUID
    username: str
    role: UserRole
    can_download: bool = False


# ── Users (admin) ──
class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    role: UserRole
    can_download: bool = False
    note: str | None = None
    created_at: datetime
    last_login_at: datetime | None = None
    gallery_ids: list[uuid.UUID] = []


class UserUpdate(BaseModel):
    role: UserRole | None = None
    can_download: bool | None = None  # "Elevated"
    gallery_ids: list[uuid.UUID] | None = None  # replaces the grant set


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=8, max_length=200)


# ── Photos ──
class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    title: str | None = None
    caption: str | None = None
    visible: bool
    width: int | None = None
    height: int | None = None
    exif: dict | None = None
    uploaded_at: datetime
    taken_at: datetime | None = None
    thumbnail_url: str
    display_url: str
    # Only present when the viewer may download originals in this context —
    # its absence is what hides the download button (and there's no URL to grab).
    original_url: str | None = None
    tags: list[str] = []
    # Social counts — filled only where the viewer can comment/capy (portfolio
    # for verified users, granted galleries). comment_count is per context.
    comment_count: int = 0
    capy_count: int = 0
    capied: bool = False
    # Populated only in the admin listing so the editor can pre-check galleries.
    gallery_ids: list[uuid.UUID] | None = None


class PhotoUpdate(BaseModel):
    title: str | None = None
    caption: str | None = None
    visible: bool | None = None
    tags: list[str] | None = None  # replaces the tag set wholesale
    gallery_ids: list[uuid.UUID] | None = None  # replaces gallery membership


class PhotoPage(BaseModel):
    items: list[PhotoOut]
    total: int
    page: int
    page_size: int


# ── Bulk photo actions ──
class BulkIds(BaseModel):
    photo_ids: list[uuid.UUID]


class BulkVisibility(BulkIds):
    visible: bool


class BulkAddGalleries(BulkIds):
    gallery_ids: list[uuid.UUID]  # photos are appended to each (membership kept)


class BulkTags(BulkIds):
    """Add and/or remove tags across the selected photos. Applied atomically:
    removals then additions, so the same tag in both nets to 'present'."""
    add: list[str] = []
    remove: list[str] = []


# ── Galleries ──
GalleryVisibility = Literal["assigned", "password"]


class GalleryBase(BaseModel):
    name: str
    slug: str
    description: str | None = None
    cover_photo_id: uuid.UUID | None = None
    layout: str = "masonry"
    force_theme: str = "system"
    accent_color: str | None = None
    visibility: GalleryVisibility = "assigned"
    # What password visitors may download (granted users + admin always can).
    allow_photo_downloads: bool = False
    allow_zip_download: bool = False
    # Show a Share button on the gallery page.
    share_enabled: bool = False


class GalleryCreate(GalleryBase):
    # Optional plaintext password — hashed server-side when visibility="password".
    password: str | None = Field(default=None, min_length=1, max_length=200)


class GalleryUpdate(BaseModel):
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    cover_photo_id: uuid.UUID | None = None
    layout: str | None = None
    force_theme: str | None = None
    accent_color: str | None = None
    display_order: int | None = None
    visibility: GalleryVisibility | None = None
    allow_photo_downloads: bool | None = None
    allow_zip_download: bool | None = None
    share_enabled: bool | None = None
    # Only sent when the admin wants to change the password (or set one when
    # switching to password visibility). Empty string clears it.
    password: str | None = Field(default=None, max_length=200)


class GalleryOut(GalleryBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_order: int
    created_at: datetime
    photo_count: int = 0
    cover_thumbnail_url: str | None = None
    # Never expose the hash; a boolean flag is enough for the admin UI.
    has_password: bool = False


class GalleryDetailOut(GalleryOut):
    photos: list[PhotoOut] = []
    # Signed zip of every original — only when the viewer may download here.
    download_all_url: str | None = None
    # True when the viewer may comment / give capys here (admin or granted).
    social: bool = False
    # Comments on the gallery as a whole (not on its photos).
    comment_count: int = 0
    # True when the caller has NOT unlocked a password-gated gallery. When true,
    # `photos` is empty, there's no cover, and only name/description are set.
    locked: bool = False


class GalleryUnlock(BaseModel):
    password: str = Field(min_length=1, max_length=200)
    turnstile_token: str | None = None


class GalleryUnlockOut(BaseModel):
    """A successful unlock: the full gallery plus a visitor token. The client
    sends the token back as `X-Gallery-Access` on later loads, so the visitor
    doesn't re-enter the password (the password itself is never stored).
    Members (admin / granted) need no token, so theirs is null."""
    access_token: str | None = None
    expires_at: datetime | None = None
    gallery: GalleryDetailOut


class ReorderRequest(BaseModel):
    """Ordered list of gallery (or photo) ids; index becomes display_order."""
    ids: list[uuid.UUID]


# ── Collage maker ──
# Layer geometry is normalized: pos/size as fractions of canvas width/height,
# crop bounds as fractions of the source image. Rotation in degrees, clockwise.
class CollageLayerGeometry(BaseModel):
    pos_x: float
    pos_y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    rotation: float = 0
    crop_x: float = Field(0, ge=0, le=1)
    crop_y: float = Field(0, ge=0, le=1)
    crop_width: float = Field(1, gt=0, le=1)
    crop_height: float = Field(1, gt=0, le=1)
    border_enabled: bool = False
    locked: bool = False
    z_index: int = 0


class CollageLayerCreate(CollageLayerGeometry):
    # Exactly one of the two source references must be set.
    photo_id: uuid.UUID | None = None
    one_off_path: str | None = None


class CollageLayerUpdate(BaseModel):
    pos_x: float | None = None
    pos_y: float | None = None
    width: float | None = Field(None, gt=0)
    height: float | None = Field(None, gt=0)
    rotation: float | None = None
    crop_x: float | None = Field(None, ge=0, le=1)
    crop_y: float | None = Field(None, ge=0, le=1)
    crop_width: float | None = Field(None, gt=0, le=1)
    crop_height: float | None = Field(None, gt=0, le=1)
    border_enabled: bool | None = None
    locked: bool | None = None
    z_index: int | None = None


class CollageLayerOut(CollageLayerGeometry):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    photo_id: uuid.UUID | None = None
    one_off_path: str | None = None
    thumb_url: str  # editor working image (thumbnail resolution)


class CollageCreate(BaseModel):
    format: Literal["story", "post"]
    background_color: str = "#000000"


class CollageUpdate(BaseModel):
    background_color: str | None = None
    status: Literal["draft", "exported"] | None = None


class CollageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    format: str
    background_color: str
    status: str
    created_at: datetime
    updated_at: datetime
    exported_at: datetime | None = None
    layer_count: int = 0


class CollageDetailOut(CollageOut):
    layers: list[CollageLayerOut] = []


class OneOffUploadOut(BaseModel):
    one_off_path: str
    thumb_url: str
    width: int | None = None
    height: int | None = None


class GenerateAutoRequest(BaseModel):
    format: Literal["story", "post"]
    photo_ids: list[uuid.UUID] = Field(min_length=2)


# ── Posts (multi-slide Instagram posts; each slide is a Collage) ──
SlideFormat = Literal["square", "portrait", "landscape"]


class PostCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class PostUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    status: Literal["draft", "exported"] | None = None


class SlideCreate(BaseModel):
    format: SlideFormat = "square"


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    status: str
    created_at: datetime
    updated_at: datetime
    exported_at: datetime | None = None
    slide_count: int = 0
    cover_thumb_url: str | None = None


class PostDetailOut(PostOut):
    slides: list[CollageDetailOut] = []


# ── Comments + capys ──
class CommentCreate(BaseModel):
    """Context: gallery_id and/or photo_id (see models.Comment)."""
    gallery_id: uuid.UUID | None = None
    photo_id: uuid.UUID | None = None
    parent_id: uuid.UUID | None = None
    body: str = Field(min_length=1, max_length=1000)


class CommentUpdate(BaseModel):
    body: str = Field(min_length=1, max_length=1000)


class CommentAuthor(BaseModel):
    id: uuid.UUID
    username: str
    is_admin: bool = False


class CommentOut(BaseModel):
    id: uuid.UUID
    body: str
    created_at: datetime
    edited_at: datetime | None = None
    author: CommentAuthor
    mine: bool = False
    can_delete: bool = False
    replies: list["CommentOut"] = []


class CommentContextGallery(BaseModel):
    id: uuid.UUID
    slug: str
    name: str


class CommentContextPhoto(BaseModel):
    id: uuid.UUID
    thumbnail_url: str
    filename: str


class CommentFeedItem(BaseModel):
    """Admin feed row: the comment plus where it lives."""
    id: uuid.UUID
    body: str
    created_at: datetime
    edited_at: datetime | None = None
    author: CommentAuthor
    parent_id: uuid.UUID | None = None
    gallery: CommentContextGallery | None = None
    photo: CommentContextPhoto | None = None
    unread: bool = False


class CommentFeed(BaseModel):
    items: list[CommentFeedItem]
    unread: int


class CapyOut(BaseModel):
    capy_count: int
    capied: bool
