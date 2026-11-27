"""Open Graph share card for a gallery: a 1200x630 JPEG for link previews
(WhatsApp, iMessage, Slack, Discord, X, ...).

Every gallery is protected (assigned or password), so the card never shows a
real photo: the cover is pixelated + heavily blurred into a colour wash, with
the gallery name, a protection badge and the brand on top. Cards are cached on
disk, keyed by everything that's drawn, so edits produce a new file (and a new
?v= in the og:image URL, which busts the preview apps' caches too).
"""
import hashlib
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .config import settings
from .models import Gallery, Photo

W, H = 1200, 630
PAD = 80
RENDER_VERSION = "2"  # bump to re-render every cached card

CREAM_HI = (250, 243, 230)
CREAM = (241, 231, 214)
INK = (20, 17, 16)
INK_2 = (42, 35, 32)
EMBER = (214, 54, 43)
EMBER_DARK_MODE = (239, 90, 78)

_MARK = Path(__file__).parent / "assets" / "capybara-mark-cream-512.png"


def is_password_protected(gallery: Gallery) -> bool:
    return gallery.visibility == "password" and bool(gallery.password_hash)


def protection_label(gallery: Gallery) -> str:
    return "Password protected" if is_password_protected(gallery) else "Invite only"


def photo_count_label(n: int) -> str:
    return f"{n} photo" if n == 1 else f"{n} photos"


def _hex_to_rgb(value: str | None) -> tuple[int, int, int] | None:
    v = (value or "").lstrip("#")
    if len(v) not in (6, 8):
        return None
    try:
        return tuple(int(v[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return None


def card_version(gallery: Gallery, cover: Photo | None) -> str:
    parts = [
        RENDER_VERSION,
        str(gallery.id),
        gallery.name,
        protection_label(gallery),
        str(cover.id if cover else ""),
        str(len(gallery.photo_links)),
        gallery.accent_color or "",
    ]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


# A real TrueType font with wide glyph coverage (em dashes, accents, ...).
# Production: DejaVu from the image's fonts-dejavu-core package (Dockerfile).
# The other paths cover local dev on Windows/macOS. OG_FONT_PATH /
# OG_FONT_BOLD_PATH override.
_FONTS = {
    True: [
        os.environ.get("OG_FONT_BOLD_PATH", ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ],
    False: [
        os.environ.get("OG_FONT_PATH", ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ],
}


@lru_cache(maxsize=32)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in _FONTS[bold]:
        if path and Path(path).exists():
            return ImageFont.truetype(path, size)
    # Last resort: Pillow's bundled font (Latin-only, no bold).
    return ImageFont.load_default(size=size)  # type: ignore[return-value]


def _background(cover: Photo | None) -> Image.Image:
    src = None
    if cover is not None:
        for p in (cover.thumb_path, cover.display_path):
            if p and Path(p).exists():
                src = p
                break
    if src:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im = ImageOps.fit(im, (W, H), Image.Resampling.LANCZOS)
        # Pixelate first, then blur: no detail survives, only the colours.
        im = im.resize((32, 17), Image.Resampling.BILINEAR)
        im = im.resize((W, H), Image.Resampling.BICUBIC)
        im = im.filter(ImageFilter.GaussianBlur(28))
        return Image.blend(im, Image.new("RGB", (W, H), INK), 0.35)
    # No cover: a warm ink gradient.
    im = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(INK_2[k] * (1 - t) + INK[k] * t) for k in range(3)))
    return im


def _bottom_shade(im: Image.Image) -> Image.Image:
    """Darken the lower part so the text always reads on any cover."""
    shade = Image.new("L", (1, H))
    for y in range(H):
        t = max(0.0, (y / H - 0.25) / 0.75)
        shade.putpixel((0, y), int(215 * t**1.4))
    shade = shade.resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), INK), im, shade)


