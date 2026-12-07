import json

import numpy as np
from PySide6.QtCore import Qt

import voice_type.worker as worker_module
from voice_type.worker import TranscriptionWorker


class FakeRecognizer:
    def __init__(self, model, sample_rate):
        pass

    def SetWords(self, enabled):
        pass

    def AcceptWaveform(self, audio):
        return False

    def PartialResult(self):
        return json.dumps({"partial": "xin chao"})

    def FinalResult(self):
        return json.dumps({"text": ""})


class FakeStream:
    def __init__(self, **kwargs):
        self.active = False

    def start(self):
        self.active = True

    def stop(self):
        self.active = False

    def close(self):
        pass


class OneChunkWorker(TranscriptionWorker):
    def __init__(self):
        super().__init__(
            model_path="unused",
            input_device=None,
            pause_seconds=3,
            silence_threshold=500,
        )
        self._audio_queue.put(np.zeros(800, dtype=np.int16).tobytes())
        self._interrupt_checks = 0

    def isInterruptionRequested(self):
        self._interrupt_checks += 1
        return self._interrupt_checks > 1


def test_worker_finalizes_partial_text_after_silence(monkeypatch):
    class ImmediateSilenceGate:
        def __init__(self, pause_seconds, threshold):
            pass

        def observe(self, rms, now):
            return True

        def reset(self):
            pass

    monkeypatch.setattr(worker_module, "Model", lambda path: object())
    monkeypatch.setattr(worker_module, "KaldiRecognizer", FakeRecognizer)
    monkeypatch.setattr(worker_module.sd, "query_devices", lambda device, kind: {
        "default_samplerate": 16_000,
    })
    monkeypatch.setattr(worker_module.sd, "RawInputStream", FakeStream)
    monkeypatch.setattr(worker_module, "SilenceGate", ImmediateSilenceGate)

    worker = OneChunkWorker()
    errors = []
    sentences = []
    worker.error_occurred.connect(errors.append)
    worker.sentence_ready.connect(sentences.append)

    worker.run()

    assert errors == []
    assert sentences == ["Xin chao."]


def test_worker_prefers_final_text_over_partial_text():
    class FinalRecognizer:
        def FinalResult(self):
            return json.dumps({"text": "xin chao"})

    worker = TranscriptionWorker(
        model_path="unused",
        input_device=None,
        pause_seconds=3,
        silence_threshold=500,
    )
    sentences = []
    worker.sentence_ready.connect(sentences.append)

    worker._finish_sentence(FinalRecognizer(), [], "xin chao")

    assert sentences == ["Xin chao."]


def test_worker_formats_faster_whisper_result():
    class FakeWhisperSegment:
        def __init__(self, text):
            self.text = text

    class FakeWhisperModel:
        def transcribe(self, audio, **kwargs):
            assert kwargs["language"] == "vi"
            return [FakeWhisperSegment("xin chao")], None

    worker = TranscriptionWorker(
        model_path="unused",
        input_device=None,
        pause_seconds=3,
        silence_threshold=500,
        engine="faster-whisper",
    )
    sentences = []
    worker.sentence_ready.connect(sentences.append)

    worker._finish_whisper_sentence(
        FakeWhisperModel(),
        bytearray(np.zeros(32_000, dtype=np.int16).tobytes()),
    )

    assert sentences == ["Xin chao."]


class AlwaysSilentGate:
    def __init__(self, pause_seconds, threshold):
        pass

    def observe(self, rms, now):
        return True

    def reset(self):
        pass


def test_worker_loads_model_before_opening_microphone(monkeypatch):
    events = []

    class RecordingStream(FakeStream):
        def start(self):
            events.append("stream")
            super().start()

    def fake_model(path):
        events.append("model")
        return object()

    monkeypatch.setattr(worker_module, "Model", fake_model)
    monkeypatch.setattr(worker_module, "KaldiRecognizer", FakeRecognizer)
    monkeypatch.setattr(worker_module.sd, "query_devices", lambda device, kind: {
        "default_samplerate": 16_000,
    })
    monkeypatch.setattr(worker_module.sd, "RawInputStream", RecordingStream)
    monkeypatch.setattr(worker_module, "SilenceGate", AlwaysSilentGate)

    OneChunkWorker().run()

    assert events == ["model", "stream"]


def test_whisper_transcription_does_not_block_audio_loop(monkeypatch):
    import sys
    import threading
    import types

    release = threading.Event()
    loop_finished_while_transcribing = []

    class Segment:
        def __init__(self, text):
            self.text = text

    class BlockingWhisperModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, audio, **kwargs):
            assert release.wait(timeout=5)
            return [Segment("xin chao")], None

    fake_module = types.ModuleType("faster_whisper")
    fake_module.WhisperModel = BlockingWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)
    monkeypatch.setattr(worker_module.sd, "query_devices", lambda device, kind: {
        "default_samplerate": 16_000,
    })
    monkeypatch.setattr(worker_module.sd, "RawInputStream", FakeStream)
    monkeypatch.setattr(worker_module, "SilenceGate", AlwaysSilentGate)

    class ThreeChunkWorker(TranscriptionWorker):
        def isInterruptionRequested(self):
            if self._audio_queue.empty():
                # The loop drained every chunk while Whisper is still blocked.
                loop_finished_while_transcribing.append(not release.is_set())
                release.set()
                return True
            return False

    worker = ThreeChunkWorker(
        model_path="unused",
        input_device=None,
        pause_seconds=3,
        silence_threshold=500,
        engine="faster-whisper",
    )
    for _ in range(3):
        worker._audio_queue.put(np.zeros(16_000, dtype=np.int16).tobytes())
    errors = []
    sentences = []
    # Sentences come from the transcription thread; deliver them directly
    # because this test has no Qt event loop.
    direct = Qt.ConnectionType.DirectConnection
    worker.error_occurred.connect(errors.append, direct)
    worker.sentence_ready.connect(sentences.append, direct)

    worker.run()

    assert errors == []
    assert loop_finished_while_transcribing == [True]
    assert sentences == ["Xin chao."] * 3


