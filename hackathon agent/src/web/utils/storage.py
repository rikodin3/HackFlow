"""File storage management utility with local disk upload backend."""

import os
from pathlib import Path
import shutil
from typing import Optional, Tuple
from uuid import uuid4
from fastapi import UploadFile

from src.settings import DATA_DIR

UPLOAD_DIR = DATA_DIR / "uploads"
ALLOWED_AVATAR_MIMETYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5MB Limit


def save_avatar_file(upload_file: UploadFile, owner_id: int) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    """Save an avatar file to storage. Returns (storage_path, size_bytes, error_message)."""
    # 1. Validate File Mime-Type
    mime_type = upload_file.content_type
    if mime_type not in ALLOWED_AVATAR_MIMETYPES:
        return None, None, f"Unsupported file type: {mime_type}. Allowed: JPEG, PNG, GIF, WEBP."

    # Ensure upload directory exists
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    # 2. Generate secure unique filename
    extension = Path(upload_file.filename).suffix
    if not extension:
        # Fallback extension matching mime-type
        extension = f".{mime_type.split('/')[-1]}"

    unique_filename = f"avatar_{owner_id}_{uuid4().hex}{extension}"
    target_path = UPLOAD_DIR / unique_filename

    # 3. Stream upload to disk to avoid reading large files into memory
    size_bytes = 0
    try:
        with open(target_path, "wb") as buffer:
            while chunk := upload_file.file.read(8192):
                size_bytes += len(chunk)
                if size_bytes > MAX_FILE_SIZE_BYTES:
                    # Cleanup on limit exceed
                    buffer.close()
                    os.unlink(target_path)
                    return None, None, f"File size exceeds maximum limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)}MB."
                buffer.write(chunk)

        # Return relative storage path for DB storage
        relative_path = f"uploads/{unique_filename}"
        return relative_path, size_bytes, None

    except Exception as e:
        # Cleanup file on write exception
        if os.path.exists(target_path):
            os.unlink(target_path)
        return None, None, f"File write error: {str(e)}"


def delete_file(storage_path: str) -> bool:
    """Delete a file from the local storage backend."""
    if not storage_path:
        return False
    # Pre-clean path parameter to prevent directory traversal
    filename = Path(storage_path).name
    target_path = UPLOAD_DIR / filename
    try:
        if target_path.exists() and target_path.is_file():
            os.unlink(target_path)
            return True
        return False
    except Exception:
        return False
