"""Photo Storage Adapter Service (`local` + `cloudinary`) enforcing NFR-05.

In plain words:
- Inspects actual file header bytes ("magic bytes") so a renamed non-image file
  (like `.exe` or `.html` renamed to `.jpg`) is rejected before touching storage.
- Enforces `MAX_UPLOAD_SIZE_MB` so oversized files cannot flood disk or bandwidth.
- Uses an Adapter interface so switching between `STORAGE_PROVIDER="local"` and
  `STORAGE_PROVIDER="cloudinary"` in `.env` requires zero changes in route code.
"""

import io
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings


@dataclass(frozen=True)
class StoredMediaFile:
    storage_provider: str
    storage_key: str
    file_url: str
    mime_type: str
    file_size_bytes: int


def _max_upload_bytes() -> int:
    return settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


def detect_and_validate_image_bytes(raw_bytes: bytes) -> tuple[str, str]:
    """Validate file size and magic-byte image signature (NFR-05).

    Returns `(mime_type, safe_extension)` or raises HTTPException (400 / 413).
    """
    size = len(raw_bytes)
    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if size > _max_upload_bytes():
        raise HTTPException(
            status_code=413,
            detail=(
                f"Image exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
            ),
        )

    # Check binary magic headers rather than trusting client Content-Type or filename
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return ("image/jpeg", "jpg")
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/png", "png")
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        return ("image/webp", "webp")

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported image format. Only JPEG, PNG, and WEBP images are allowed.",
    )


class BaseStorageAdapter(ABC):
    """Common interface implemented by both Local and Cloudinary storage providers."""

    @abstractmethod
    def save_image(self, upload_file: UploadFile, subfolder: str) -> StoredMediaFile:
        """Validate and store an uploaded image, returning metadata for `complaint_media`."""

    @abstractmethod
    def delete_file(self, storage_key: str) -> None:
        """Best-effort cleanup if a subsequent database transaction fails."""


class LocalStorageAdapter(BaseStorageAdapter):
    """Stores validated images under `backend/uploads/<subfolder>/` during local dev."""

    def save_image(self, upload_file: UploadFile, subfolder: str) -> StoredMediaFile:
        raw_bytes = upload_file.file.read(_max_upload_bytes() + 1)
        mime_type, ext = detect_and_validate_image_bytes(raw_bytes)

        clean_subfolder = subfolder.strip("/\\")
        filename = f"{uuid.uuid4().hex}.{ext}"
        relative_key = f"{clean_subfolder}/{filename}"

        target_dir = settings.local_uploads_path / clean_subfolder
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / filename
        target_path.write_bytes(raw_bytes)

        base_url = settings.PUBLIC_BASE_URL.rstrip("/")
        file_url = f"{base_url}/uploads/{relative_key}"

        return StoredMediaFile(
            storage_provider="local",
            storage_key=relative_key,
            file_url=file_url,
            mime_type=mime_type,
            file_size_bytes=len(raw_bytes),
        )

    def delete_file(self, storage_key: str) -> None:
        try:
            target = (settings.local_uploads_path / storage_key).resolve()
            root = settings.local_uploads_path.resolve()
            if root in target.parents and target.is_file():
                target.unlink(missing_ok=True)
        except OSError:
            pass


class CloudinaryStorageAdapter(BaseStorageAdapter):
    """Uploads validated images directly to Cloudinary (`STORAGE_PROVIDER="cloudinary"`)."""

    def __init__(self) -> None:
        if not (
            settings.CLOUDINARY_CLOUD_NAME
            and settings.CLOUDINARY_API_KEY
            and settings.CLOUDINARY_API_SECRET
        ):
            raise RuntimeError(
                "STORAGE_PROVIDER is set to 'cloudinary', but CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY, or CLOUDINARY_API_SECRET is missing in .env."
            )
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
            secure=True,
        )

    def save_image(self, upload_file: UploadFile, subfolder: str) -> StoredMediaFile:
        raw_bytes = upload_file.file.read(_max_upload_bytes() + 1)
        mime_type, _ext = detect_and_validate_image_bytes(raw_bytes)

        folder = f"{settings.CLOUDINARY_FOLDER.strip('/')}/{subfolder.strip('/')}"
        public_id = uuid.uuid4().hex

        try:
            result = cloudinary.uploader.upload(
                io.BytesIO(raw_bytes),
                folder=folder,
                public_id=public_id,
                resource_type="image",
                overwrite=False,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to upload image to cloud storage. Please try again.",
            ) from exc

        return StoredMediaFile(
            storage_provider="cloudinary",
            storage_key=str(result["public_id"]),
            file_url=str(result["secure_url"]),
            mime_type=mime_type,
            file_size_bytes=len(raw_bytes),
        )

    def delete_file(self, storage_key: str) -> None:
        try:
            cloudinary.uploader.destroy(storage_key, resource_type="image")
        except Exception:
            pass


def get_storage_adapter() -> BaseStorageAdapter:
    """Return the configured storage adapter (`local` or `cloudinary`)."""
    if settings.STORAGE_PROVIDER == "cloudinary":
        return CloudinaryStorageAdapter()
    return LocalStorageAdapter()
