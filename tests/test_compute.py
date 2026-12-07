from voice_type.compute import (
    is_valid_compute_choice,
    list_compute_options,
    resolve_compute,
)


def test_options_list_cpu_and_each_gpu():
    options = list_compute_options(2, ["NVIDIA GeForce RTX 3060"])
    assert [option.key for option in options] == ["auto", "cpu", "cuda:0", "cuda:1"]
    assert options[2].label == "GPU 0: NVIDIA GeForce RTX 3060"
    assert options[3].label == "GPU 1: NVIDIA CUDA"


def test_options_without_gpu_offer_only_auto_and_cpu():
    options = list_compute_options(0, [])
    assert [option.key for option in options] == ["auto", "cpu"]
    assert "CPU" in options[0].label


def test_auto_uses_gpu_when_present_and_cpu_otherwise():
    gpu = resolve_compute("auto", 1)
    assert (gpu.device, gpu.device_index, gpu.compute_type) == ("cuda", 0, "float16")
    cpu = resolve_compute("auto", 0)
    assert (cpu.device, cpu.compute_type) == ("cpu", "int8")


def test_missing_gpu_falls_back_to_cpu():
    assert resolve_compute("cuda:1", 1).device == "cpu"
    assert resolve_compute("cuda:1", 2).device_index == 1
    assert resolve_compute("cpu", 4).device == "cpu"


def test_compute_choice_validation():
    for choice in ("auto", "cpu", "cuda:0", "cuda:12"):
        assert is_valid_compute_choice(choice)
    for choice in ("gpu", "cuda:", "cuda:x", 3, None):
        assert not is_valid_compute_choice(choice)
