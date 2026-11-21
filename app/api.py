import json
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import get_model, model_payload
from app.config import settings
from app.database import get_db
from app.media import store_input
from app.models import User, Video, utc_now
from app.prompting import expand_video_script
from app.schemas import (
    OkResponse,
    PromptExpansionRequest,
    PromptExpansionResponse,
    SessionUserResponse,
    SUPPORTED_DURATIONS,
    VideoListResponse,
    VideoModelsResponse,
    VideoResponse,
)

router = APIRouter(prefix="/api")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(401, "Sign in as the local guest to continue.")
    user = db.get(User, user_id)
    if user is None:
        request.session.clear()
        raise HTTPException(401, "Your session has expired. Sign in again.")
    return user


def serialize_video(video: Video) -> VideoResponse:
    def as_utc_iso(value: datetime | None) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()

    return VideoResponse(
        id=video.id,
        status=video.status,
        prompt=video.prompt,
        source_prompt=video.source_prompt,
        prompt_mode=video.prompt_mode,
        script=video.script_text,
        negative_prompt=video.negative_prompt,
        model_id=video.model_id,
        settings=json.loads(video.settings_json),
        input_type=video.input_type,
        created_at=as_utc_iso(video.created_at),
        started_at=as_utc_iso(video.started_at),
        completed_at=as_utc_iso(video.completed_at),
        progress=video.progress,
        error=video.error_message,
        media_url=f"/api/videos/{video.id}/media" if video.status == "completed" and video.output_path else None,
        download_url=f"/api/videos/{video.id}/download" if video.status == "completed" and video.output_path else None,
    )


def managed_media_path(relative_path: str | None, folder: str) -> Path | None:
    if relative_path is None:
        return None
    root = (settings.media_dir / folder).resolve()
    path = (settings.media_dir / relative_path).resolve()
    return path if path.is_relative_to(root) else None


@router.get("/me", response_model=SessionUserResponse)
def me(user: User = Depends(current_user)) -> dict:
    return {"id": user.id, "username": user.username, "display_name": user.display_name}


@router.post("/login/guest", response_model=SessionUserResponse)
def login_guest(request: Request, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(User.username == "guest"))
    if user is None:
        raise HTTPException(503, "The guest account is not initialized. Restart the application.")
    request.session.clear()
    request.session["user_id"] = user.id
    request.session["session_nonce"] = secrets.token_urlsafe(16)
    return {"id": user.id, "username": user.username, "display_name": user.display_name}


@router.post("/logout", response_model=OkResponse)
def logout(request: Request, _user: User = Depends(current_user)) -> dict:
    request.session.clear()
    return {"ok": True}


@router.get("/models", response_model=VideoModelsResponse)
def list_models(_user: User = Depends(current_user)) -> dict:
    return {"models": model_payload()}


@router.post("/prompts/expand", response_model=PromptExpansionResponse)
async def expand_prompt(
    payload: PromptExpansionRequest,
    _user: User = Depends(current_user),
) -> dict:
    prompt = payload.prompt.strip()
    if not prompt:
        raise HTTPException(422, "Add an idea or plot before preparing a script.")
    return await expand_video_script(prompt, payload.mode, payload.duration)


