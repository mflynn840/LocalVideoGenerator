import gc
import json
import logging
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from huggingface_hub import snapshot_download
from PIL import Image

from app.catalog import get_model
from app.config import settings

logger = logging.getLogger(__name__)

_PIPELINE_CACHE_KEY: tuple[str, str] | None = None
_PIPELINE_CACHE: Any | None = None


class GenerationCancelled(Exception):
    pass


def local_model_path(model_id: str) -> Path:
    model = get_model(model_id)
    return settings.model_cache_dir / model.repo_id.replace("/", "--")


def ensure_model_downloaded(model_id: str) -> Path:
    model = get_model(model_id)
    path = local_model_path(model_id)
    if not (path / "model_index.json").is_file():
        logger.info("Downloading model %s from %s", model.id, model.repo_id)
        snapshot_download(
            repo_id=model.repo_id,
            local_dir=path,
            token=settings.hf_token,
        )
    return path


def _image_condition(input_path: Path, input_type: str) -> Image.Image:
    if input_type == "image":
        with Image.open(input_path) as image:
            return image.convert("RGB")
    frame_path = input_path.with_name(f"{input_path.stem}-reference.png")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(input_path), "-frames:v", "1", str(frame_path)],
        check=True,
        capture_output=True,
        timeout=30,
    )
    try:
        with Image.open(frame_path) as image:
            return image.convert("RGB")
    finally:
        frame_path.unlink(missing_ok=True)


def _video_edit_condition(
    input_path: Path,
    width: int,
    height: int,
    num_frames: int,
    fps: int = 16,
) -> list[Image.Image]:
    with tempfile.TemporaryDirectory() as temp_dir:
        frame_pattern = str(Path(temp_dir) / "frame-%04d.png")
        duration_seconds = (num_frames - 1) / fps
        filters = (
            f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,tpad=stop_mode=clone:stop_duration={duration_seconds:g}"
        )
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-i", str(input_path), "-vf", filters,
                "-frames:v", str(num_frames), frame_pattern,
            ],
            check=True,
            capture_output=True,
            timeout=180,
        )
        frame_paths = sorted(Path(temp_dir).glob("frame-*.png"))
        if len(frame_paths) != num_frames:
            raise RuntimeError(
                f"Could not prepare the source video: expected {num_frames} frames, found {len(frame_paths)}."
            )
        frames = []
        for frame_path in frame_paths:
            with Image.open(frame_path) as frame:
                frames.append(frame.convert("RGB"))
        return frames


def _configure_offload(pipe, model, resolution: str, torch) -> None:
    if model.offload_mode == "sequential":
        pipe.enable_sequential_cpu_offload()
        logger.info("Using sequential CPU offload for %s", model.id)
        return

    free_vram_bytes, _ = torch.cuda.mem_get_info()
    required_vram_bytes = (model.min_vram_gb + (2 if resolution == "720p" else 0)) * 1024**3
    if free_vram_bytes < required_vram_bytes:
        pipe.enable_model_cpu_offload()
        logger.info("Free VRAM is low; using model CPU offload for %s", model.id)
    else:
        pipe.to("cuda")
        logger.info("Using GPU-resident inference for %s", model.id)


def _load_pipeline(model, path: Path, resolution: str, torch):
    global _PIPELINE_CACHE, _PIPELINE_CACHE_KEY

    cache_key = (model.id, resolution)
    if _PIPELINE_CACHE_KEY == cache_key and _PIPELINE_CACHE is not None:
        logger.info("Reusing loaded pipeline for %s", model.id)
        return _PIPELINE_CACHE

    if _PIPELINE_CACHE is not None:
        _PIPELINE_CACHE = None
        _PIPELINE_CACHE_KEY = None
        gc.collect()
        try:
            torch.cuda.empty_cache()
        except RuntimeError:
            logger.warning("Could not clear the CUDA cache while switching models.", exc_info=True)

    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline, WanVACEPipeline

    if model.id == "ltx-video-2.5":
        pipe = _load_ltx_pipeline(path, torch)
    elif model.id == "minimax-h3":
        pipe = _load_minimax_h3_pipeline(path, torch)
    elif model.task == "text-to-video":
        pipe = WanPipeline.from_pretrained(path, torch_dtype=torch.bfloat16)
    elif model.task == "image-to-video":
        vae = AutoencoderKLWan.from_pretrained(
            path,
            subfolder="vae",
            torch_dtype=torch.float32,
        )
        pipe = WanImageToVideoPipeline.from_pretrained(
            path,
            vae=vae,
            torch_dtype=torch.bfloat16,
        )
    else:
        vae = AutoencoderKLWan.from_pretrained(
            path,
            subfolder="vae",
            torch_dtype=torch.float32,
        )
        pipe = WanVACEPipeline.from_pretrained(
            path,
            vae=vae,
            torch_dtype=torch.bfloat16,
        )

    _configure_offload(pipe, model, resolution, torch)
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    _PIPELINE_CACHE_KEY = cache_key
    _PIPELINE_CACHE = pipe
    logger.info("Loaded pipeline for %s", model.id)
    return pipe


