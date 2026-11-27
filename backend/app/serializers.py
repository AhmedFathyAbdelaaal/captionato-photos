"""Model -> response-schema helpers, centralised so image URL construction
lives in one place. URLs are API-relative; the frontend prefixes them with its
configured apiBaseUrl. Photo URLs are signed (see security.sign_image_path):
only callers allowed to see a photo ever receive a working URL for it."""
from pathlib import Path

from .models import Collage, CollageLayer, Gallery, Photo, Post
from .schemas import (
    CollageDetailOut,
    CollageLayerOut,
    CollageOut,
    GalleryOut,
    PhotoOut,
    PostDetailOut,
    PostOut,
)
from .security import sign_image_path


def thumb_url(photo: Photo) -> str:
    return sign_image_path(f"/photos/{photo.id}/thumb")


def display_url(photo: Photo) -> str:
    return sign_image_path(f"/photos/{photo.id}/display")


def original_url(photo: Photo) -> str:
    return sign_image_path(f"/photos/{photo.id}/original")


def photo_out(
    photo: Photo, include_galleries: bool = False, can_download: bool = False
) -> PhotoOut:
    return PhotoOut(
        id=photo.id,
        filename=photo.filename,
        title=photo.title,
        caption=photo.caption,
        visible=photo.visible,
        width=photo.width,
        height=photo.height,
        exif=photo.exif,
        uploaded_at=photo.uploaded_at,
        taken_at=photo.taken_at,
        thumbnail_url=thumb_url(photo),
        display_url=display_url(photo),
        original_url=original_url(photo) if can_download else None,
        tags=list(photo.tags or []),
        gallery_ids=(
            [link.gallery_id for link in photo.gallery_links]
            if include_galleries
            else None
        ),
    )


def one_off_thumb_name(one_off_path: str) -> str:
    return f"{Path(one_off_path).stem}_thumb.jpg"


def collage_layer_out(layer: CollageLayer) -> CollageLayerOut:
    if layer.photo_id is not None:
        thumb = sign_image_path(f"/photos/{layer.photo_id}/thumb")
    else:
        thumb = (
            f"/collages/{layer.collage_id}/one-off/"
            f"{one_off_thumb_name(layer.one_off_path or '')}"
        )
    return CollageLayerOut(
        id=layer.id,
        photo_id=layer.photo_id,
        one_off_path=layer.one_off_path,
        thumb_url=thumb,
        pos_x=layer.pos_x,
        pos_y=layer.pos_y,
        width=layer.width,
        height=layer.height,
        rotation=layer.rotation,
        crop_x=layer.crop_x,
        crop_y=layer.crop_y,
        crop_width=layer.crop_width,
        crop_height=layer.crop_height,
        border_enabled=layer.border_enabled,
        locked=layer.locked,
        z_index=layer.z_index,
    )


def collage_out(collage: Collage) -> CollageOut:
    return CollageOut(
        id=collage.id,
        format=collage.format,
        background_color=collage.background_color,
        status=collage.status,
        created_at=collage.created_at,
        updated_at=collage.updated_at,
        exported_at=collage.exported_at,
        layer_count=len(collage.layers),
    )


def collage_detail_out(collage: Collage) -> CollageDetailOut:
    base = collage_out(collage)
    return CollageDetailOut(
        **base.model_dump(),
        layers=[collage_layer_out(l) for l in collage.layers],
    )


def _post_cover_url(post: Post) -> str | None:
    """First layer of the first slide, as a thumbnail — the post's cover."""
    for slide in sorted(post.slides, key=lambda s: s.slide_order):
        layers = sorted(slide.layers, key=lambda l: l.z_index)
        if layers:
            return collage_layer_out(layers[0]).thumb_url
    return None


def post_out(post: Post) -> PostOut:
    return PostOut(
        id=post.id,
        name=post.name,
        status=post.status,
        created_at=post.created_at,
        updated_at=post.updated_at,
        exported_at=post.exported_at,
        slide_count=len(post.slides),
        cover_thumb_url=_post_cover_url(post),
    )


def post_detail_out(post: Post) -> PostDetailOut:
    base = post_out(post)
    slides = sorted(post.slides, key=lambda s: s.slide_order)
    return PostDetailOut(
        **base.model_dump(),
        slides=[collage_detail_out(s) for s in slides],
    )


def gallery_out(gallery: Gallery, cover: Photo | None = None) -> GalleryOut:
    return GalleryOut(
        id=gallery.id,
        name=gallery.name,
        slug=gallery.slug,
        description=gallery.description,
        cover_photo_id=gallery.cover_photo_id,
        layout=gallery.layout,
        force_theme=gallery.force_theme,
        accent_color=gallery.accent_color,
        visibility=gallery.visibility,
        allow_photo_downloads=gallery.allow_photo_downloads,
        allow_zip_download=gallery.allow_zip_download,
        share_enabled=gallery.share_enabled,
        display_order=gallery.display_order,
        created_at=gallery.created_at,
        photo_count=len(gallery.photo_links),
        cover_thumbnail_url=thumb_url(cover) if cover else None,
        has_password=bool(gallery.password_hash),
    )
