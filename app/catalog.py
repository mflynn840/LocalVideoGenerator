from dataclasses import dataclass
from typing import Literal

from app.config import settings


@dataclass(frozen=True)
class VideoModel:
    id: str
    name: str
    repo_id: str
    task: str
    description: str
    resolution: str
    resolutions: tuple[Literal["480p", "720p"], ...]
    estimated_vram: str
    min_vram_gb: float
    offload_mode: Literal["auto", "sequential"] = "auto"
    default: bool = False


MODELS = {
    "wan-t2v-1.3b": VideoModel(
        id="wan-t2v-1.3b",
        name="Wan 2.1 · Text to Video",
        repo_id="Wan-AI/Wan2.1-T2V-1.3B-Diffusers",
        task="text-to-video",
        description="Fastest local option; a good starting point for 16 GB GPUs.",
        resolution="480p / 720p",
        resolutions=("480p", "720p"),
        estimated_vram="~8 GB",
        min_vram_gb=10,
        default=True,
    ),
    "wan-t2v-14b": VideoModel(
        id="wan-t2v-14b",
        name="Wan 2.1 · Text to Video · 14B",
        repo_id="Wan-AI/Wan2.1-T2V-14B-Diffusers",
        task="text-to-video",
        description="High-capacity 480p/720p generation; very slow with layer-by-layer RAM offload.",
        resolution="480p / 720p",
        resolutions=("480p", "720p"),
        estimated_vram="Uses system RAM offload",
        min_vram_gb=16,
        offload_mode="sequential",
    ),
    "wan-i2v-14b": VideoModel(
        id="wan-i2v-14b",
        name="Wan 2.1 · Image to Video · 14B · 480p",
        repo_id="Wan-AI/Wan2.1-I2V-14B-480P-Diffusers",
        task="image-to-video",
        description="Image/first-frame animation; uses layer-by-layer RAM offload and runs slowly.",
        resolution="480p",
        resolutions=("480p",),
        estimated_vram="Uses system RAM offload",
        min_vram_gb=16,
        offload_mode="sequential",
    ),
    "wan-i2v-14b-720p": VideoModel(
        id="wan-i2v-14b-720p",
        name="Wan 2.1 · Image to Video · 14B · 720p",
        repo_id="Wan-AI/Wan2.1-I2V-14B-720P-Diffusers",
        task="image-to-video",
        description="High-definition image/first-frame animation; requires substantial RAM and runs slowly.",
        resolution="720p",
        resolutions=("720p",),
        estimated_vram="Uses system RAM offload",
        min_vram_gb=16,
        offload_mode="sequential",
    ),
}


def get_model(model_id: str) -> VideoModel:
    try:
        return MODELS[model_id]
    except KeyError as exc:
        raise ValueError(f"Unknown video model: {model_id}") from exc


def model_payload() -> list[dict[str, str | bool | list[str]]]:
    return [
        {
            "id": model.id,
            "name": model.name,
            "task": model.task,
            "description": model.description,
            "resolution": model.resolution,
            "resolutions": list(model.resolutions),
            "estimated_vram": model.estimated_vram,
            "default": model.id == settings.default_model if settings.default_model in MODELS else model.default,
        }
        for model in MODELS.values()
    ]
