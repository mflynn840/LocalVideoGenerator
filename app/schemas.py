from typing import Literal

from pydantic import BaseModel, Field

SUPPORTED_DURATIONS = (3, 5, 8, 10, 20, 30, 60, 120, 180, 300)
VideoDuration = Literal[3, 5, 8, 10, 20, 30, 60, 120, 180, 300]


class SessionUserResponse(BaseModel):
    id: int
    username: str
    display_name: str


class VideoModelResponse(BaseModel):
    id: str
    name: str
    task: Literal["text-to-video", "image-to-video", "video-to-video"]
    description: str
    resolution: str
    resolutions: list[Literal["480p", "720p"]]
    estimated_vram: str
    fps: Literal[16, 24]
    quality_tier: Literal["fast", "medium", "good"]
    default: bool


class VideoModelsResponse(BaseModel):
    models: list[VideoModelResponse]


class PromptExpansionRequest(BaseModel):
    mode: Literal["idea", "story"]
    prompt: str = Field(min_length=1, max_length=2000)
    duration: VideoDuration = 3


class PromptExpansionResponse(BaseModel):
    title: str
    script: str
    video_prompt: str


class VideoSettingsResponse(BaseModel):
    steps: int
    guidance_scale: float
    seed: int
    duration: VideoDuration
    num_frames: int
    fps: Literal[16, 24] = 16
    width: int
    height: int
    aspect_ratio: Literal["landscape", "portrait"]
    resolution: Literal["480p", "720p"] = "480p"


class VideoResponse(BaseModel):
    id: str
    status: Literal["queued", "processing", "cancelling", "cancelled", "completed", "failed"]
    prompt: str
    source_prompt: str | None
    prompt_mode: Literal["direct", "idea", "story", "video-edit"]
    script: str
    negative_prompt: str
    model_id: str
    settings: VideoSettingsResponse
    input_type: Literal["image", "video"] | None
    created_at: str | None
    started_at: str | None
    completed_at: str | None
    progress: int
    error: str | None
    media_url: str | None
    download_url: str | None


class VideoListResponse(BaseModel):
    videos: list[VideoResponse]


class OkResponse(BaseModel):
    ok: bool