def _wrap(text: str, font: ImageFont.FreeTypeFont, width: int, max_lines: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if font.getlength(trial) <= width:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and font.getlength(last + "…") > width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


def _lock_icon(d: ImageDraw.ImageDraw, x: int, y: int, s: int, color) -> None:
    w = max(3, s // 7)
    d.arc([x + s * 0.18, y, x + s * 0.82, y + s * 0.75], 180, 360, fill=color, width=w)
    d.line([x + s * 0.18 + w / 2, y + s * 0.37, x + s * 0.18 + w / 2, y + s * 0.5], fill=color, width=w)
    d.line([x + s * 0.82 - w / 2, y + s * 0.37, x + s * 0.82 - w / 2, y + s * 0.5], fill=color, width=w)
    d.rounded_rectangle([x, y + s * 0.45, x + s, y + s * 1.05], radius=s // 6, fill=color)


def _person_icon(d: ImageDraw.ImageDraw, x: int, y: int, s: int, color) -> None:
    d.ellipse([x + s * 0.28, y, x + s * 0.72, y + s * 0.44], fill=color)
    d.pieslice([x, y + s * 0.5, x + s, y + s * 1.5], 180, 360, fill=color)


def render_card(gallery: Gallery, cover: Photo | None) -> Image.Image:
    im = _bottom_shade(_background(cover))
    d = ImageDraw.Draw(im)
    accent = _hex_to_rgb(gallery.accent_color) or EMBER_DARK_MODE

    # Protection badge (top-left pill).
    badge_font = _font(25, bold=True)
    label = f"{protection_label(gallery).upper()}  ·  {photo_count_label(len(gallery.photo_links)).upper()}"
    icon = 26
    tw = int(badge_font.getlength(label))
    bx, by, bh = PAD, PAD - 10, 56
    d.rounded_rectangle(
        [bx, by, bx + 24 + icon + 14 + tw + 26, by + bh],
        radius=bh // 2, fill=(20, 17, 16), outline=CREAM, width=2,
    )
    draw_icon = _lock_icon if is_password_protected(gallery) else _person_icon
    draw_icon(d, bx + 24, by + 13, icon, CREAM_HI)
    d.text((bx + 24 + icon + 14, by + bh / 2), label, font=badge_font, fill=CREAM_HI, anchor="lm")

    # Title (up to two lines, shrinking to fit), anchored above the footer.
    max_w = W - PAD * 2
    for size in (80, 72, 64, 58, 52):
        title_font = _font(size, bold=True)
        lines = _wrap(gallery.name, title_font, max_w, 2)
        if all(title_font.getlength(line) <= max_w for line in lines) and "…" not in lines[-1]:
            break
    line_h = int(size * 1.12)
    footer_y = H - PAD - 44
    title_bottom = footer_y - 46
    y = title_bottom - line_h * len(lines)
    d.rounded_rectangle([PAD, y - 34, PAD + 96, y - 26], radius=4, fill=accent)
    for line in lines:
        d.text((PAD, y), line, font=title_font, fill=CREAM_HI)
        y += line_h

    # Brand footer: capybara mark + wordmark.
    if _MARK.exists():
        with Image.open(_MARK) as mark:
            mark = mark.convert("RGBA").resize((48, 48), Image.Resampling.LANCZOS)
            im.paste(mark, (PAD, footer_y - 4), mark)
    word_font = _font(30, bold=True)
    wx = PAD + 62
    d.text((wx, footer_y + 20), "captionato", font=word_font, fill=CREAM_HI, anchor="lm")
    d.text((wx + word_font.getlength("captionato "), footer_y + 20), "photos",
           font=word_font, fill=EMBER_DARK_MODE, anchor="lm")
    return im


def card_path(gallery: Gallery, cover: Photo | None) -> Path:
    """Path of the cached card, rendering it first if needed."""
    out_dir = Path(settings.PHOTOS_THUMB_PATH) / "og"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{gallery.id}-{card_version(gallery, cover)}.jpg"
    if not path.exists():
        for old in out_dir.glob(f"{gallery.id}-*.jpg"):
            old.unlink(missing_ok=True)
        tmp = path.with_suffix(".tmp")
        render_card(gallery, cover).save(tmp, "JPEG", quality=88, optimize=True, progressive=True)
        tmp.replace(path)
    return path
