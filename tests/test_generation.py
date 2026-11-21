from app.catalog import get_model
from app.generation import _configure_offload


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


class FakeTorch:
    def __init__(self, free_vram_bytes):
        self.cuda = FakeCuda(free_vram_bytes)


def test_small_model_uses_available_vram():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-1.3b"), "480p", FakeTorch(12 * 1024**3))
    assert pipeline.offload_method == "cuda"


def test_small_model_falls_back_to_model_cpu_offload_when_vram_is_low():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-1.3b"), "480p", FakeTorch(4 * 1024**3))
    assert pipeline.offload_method == "model"


def test_720p_adds_a_vram_margin_before_using_gpu_resident_model():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-1.3b"), "720p", FakeTorch(11 * 1024**3))
    assert pipeline.offload_method == "model"


def test_larger_models_use_sequential_ram_offload():
    pipeline = FakePipeline()
    _configure_offload(pipeline, get_model("wan-t2v-14b"), "720p", FakeTorch(15 * 1024**3))
    assert pipeline.offload_method == "sequential"
