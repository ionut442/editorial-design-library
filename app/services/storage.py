"""Content-addressed image storage.

Images are written to a staging file, validated (structure, real AVIF decode and
measured dimensions, size limits), then moved into `media/assets/<xx>/<sha>.avif`.
The storage key is derived from the bytes, so identical uploads reuse one file and
a failed upload can never publish a partial image.

A file rename and a SQLite commit are not one atomic transaction. Publication
order is therefore: files first, database second. A crash between the two leaves
unreferenced (harmless, reusable) image files, never a database row whose image
is missing.
"""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from app.config import Settings
from app.models import StoredImage

logger = logging.getLogger("edl.storage")

CHUNK_SIZE = 256 * 1024
AVIF_BRANDS = (b"avif", b"avis")


class StorageError(Exception):
    """A stored file failed validation; `status_code` is the HTTP status to use."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def looks_like_avif(header: bytes) -> bool:
    """A minimal structural check: an ISO-BMFF ftyp box naming an AVIF brand."""
    if len(header) < 12 or header[4:8] != b"ftyp":
        return False
    return any(brand in header[:32] for brand in AVIF_BRANDS)


class Storage:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.assets_dir = settings.media_dir / "assets"
        self.staging_dir = settings.media_dir / "staging"

    def path_for(self, storage_key: str) -> Path:
        """Resolve a stored key, refusing anything outside the media directory."""
        root = self.settings.media_dir.resolve()
        candidate = (root / storage_key).resolve()
        if candidate != root and root not in candidate.parents:
            raise StorageError("Stored path is outside the media directory", 404)
        return candidate

    async def store_upload(self, upload: UploadFile) -> StoredImage:
        """Stream one upload into storage, validating it before publication."""
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        staging = self.staging_dir / f"incoming-{uuid.uuid4().hex}.part"
        digest = hashlib.sha256()
        header = b""
        total = 0

        try:
            with staging.open("wb") as handle:
                while chunk := await upload.read(CHUNK_SIZE):
                    if not header:
                        header = chunk[:32]
                    total += len(chunk)
                    if total > self.settings.max_upload_bytes:
                        raise StorageError(
                            f"Image exceeds the {self.settings.max_upload_bytes} byte limit",
                            413,
                        )
                    digest.update(chunk)
                    handle.write(chunk)
                handle.flush()
                os.fsync(handle.fileno())

            if total == 0:
                raise StorageError("The uploaded file is empty")
            if not looks_like_avif(header):
                raise StorageError("The uploaded file is not an AVIF image")

            width, height = self._measure(staging)

            sha256 = digest.hexdigest()
            relative = f"assets/{sha256[:2]}/{sha256}.avif"
            destination = self.assets_dir / sha256[:2] / f"{sha256}.avif"
            destination.parent.mkdir(parents=True, exist_ok=True)

            if destination.exists() and destination.stat().st_size == total:
                staging.unlink(missing_ok=True)
            else:
                os.replace(staging, destination)

            return StoredImage(
                sha256=sha256,
                storage_key=relative,
                width=width,
                height=height,
                size_bytes=total,
            )
        finally:
            staging.unlink(missing_ok=True)

    def _measure(self, path: Path) -> tuple[int, int]:
        """Decode the image header to record real dimensions, bounded in pixels."""
        try:
            with Image.open(path) as image:
                if image.format != "AVIF":
                    raise StorageError("The uploaded file is not an AVIF image")
                width, height = image.size
        except StorageError:
            raise
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise StorageError(f"The AVIF image cannot be read: {exc}") from exc

        if width <= 0 or height <= 0:
            raise StorageError("The AVIF image has no usable dimensions")
        if width * height > self.settings.max_image_pixels:
            raise StorageError(
                f"Image is larger than the {self.settings.max_image_pixels} pixel limit",
                413,
            )
        return width, height
