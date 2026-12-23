"""Photo uploads. Files are re-encoded (when Pillow is present) and renamed."""
import io
import secrets
from pathlib import Path

from flask import current_app

try:
    from PIL import Image, ImageOps
except ImportError:  # Pillow is optional
    Image = None

MAX_BYTES = 12 * 1024 * 1024
MAX_SIDE = 2000


def _sniff(head: bytes):
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_upload(storage) -> str:
    """Return the stored filename, or raise ValueError with a readable reason."""
    data = storage.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"{storage.filename}: photo is larger than 12 MB.")
    ext = _sniff(data[:16])
    if not ext:
        raise ValueError(f"{storage.filename}: use a JPG, PNG or WebP photo.")
    if Image is not None:
        try:
            img = Image.open(io.BytesIO(data))
            img = ImageOps.exif_transpose(img)  # respect phone rotation, then drop metadata
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            if img.mode in ("RGBA", "LA", "P"):
                img.convert("RGBA").save(out, "PNG", optimize=True)
                ext = "png"
            else:
                img.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
                ext = "jpg"
            data = out.getvalue()
        except Exception as exc:  # corrupt or hostile file
            raise ValueError(f"{storage.filename}: this file could not be read as a photo.") from exc
    name = f"{secrets.token_hex(12)}.{ext}"
    (Path(current_app.config["UPLOAD_DIR"]) / name).write_bytes(data)
    return name


def delete_upload(name: str):
    """Remove an uploaded file. Built-in sample images (seed/...) are never deleted."""
    if name and "/" not in name and "\\" not in name:
        (Path(current_app.config["UPLOAD_DIR"]) / name).unlink(missing_ok=True)


def url_for_image(name: str) -> str:
    from flask import url_for
    if not name:
        return url_for("static", filename="img/no-photo.svg")
    if name.startswith("seed/"):
        return url_for("static", filename=name)
    return url_for("public.media", name=name)
