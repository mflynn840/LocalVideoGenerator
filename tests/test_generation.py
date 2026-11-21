import sys
from pathlib import Path
from types import ModuleType

import pytest
from PIL import Image

from app.catalog import get_model
from app.generation import _configure_offload, _load_pipeline, _video_edit_condition


class FakePipeline:
    def __init__(self):
        self.offload_method = None

    def enable_sequential_cpu_offload(self):
        self.offload_method = "sequential"

    def enable_model_cpu_offload(self):
        self.offload_method = "model"

    def to(self, device):
        self.offload_method = device


class FakeCuda:
    def __init__(self, free_vram_bytes):
        self.free_vram_bytes = free_vram_bytes

    def mem_get_info(self):
        return self.free_vram_bytes, 16 * 1024**3

    def empty_cache(self):
        pass


class FakeTorch:
    bfloat16 = "bfloat16"
    float32 = "float32"

    def __init__(self, free_vram_bytes):
        self.cuda = FakeCuda(free_vram_bytes)


def test_small_model_uses_gpu_when_working_memory_is_available():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-1.3b"), "480p", FakeTorch(17 * 1024**3))
    assert pipeline.offload_method == "cuda"


def test_small_model_uses_model_offload_to_reserve_inference_workspace():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-1.3b"), "480p", FakeTorch(15 * 1024**3))
    assert pipeline.offload_method == "model"


def test_720p_adds_a_vram_margin_before_using_gpu_resident_model():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-1.3b"), "720p", FakeTorch(17 * 1024**3))
    assert pipeline.offload_method == "model"


def test_larger_models_use_sequential_ram_offload():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-14b"), "720p", FakeTorch(15 * 1024**3))
    assert pipeline.offload_method == "sequential"


def test_loaded_pipeline_is_reused_and_replaced_when_model_changes(monkeypatch):
    class LoadedPipeline:
        def __init__(self):
            self.vae = object()

        def to(self, _device):
            pass

        def enable_sequential_cpu_offload(self):
            pass

    class PipelineFactory:
        calls = 0

        @classmethod
        def from_pretrained(cls, *_args, **_kwargs):
            cls.calls += 1
            return LoadedPipeline()

    diffusers = ModuleType("diffusers")
    diffusers.AutoencoderKLWan = PipelineFactory
    diffusers.WanImageToVideoPipeline = PipelineFactory
    diffusers.WanPipeline = PipelineFactory
    diffusers.WanVACEPipeline = PipelineFactory
    monkeypatch.setitem(sys.modules, "diffusers", diffusers)
    monkeypatch.setattr("app.generation._PIPELINE_CACHE", None)
    monkeypatch.setattr("app.generation._PIPELINE_CACHE_KEY", None)
    torch = FakeTorch(17 * 1024**3)

    first = _load_pipeline(get_model("wan-t2v-1.3b"), Path("model"), "480p", torch)
    reused = _load_pipeline(get_model("wan-t2v-1.3b"), Path("model"), "480p", torch)
    replacement = _load_pipeline(get_model("wan-t2v-14b"), Path("large-model"), "480p", torch)

    assert reused is first
    assert replacement is not first
    assert PipelineFactory.calls == 2


def test_vace_uses_model_cpu_offload_when_vram_is_low():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-vace-1.3b"), "480p", FakeTorch(4 * 1024**3))
    assert pipeline.offload_method == "model"


def test_video_edit_condition_returns_requested_rgb_frames(monkeypatch):
    commands = []

    def create_test_frames(command, **_kwargs):
        commands.append(command)
        pattern = command[-1]
        for index in range(1, 3):
            Image.new("RGB", (32, 24), (index, 0, 0)).save(pattern % index)

    monkeypatch.setattr("app.generation.subprocess.run", create_test_frames)
    frames = _video_edit_condition(Path("reference.mp4"), 32, 24, 2)

    assert len(frames) == 2
    assert all(frame.size == (32, 24) and frame.mode == "RGB" for frame in frames)
    filter_index = commands[0].index("-vf") + 1
    assert "tpad=stop_mode=clone:stop_duration=0.0625" in commands[0][filter_index]


def test_video_edit_condition_fails_if_ffmpeg_returns_incomplete_frames(monkeypatch):
    def create_one_frame(command, **_kwargs):
        Image.new("RGB", (32, 24)).save(command[-1] % 1)

    monkeypatch.setattr("app.generation.subprocess.run", create_one_frame)
    with pytest.raises(RuntimeError, match="expected 2 frames, found 1"):
        _video_edit_condition(Path("reference.mp4"), 32, 24, 2)
