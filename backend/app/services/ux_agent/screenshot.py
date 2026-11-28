"""Screenshot safety and Groq image-size handling."""
from __future__ import annotations

import base64
import io
import os
from pathlib import Path

from app.core.config import REPO_DIR, get_settings

DEFAULT_MAX_IMAGE_MB = 4.0
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
_MAX_WIDTHS = (1280, 1024, 800, 640, 480)
_MAX_HEIGHT = 2000
# 32x32 RGB PNG used by the preflight image-capability check (Groq minimum).
TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAKElEQVR42u3NQQEAAAQEMPTvfErw2wqsk9SnqWcCgUAgEAgEAoHgygLH8QM9BsqtpQAAAABJRU5ErkJggg=="
)


def tiny_png() -> bytes:
    return base64.b64decode(TINY_PNG_B64)


def _is_under(path: Path, root: Path) -> bool:
    try:
        return os.path.commonpath([os.path.normcase(str(path)), os.path.normcase(str(root))]) == os.path.normcase(
            str(root)
        )
    except ValueError:
        return False


def resolve_screenshot_path(path: str | Path, roots: list[Path] | None = None) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = REPO_DIR / candidate
    candidate = candidate.resolve()
    allowed = [root.resolve() for root in (roots or [REPO_DIR, Path(get_settings().artifacts_dir)])]
    if not any(_is_under(candidate, root) for root in allowed):
        raise ValueError("screenshot path is outside the allowed roots")
    # The file is sent to an external model, so only images: never .env, configs or source files.
    if candidate.suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError("screenshot path must be a .png, .jpg, .jpeg or .webp image")
    return candidate


def prepare_image(path: str | Path | None, max_mb: float | None = None) -> tuple[bytes | None, bool, str | None]:
    """Return ``(bytes, skipped, reason)`` with bytes under the provider limit when possible."""
    limit = int((max_mb if max_mb is not None else float(os.environ.get("UX_MAX_IMAGE_MB", DEFAULT_MAX_IMAGE_MB)))
                * 1024 * 1024)
    if path is None:
        return None, True, "no_screenshot"
    image_path = Path(path)
    if not image_path.exists():
        return None, True, "missing_file"
    raw = image_path.read_bytes()
    if len(raw) <= limit:
        return raw, False, None
    try:
        from PIL import Image
    except ImportError:
        return None, True, "too_large_no_pillow"

    try:
        image = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        return None, True, "unreadable_image"

    for width in _MAX_WIDTHS:
        candidate = image.copy()
        candidate.thumbnail((width, _MAX_HEIGHT))
        buffer = io.BytesIO()
        candidate.save(buffer, format="PNG", optimize=True)
        data = buffer.getvalue()
        if len(data) <= limit:
            return data, False, None
    return None, True, "too_large"
