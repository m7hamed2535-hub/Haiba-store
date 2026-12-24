"""Persistent photo uploads backed by Neon Object Storage (S3-compatible)."""
import io
import os
import secrets
from pathlib import Path

from flask import current_app
from botocore.config import Config

try:
    from PIL import Image, ImageOps
except ImportError:  # Pillow is optional
    Image = None

MAX_BYTES = 12 * 1024 * 1024
MAX_SIDE = 2000


def _storage_configured():
    return all(os.environ.get(k) for k in (
        "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
        "AWS_ENDPOINT_URL_S3", "AWS_REGION", "HAIBA_STORAGE_BUCKET",
    ))


def _storage_endpoint() -> str:
    """Accept a Neon endpoint entered as either a host or a complete URL."""
    endpoint = os.environ.get("AWS_ENDPOINT_URL_S3", "").strip().rstrip("/")
    if endpoint and "://" not in endpoint:
        endpoint = "https://" + endpoint
    return endpoint


def _s3():
    if not _storage_configured():
        return None
    import boto3
    endpoint = _storage_endpoint()
    if not endpoint.startswith(("https://", "http://")):
        raise ValueError("HAIBA image storage endpoint is missing a valid URL scheme.")
    return boto3.client(
        "s3",
        region_name=os.environ["AWS_REGION"],
        endpoint_url=endpoint,
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        # Neon Object Storage requires S3 path-style addressing and SigV4.
        config=Config(
            s3={"addressing_style": "path"},
            signature_version="s3v4",
        ),
    )


def _sniff(head: bytes):
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None, None


def save_upload(storage) -> str:
    """Validate, optimize and persist an image; return its stable object filename."""
    data = storage.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"{storage.filename}: photo is larger than 12 MB.")
    ext, content_type = _sniff(data[:16])
    if not ext:
        raise ValueError(f"{storage.filename}: use a JPG, PNG or WebP photo.")
    if Image is not None:
        try:
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            if img.mode in ("RGBA", "LA", "P"):
                img.convert("RGBA").save(out, "PNG", optimize=True)
                ext, content_type = "png", "image/png"
            else:
                img.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
                ext, content_type = "jpg", "image/jpeg"
            data = out.getvalue()
        except Exception as exc:
            raise ValueError(f"{storage.filename}: this file could not be read as a photo.") from exc

    name = f"{secrets.token_hex(12)}.{ext}"
    client = _s3()
    if client is not None:
        try:
            client.put_object(
                Bucket=os.environ["HAIBA_STORAGE_BUCKET"],
                Key=f"uploads/{name}",
                Body=data,
                ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )
        except Exception as exc:
            current_app.logger.exception(
                "Neon image upload failed (bucket=%s, endpoint=%s, region=%s)",
                os.environ.get("HAIBA_STORAGE_BUCKET", ""),
                _storage_endpoint(),
                os.environ.get("AWS_REGION", ""),
            )
            raise ValueError("Image storage is temporarily unavailable. Nothing was saved; please retry.") from exc
    else:
        (Path(current_app.config["UPLOAD_DIR"]) / name).write_bytes(data)
    return name


def read_upload(name: str):
    """Return (bytes, MIME type) from object storage, falling back to legacy local files."""
    if not name or "/" in name or "\\" in name:
        raise FileNotFoundError(name)
    client = _s3()
    if client is not None:
        try:
            obj = client.get_object(
                Bucket=os.environ["HAIBA_STORAGE_BUCKET"],
                Key=f"uploads/{name}",
            )
            return obj["Body"].read(), obj.get("ContentType") or "application/octet-stream"
        except Exception:
            # Older uploads may still exist on the instance disk.
            pass
    path = Path(current_app.config["UPLOAD_DIR"]) / name
    if path.is_file():
        from mimetypes import guess_type
        return path.read_bytes(), guess_type(name)[0] or "application/octet-stream"
    raise FileNotFoundError(name)


def delete_upload(name: str):
    """Remove an uploaded file. Built-in sample images (seed/...) are never deleted."""
    if name and "/" not in name and "\\" not in name:
        client = _s3()
        if client is not None:
            try:
                client.delete_object(
                    Bucket=os.environ["HAIBA_STORAGE_BUCKET"],
                    Key=f"uploads/{name}",
                )
            except Exception:
                current_app.logger.exception("Could not delete image object %s", name)
        (Path(current_app.config["UPLOAD_DIR"]) / name).unlink(missing_ok=True)


def url_for_image(name: str) -> str:
    from flask import url_for
    if not name:
        return url_for("static", filename="img/no-photo.svg")
    if name.startswith("seed/"):
        # Seed records store paths relative to the image asset directory.
        # The files live under static/img/, not static/seed/.
        return url_for("static", filename=f"img/{name.split('/', 1)[1]}")
    return url_for("public.media_file", name=name)
