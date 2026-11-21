import json
import subprocess
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.config import settings

ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
ALLOWED_VIDEO_TYPES = {"video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm"}


async def store_input(upload: UploadFile) -> tuple[str, str]:
    content_type = (upload.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES and content_type not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(415, "Choose a JPG, PNG, WebP image or MP4, MOV, WebM video.")
    is_video = content_type in ALLOWED_VIDEO_TYPES
    suffix = (ALLOWED_VIDEO_TYPES if is_video else ALLOWED_IMAGE_TYPES)[content_type]
    input_type = "video" if is_video else "image"
    destination_dir = settings.media_dir / "inputs"
    destination_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4()}{suffix}"
    destination = destination_dir / name
    temporary = destination.with_suffix(destination.suffix + ".upload")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    size = 0
    try:
        with temporary.open("wb") as target:
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(413, f"Uploads must be smaller than {settings.max_upload_mb} MB.")
                target.write(chunk)
        if size == 0:
            raise HTTPException(400, "The uploaded file is empty.")
        if is_video:
            validate_video(temporary)
            temporary.replace(destination)
        else:
            validate_and_normalize_image(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()
    return f"inputs/{name}", input_type


def validate_and_normalize_image(source: Path, destination: Path) -> None:
    try:
        with Image.open(source) as image:
            image.verify()
        with Image.open(source) as image:
            if image.width * image.height > 40_000_000:
                raise HTTPException(413, "Reference images must be 40 megapixels or smaller.")
            image.convert("RGB").save(destination, format="PNG")
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(415, "The uploaded image is invalid or unsupported.") from exc
    finally:
        source.unlink(missing_ok=True)


def validate_video(path: Path) -> None:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "format=duration:stream=codec_type,width,height", "-of", "json", str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        metadata = json.loads(result.stdout)
        duration = float(metadata["format"]["duration"])
    except (subprocess.SubprocessError, ValueError) as exc:
        raise HTTPException(415, "The uploaded video could not be decoded.") from exc
    if duration <= 0 or duration > settings.max_video_seconds:
        raise HTTPException(400, f"Reference videos must be {settings.max_video_seconds} seconds or shorter.")
    video_streams = [stream for stream in metadata.get("streams", []) if stream.get("codec_type") == "video"]
    if not video_streams:
        raise HTTPException(415, "The uploaded file does not contain a video stream.")
    width = int(video_streams[0].get("width", 0))
    height = int(video_streams[0].get("height", 0))
    if width <= 0 or height <= 0 or width * height > 16_000_000:
        raise HTTPException(413, "Reference video frames must be 16 megapixels or smaller.")
