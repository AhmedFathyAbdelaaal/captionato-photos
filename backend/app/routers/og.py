"""Link-preview pages for shared gallery links.

Preview bots (WhatsApp, iMessage, Slack, Discord, X, ...) don't run the
Angular app, so they'd only see the generic tags in index.html. The frontend's
nginx sends those bots' requests for /galleries/<slug> here instead, and also
proxies /og/* so the card image lives on the site's own domain.

What a preview reveals, by design: the gallery's name, description, photo
count, whether it's password- or invite-protected, and a blurred colour wash of
the cover (see og_card). Never a real photo or a signed image URL.
"""
from html import escape

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..deps import get_db
from ..models import Gallery, GalleryPhoto, Photo
from ..og_card import (
    card_path,
    card_version,
    is_password_protected,
    photo_count_label,
)

router = APIRouter(prefix="/og", tags=["link previews"])

SITE_NAME = "Captionato Photos"
SITE_DESCRIPTION = "A calm, living archive of photography. Stay soft. Ship sharp."
PREVIEW_CACHE = {"Cache-Control": "public, max-age=86400"}


def _load(db: Session, slug: str) -> Gallery | None:
    return db.scalar(
        select(Gallery)
        .where(Gallery.slug == slug)
        .options(selectinload(Gallery.photo_links).selectinload(GalleryPhoto.photo))
    )


def _cover(gallery: Gallery) -> Photo | None:
    links = sorted(gallery.photo_links, key=lambda link: link.display_order)
    if gallery.cover_photo_id:
        for link in links:
            if link.photo_id == gallery.cover_photo_id:
                return link.photo
    return links[0].photo if links else None


def _description(gallery: Gallery) -> str:
    count = photo_count_label(len(gallery.photo_links))
    if is_password_protected(gallery):
        status_text = f"🔒 Password protected · {count}"
    else:
        status_text = f"👤 Invite only, sign in to view · {count}"
    desc = " ".join((gallery.description or "").split())
    if len(desc) > 160:
        desc = desc[:157].rstrip() + "…"
    if not desc:
        return status_text
    joiner = " " if desc[-1] in ".!?…" else " — "
    return f"{desc}{joiner}{status_text}"


def _page(*, title: str, description: str, url: str, image: str, image_alt: str,
          theme: str, image_size: tuple[int, int] | None) -> str:
    e = lambda v: escape(v, quote=True)  # noqa: E731
    # People who land here get bounced to the app; ?from=preview makes nginx
    # serve the app even if their browser looks like a preview bot.
    go = f"{url}?from=preview"
    size = (
        f'<meta property="og:image:width" content="{image_size[0]}">'
        f'<meta property="og:image:height" content="{image_size[1]}">'
        if image_size else ""
    )
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<title>{e(title)} · {SITE_NAME}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(url)}">
<meta name="theme-color" content="{e(theme)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(image)}">
<meta property="og:image:alt" content="{e(image_alt)}">
{size}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(description)}">
<meta name="twitter:image" content="{e(image)}">
<meta http-equiv="refresh" content="0; url={e(go)}">
</head><body><p><a href="{e(go)}">{e(title)}</a></p></body></html>
"""


@router.get("/galleries/{slug}", response_class=HTMLResponse)
def gallery_preview(slug: str, db: Session = Depends(get_db)):
    site = settings.public_site_url
    gallery = _load(db, slug)
    if gallery is None:
        # Unknown slug: the generic site preview (no "doesn't exist" signal).
        return HTMLResponse(_page(
            title=SITE_NAME, description=SITE_DESCRIPTION, url=f"{site}/",
            image=f"{site}/assets/brand/og-image.png", image_alt=SITE_NAME,
            theme="#d6362b", image_size=(1200, 630),
        ), headers=PREVIEW_CACHE)
    cover = _cover(gallery)
    version = card_version(gallery, cover)
    return HTMLResponse(_page(
        title=gallery.name,
        description=_description(gallery),
        url=f"{site}/galleries/{gallery.slug}",
        image=f"{site}/og/galleries/{gallery.slug}/card.jpg?v={version}",
        image_alt=f"{gallery.name} — a protected gallery on {SITE_NAME}",
        theme=gallery.accent_color or "#d6362b",
        image_size=(1200, 630),
    ), headers=PREVIEW_CACHE)


@router.get("/galleries/{slug}/card.jpg")
def gallery_card(slug: str, db: Session = Depends(get_db)):
    gallery = _load(db, slug)
    if gallery is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gallery not found")
    return FileResponse(
        card_path(gallery, _cover(gallery)), media_type="image/jpeg", headers=PREVIEW_CACHE
    )
