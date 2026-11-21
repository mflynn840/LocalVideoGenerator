import json
import logging
import subprocess
from collections.abc import Callable
from pathlib import Path

from huggingface_hub import snapshot_download
from PIL import Image

from app.catalog import get_model
from app.config import settings

logger = logging.getLogger(__name__)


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


def generate_video(
    job: dict,
    output_path: Path,
    on_progress: Callable[[int], None] | None = None,
) -> None:
    import torch
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline
    from diffusers.utils import export_to_video

    model = get_model(job["model_id"])
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable inside the worker. Check NVIDIA Container Toolkit and Docker GPU access.")

    path = ensure_model_downloaded(model.id)
    dtype = torch.bfloat16
    if model.task == "text-to-video":
        pipe = WanPipeline.from_pretrained(path, torch_dtype=dtype)
    else:
        vae = AutoencoderKLWan.from_pretrained(
            path,
            subfolder="vae",
            torch_dtype=torch.float32,
        )
        pipe = WanImageToVideoPipeline.from_pretrained(
            path,
            vae=vae,
            torch_dtype=dtype,
        )
    settings_json = json.loads(job["settings_json"])
    _configure_offload(pipe, model, settings_json.get("resolution", "480p"), torch)
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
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

    try:
        result = pipe(**arguments)
        export_to_video(result.frames[0], str(output_path), fps=16)
    finally:
        del pipe
        torch.cuda.empty_cache()
