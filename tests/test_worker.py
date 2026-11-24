import json

import numpy as np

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