def test_phowhisper_engine_uses_whisper_pipeline(monkeypatch):
    import sys
    import types

    loaded_paths = []

    class Segment:
        text = "xin chao"

    class FakeWhisperModel:
        def __init__(self, path, **kwargs):
            loaded_paths.append(path)

        def transcribe(self, audio, **kwargs):
            return [Segment()], None

    fake_module = types.ModuleType("faster_whisper")
    fake_module.WhisperModel = FakeWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)
    monkeypatch.setattr(worker_module.sd, "query_devices", lambda device, kind: {
        "default_samplerate": 16_000,
    })
    monkeypatch.setattr(worker_module.sd, "RawInputStream", FakeStream)
    monkeypatch.setattr(worker_module, "SilenceGate", AlwaysSilentGate)

    class OneChunkPhoWhisperWorker(TranscriptionWorker):
        def isInterruptionRequested(self):
            return self._audio_queue.empty()

    worker = OneChunkPhoWhisperWorker(
        model_path="phowhisper-dir",
        input_device=None,
        pause_seconds=3,
        silence_threshold=500,
        engine="phowhisper-small",
    )
    worker._audio_queue.put(np.zeros(16_000, dtype=np.int16).tobytes())
    statuses = []
    sentences = []
    direct = Qt.ConnectionType.DirectConnection
    worker.status_changed.connect(statuses.append, direct)
    worker.sentence_ready.connect(sentences.append, direct)

    worker.run()

    assert loaded_paths == ["phowhisper-dir"]
    assert statuses[0] == "Đang nạp PhoWhisper small trên CPU…"
    assert sentences == ["Xin chao."]


def _install_fake_whisper(monkeypatch, model_class):
    import sys
    import types

    fake_module = types.ModuleType("faster_whisper")
    fake_module.WhisperModel = model_class
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)
    monkeypatch.setattr(worker_module.sd, "query_devices", lambda device, kind: {
        "default_samplerate": 16_000,
    })
    monkeypatch.setattr(worker_module.sd, "RawInputStream", FakeStream)
    monkeypatch.setattr(worker_module, "SilenceGate", AlwaysSilentGate)


class _NoAudioWorker(TranscriptionWorker):
    def isInterruptionRequested(self):
        return True


def test_whisper_runs_on_gpu_when_selected(monkeypatch):
    loads = []

    class FakeWhisperModel:
        def __init__(self, path, **kwargs):
            loads.append(kwargs)

        def transcribe(self, audio, **kwargs):
            return iter([]), None

    _install_fake_whisper(monkeypatch, FakeWhisperModel)
    monkeypatch.setattr(worker_module, "cuda_device_count", lambda: 1)
    worker = _NoAudioWorker("dir", None, 3, 500, engine="phowhisper-small",
                            compute_device="auto")
    statuses, errors = [], []
    direct = Qt.ConnectionType.DirectConnection
    worker.status_changed.connect(statuses.append, direct)
    worker.error_occurred.connect(errors.append, direct)

    worker.run()

    assert errors == []
    assert loads == [{"device": "cuda", "device_index": 0, "compute_type": "float16"}]
    assert statuses[0] == "Đang nạp PhoWhisper small trên GPU 0…"
    assert statuses[1].startswith("Đang nghe PhoWhisper small trên GPU 0 ")


def test_whisper_falls_back_to_cpu_when_gpu_fails(monkeypatch):
    loads = []

    class FakeWhisperModel:
        def __init__(self, path, **kwargs):
            loads.append(kwargs["device"])
            self.device = kwargs["device"]

        def transcribe(self, audio, **kwargs):
            if self.device == "cuda":
                raise RuntimeError("Library cublas64_12.dll is not found")
            return iter([]), None

    _install_fake_whisper(monkeypatch, FakeWhisperModel)
    monkeypatch.setattr(worker_module, "cuda_device_count", lambda: 1)
    worker = _NoAudioWorker("dir", None, 3, 500, engine="faster-whisper",
                            compute_device="cuda:0")
    statuses, errors = [], []
    direct = Qt.ConnectionType.DirectConnection
    worker.status_changed.connect(statuses.append, direct)
    worker.error_occurred.connect(errors.append, direct)

    worker.run()

    assert loads == ["cuda", "cpu"]
    assert len(errors) == 1 and "cublas64_12.dll" in errors[0]
    assert statuses[1].startswith("Đang nghe Faster-Whisper small trên CPU ")
    assert statuses[-1] == "Đã dừng nghe"
