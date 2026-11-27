from dataclasses import dataclass
from typing import Literal

from app.config import settings


@dataclass(frozen=True)
class VideoModel:
    id: str
    name: str
    repo_id: str
    task: Literal["text-to-video", "image-to-video", "video-to-video"]
    description: str
    resolution: str
    resolutions: tuple[Literal["480p", "720p"], ...]
    estimated_vram: str
    min_vram_gb: float
    fps: Literal[16, 24] = 16
    base_dimensions: tuple[int, int] | None = None
    quality_tier: Literal["fast", "medium", "good"] = "medium"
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
        estimated_vram="~8 GB plus inference workspace",
        min_vram_gb=16,
        quality_tier="fast",
        default=True,
    ),
    "wan-ti2v-5b": VideoModel(
        id="wan-ti2v-5b",
        name="Wan 2.2 TI2V 5B · Text to Video",
        repo_id="Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        task="text-to-video",
        description="Higher-detail native 720p/24 fps; sequential RAM offload is experimental on 16 GB GPUs.",
        resolution="720p",
        resolutions=("720p",),
        estimated_vram="64 GB system RAM recommended",
        min_vram_gb=16,
        fps=24,
        base_dimensions=(1280, 704),
        quality_tier="medium",
        offload_mode="sequential",
    ),
    "wan-ti2v-5b-i2v": VideoModel(
        id="wan-ti2v-5b-i2v",
        name="Wan 2.2 TI2V 5B · Image to Video",
        repo_id="Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        task="image-to-video",
        description="Animate a reference image at native 720p/24 fps; sequential RAM offload is experimental on 16 GB GPUs.",
        resolution="720p",
        resolutions=("720p",),
        estimated_vram="64 GB system RAM recommended",
        min_vram_gb=16,
        fps=24,
        base_dimensions=(1280, 704),
        quality_tier="medium",
        offload_mode="sequential",
    ),
    "wan-t2v-14b": VideoModel(
        id="wan-t2v-14b",
        name="Wan 2.1 · Text to Video · 14B",
        repo_id="Wan-AI/Wan2.1-T2V-14B-Diffusers",
        task="text-to-video",
        description="Good-detail 480p/720p generation; very slow with layer-by-layer RAM offload.",
        resolution="480p / 720p",
        resolutions=("480p", "720p"),
        estimated_vram="Uses system RAM offload",
        min_vram_gb=16,
        quality_tier="good",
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
        quality_tier="good",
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
        quality_tier="good",
        offload_mode="sequential",
    ),
    "wan-vace-1.3b": VideoModel(
        id="wan-vace-1.3b",
        name="Wan 2.1 VACE · Video Edit",
        repo_id="Wan-AI/Wan2.1-VACE-1.3B-diffusers",
        task="video-to-video",
        description="Text-guided full-clip remix that uses the source video as a motion reference.",
        resolution="480p",
        resolutions=("480p",),
        estimated_vram="~8 GB; RAM offload if VRAM is tight",
        min_vram_gb=10,
        quality_tier="medium",
    ),
    "ltx-video-2.5": VideoModel(
        id="ltx-video-2.5",
        name="LTX-Video 2.5 · Text to Video",
        repo_id="Lightricks/LTX-2.5-Diffusers",
        task="text-to-video",
        description="LTX-2.5 joint audio-visual foundation model from Lightricks; modular diffusers pipeline at 24 fps.",
        resolution="480p / 720p",
        resolutions=("480p", "720p"),
        estimated_vram="~10 GB plus inference workspace",
        min_vram_gb=12,
        fps=24,
        quality_tier="good",
        offload_mode="auto",
    ),
    "minimax-h3": VideoModel(
        id="minimax-h3",
        name="MiniMax H3 · Text to Video",
        repo_id="MiniMaxAI/MiniMax-H3",
        task="text-to-video",
        description="MiniMax H3 text-to-video with joint video-audio diffusion at 24 fps; up to 720p.",
        resolution="480p / 720p",
        resolutions=("480p", "720p"),
        estimated_vram="Offload-heavy; substantial system RAM recommended",
        min_vram_gb=16,
        fps=24,
        quality_tier="good",
        offload_mode="sequential",
    ),
}


def get_model(model_id: str) -> VideoModel:
    try:
        return MODELS[model_id]
    except KeyError as exc:
        raise ValueError(f"Unknown video model: {model_id}") from exc


def model_payload() -> list[dict[str, str | int | bool | list[str]]]:
    return [
        {
            "id": model.id,
            "name": model.name,
            "task": model.task,
            "description": model.description,
            "resolution": model.resolution,
            "resolutions": list(model.resolutions),
            "estimated_vram": model.estimated_vram,
            "fps": model.fps,
            "quality_tier": model.quality_tier,
            "default": model.id == settings.default_model if settings.default_model in MODELS else model.default,
        }
        for model in MODELS.values()
    ]