@router.get("/videos", response_model=VideoListResponse)
def list_videos(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    videos = db.scalars(
        select(Video)
        .where(Video.user_id == user.id)
        .order_by(Video.created_at.desc())
        .limit(50)
    ).all()
    return {"videos": [serialize_video(video) for video in videos]}


@router.post("/videos", status_code=202, response_model=VideoResponse)
async def create_video(
    prompt: str = Form(..., max_length=2000),
    model_id: str = Form(...),
    source_prompt: str | None = Form(None, max_length=2000),
    prompt_mode: str = Form("direct"),
    script_text: str = Form("", max_length=5000),
    negative_prompt: str = Form("", max_length=1000),
    steps: int = Form(20, ge=10, le=50),
    guidance_scale: float = Form(5.0, ge=1.0, le=10.0),
    seed: int = Form(-1, ge=-1, le=2_147_483_647),
    duration: int = Form(3, ge=3, le=300),
    aspect_ratio: str = Form("landscape"),
    resolution: str = Form("480p"),
    input_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    prompt = prompt.strip()
    if not prompt:
        raise HTTPException(422, "Write a prompt before generating.")
    if prompt_mode not in {"direct", "idea", "story", "video-edit"}:
        raise HTTPException(422, "Choose a direct prompt, idea, story, or video-edit workflow.")
    if prompt_mode in {"idea", "story"} and (not source_prompt or not script_text.strip()):
        raise HTTPException(422, "Prepare a video script before generating from an idea or story.")
    try:
        model = get_model(model_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if prompt_mode == "video-edit" and model.task != "video-to-video":
        raise HTTPException(422, "Choose the Wan VACE video-edit model for this workflow.")
    if model.task == "video-to-video" and prompt_mode != "video-edit":
        raise HTTPException(422, "Choose the video-edit workflow for the Wan VACE model.")
    if resolution not in model.resolutions:
        supported = ", ".join(model.resolutions)
        raise HTTPException(422, f"The selected model supports these resolutions: {supported}.")
    if aspect_ratio not in {"landscape", "portrait"}:
        raise HTTPException(422, "Choose landscape or portrait aspect ratio.")
    if duration not in SUPPORTED_DURATIONS:
        choices = ", ".join(map(str, SUPPORTED_DURATIONS))
        raise HTTPException(422, f"Choose a supported duration in seconds: {choices}.")
    if model.task == "image-to-video" and input_file is None:
        raise HTTPException(422, "Add an image or short video reference for this model.")
    if model.task == "video-to-video":
        if input_file is None:
            raise HTTPException(422, "Add an MP4, MOV, or WebM source clip for video editing.")
        if not (input_file.content_type or "").lower().startswith("video/"):
            raise HTTPException(415, "The video-edit model requires an MP4, MOV, or WebM source clip.")
    if model.task == "text-to-video" and input_file is not None:
        raise HTTPException(422, "This model only supports text-to-video. Select the image-to-video model for a reference.")

    input_path = None
    input_type = None
    if input_file is not None:
        input_path, input_type = await store_input(input_file)
        if input_type not in {"image", "video"}:
            raise HTTPException(415, "Unsupported reference media.")

    frames = duration * model.fps + 1
    dimensions = {
        "480p": {"landscape": (832, 480), "portrait": (480, 832)},
        "720p": {"landscape": (1280, 720), "portrait": (720, 1280)},
    }
    if model.base_dimensions is not None:
        base_width, base_height = model.base_dimensions
        width, height = (
            (base_width, base_height)
            if aspect_ratio == "landscape"
            else (base_height, base_width)
        )
    else:
        width, height = dimensions[resolution][aspect_ratio]
    actual_seed = secrets.randbelow(2_147_483_648) if seed == -1 else seed
    video = Video(
        id=str(uuid.uuid4()),
        user_id=user.id,
        status="queued",
        prompt=prompt,
        source_prompt=(source_prompt or prompt).strip(),
        prompt_mode=prompt_mode,
        script_text=script_text.strip(),
        negative_prompt=negative_prompt.strip(),
        model_id=model.id,
        settings_json=json.dumps(
            {
                "steps": steps,
                "guidance_scale": guidance_scale,
                "seed": actual_seed,
                "duration": duration,
                "num_frames": frames,
                "fps": model.fps,
                "width": width,
                "height": height,
                "aspect_ratio": aspect_ratio,
                "resolution": resolution,
            }
        ),
        input_path=input_path,
        input_type=input_type,
        created_at=utc_now(),
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return serialize_video(video)


@router.get("/videos/{video_id}", response_model=VideoResponse)
def get_video(
    video_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    video = db.get(Video, video_id)
    if video is None or video.user_id != user.id:
        raise HTTPException(404, "Video not found.")
    return serialize_video(video)


@router.post("/videos/{video_id}/cancel", response_model=VideoResponse)
def cancel_video(
    video_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    video = db.get(Video, video_id)
    if video is None or video.user_id != user.id:
        raise HTTPException(404, "Video not found.")
    if video.status == "queued":
        video.status = "cancelled"
        video.completed_at = utc_now()
    elif video.status == "processing":
        video.status = "cancelling"
    elif video.status != "cancelling":
        raise HTTPException(409, "Only queued or processing renders can be cancelled.")
    db.commit()
    db.refresh(video)
    return serialize_video(video)


@router.get("/videos/{video_id}/media")
def get_video_media(
    video_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> FileResponse:
    video = db.get(Video, video_id)
    if video is None or video.user_id != user.id or video.status != "completed" or not video.output_path:
        raise HTTPException(404, "Video not found.")
    path = managed_media_path(video.output_path, "outputs")
    if path is None or not path.is_file():
        raise HTTPException(404, "Video media is missing.")
    return FileResponse(path, media_type="video/mp4")


@router.get("/videos/{video_id}/download")
def download_video(
    video_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> FileResponse:
    video = db.get(Video, video_id)
    if video is None or video.user_id != user.id or video.status != "completed" or not video.output_path:
        raise HTTPException(404, "Video not found.")
    path = managed_media_path(video.output_path, "outputs")
    if path is None or not path.is_file():
        raise HTTPException(404, "Video media is missing.")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"local-video-{video.id}.mp4",
    )


@router.post("/videos/{video_id}/retry", response_model=VideoResponse)
def retry_video(
    video_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    video = db.get(Video, video_id)
    if video is None or video.user_id != user.id:
        raise HTTPException(404, "Video not found.")
    if video.status not in {"failed", "cancelled"}:
        raise HTTPException(409, "Only failed or cancelled videos can be queued again.")
    video.status = "queued"
    video.started_at = None
    video.completed_at = None
    video.error_message = None
    video.progress = 0
    db.commit()
    db.refresh(video)
    return serialize_video(video)


@router.delete("/videos/{video_id}", response_model=OkResponse)
def delete_video(
    video_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict:
    video = db.get(Video, video_id)
    if video is None or video.user_id != user.id:
        raise HTTPException(404, "Video not found.")
    if video.status in {"processing", "cancelling"}:
        raise HTTPException(409, "A render cannot be removed while it is stopping or processing.")
    paths = [
        managed_media_path(video.input_path, "inputs"),
        managed_media_path(video.output_path, "outputs"),
    ]
    db.delete(video)
    db.commit()
    for path in paths:
        if path is not None:
            path.unlink(missing_ok=True)
    return {"ok": True}