def _load_ltx_pipeline(path: Path, torch):
    """Load the Lightricks LTX-2.5 text-to-video pipeline.

    LTX-2.5 is exposed in diffusers as a modular pipeline
    (``ModularPipeline`` with ``ComponentsManager``), not as a plain
    ``DiffusionPipeline`` or ``LTXPipeline``. The import is guarded because
    the pinned diffusers release may predate LTX-2 / LTX-2.5 support.
    """
    try:
        from diffusers import FlowMatchEulerDiscreteScheduler, ModularPipeline
        from diffusers.modular_pipelines import ComponentsManager
        from diffusers.modular_pipelines.ltx2.modular_blocks_ltx2 import (
            LTX2AutoDecoderStep,
        )
    except ImportError as exc:
        raise RuntimeError(
            "LTX-Video 2.5 (ltx-video-2.5) requires a diffusers release that "
            "includes the LTX-2 modular pipeline. Upgrade diffusers (for "
            "example ``pip install --upgrade diffusers``) and rebuild the "
            "image before using this model."
        ) from exc
    logger.info("Loading LTX-2.5 modular pipeline from %s", path)
    components = ComponentsManager()
    pipe = ModularPipeline.from_pretrained(path, components_manager=components)
    # Swap in the convolutional decode block before loading weights.
    pipe._blocks.sub_blocks["decode"] = LTX2AutoDecoderStep()
    pipe.load_components(torch_dtype=torch.bfloat16, subfolder={"transformer": "transformer_full"})
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    pipe.update_components(
        scheduler=FlowMatchEulerDiscreteScheduler.from_config(
            pipe.scheduler.config, use_dynamic_shifting=True, shift_terminal=0.1
        )
    )
    components.enable_auto_cpu_offload(memory_reserve_margin="32GB")
    return pipe


def _load_minimax_h3_pipeline(path: Path, torch):
    """Load the MiniMax-H3 text-to-video pipeline.

    MiniMax-H3 is integrated in diffusers only as a modular pipeline
    (``MiniMaxH3ModularPipeline``), not as a plain ``DiffusionPipeline``. The
    import is guarded because the pinned diffusers release may not include it.
    """
    try:
        from diffusers.modular_pipelines.minimax_h3 import MiniMaxH3ModularPipeline
    except ImportError as exc:
        raise RuntimeError(
            "MiniMax-H3 (minimax-h3) requires a diffusers release that includes "
            "MiniMaxH3ModularPipeline. Upgrade diffusers and wire the MiniMax-H3 "
            "blocks and schedulers in app/generation.py before generating with "
            "this model."
        ) from exc
    logger.info("Loading MiniMax-H3 modular pipeline from %s", path)
    return MiniMaxH3ModularPipeline.from_pretrained(path, torch_dtype=torch.bfloat16)


def generate_video(
    job: dict,
    output_path: Path,
    on_progress: Callable[[int], None] | None = None,
) -> None:
    import torch
    from diffusers.utils import export_to_video

    model = get_model(job["model_id"])
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable inside the worker. Check NVIDIA Container Toolkit and Docker GPU access.")

    path = ensure_model_downloaded(model.id)
    settings_json = json.loads(job["settings_json"])
    pipe = _load_pipeline(model, path, settings_json.get("resolution", "480p"), torch)
    generator = torch.Generator(device="cuda").manual_seed(settings_json["seed"])
    steps = settings_json["steps"]
    arguments = {
        "prompt": job["prompt"],
        "negative_prompt": job["negative_prompt"],
        "num_inference_steps": steps,
        "guidance_scale": settings_json["guidance_scale"],
        "num_frames": settings_json["num_frames"],
        "width": settings_json["width"],
        "height": settings_json["height"],
        "generator": generator,
    }
    if model.id == "ltx-video-2.5":
        arguments["frame_rate"] = settings_json.get("fps", model.fps)
    if on_progress is not None:
        def report_progress(_pipeline, step_index, _timestep, callback_kwargs):
            progress = min(99, round((step_index + 1) * 100 / steps))
            on_progress(progress)
            return callback_kwargs

        arguments["callback_on_step_end"] = report_progress

    if model.task == "image-to-video":
        if not job["input_path"]:
            raise ValueError("This model requires an image or video reference.")
        reference = _image_condition(
            settings.media_dir / job["input_path"],
            job["input_type"],
        )
        arguments["image"] = reference
    elif model.task == "video-to-video":
        if not job["input_path"] or job["input_type"] != "video":
            raise ValueError("The VACE video-edit model requires an MP4, MOV, or WebM source clip.")
        source_frames = _video_edit_condition(
            settings.media_dir / job["input_path"],
            settings_json["width"],
            settings_json["height"],
            settings_json["num_frames"],
            settings_json.get("fps", 16),
        )
        arguments["video"] = source_frames
        arguments["mask"] = [
            Image.new("L", (settings_json["width"], settings_json["height"]), 255)
            for _ in range(settings_json["num_frames"])
        ]

    try:
        result = pipe(**arguments)
        export_to_video(result.frames[0], str(output_path), fps=settings_json.get("fps", 16))
    finally:
        if "result" in locals():
            del result
        try:
            torch.cuda.empty_cache()
        except RuntimeError:
            logger.warning("Could not clear the CUDA cache after generation.", exc_info=True)
