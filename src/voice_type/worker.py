from __future__ import annotations

import json
import queue
import time
from concurrent.futures import Future, ThreadPoolExecutor

import numpy as np
import sounddevice as sd
from PySide6.QtCore import QThread, Signal
from vosk import KaldiRecognizer, Model

from .config import SAMPLE_RATE, WHISPER_MODELS, is_whisper_engine
from .audio import StreamingResampler
from .compute import (
    COMPUTE_CPU,
    ComputeTarget,
    cpu_target,
    cuda_device_count,
    resolve_compute,
)
from .silence import SilenceGate
from .text import format_sentence, join_segments

BLOCK_DURATION_SECONDS = 0.05
MAX_QUEUED_BLOCKS = 100


class TranscriptionWorker(QThread):
    status_changed = Signal(str)
    preview_changed = Signal(str)
    sentence_ready = Signal(str)
    error_occurred = Signal(str)

    def __init__(
        self,
        model_path: str,
        input_device: int | None,
        pause_seconds: float,
        silence_threshold: float,
        engine: str = "vosk",
        compute_device: str = COMPUTE_CPU,
    ) -> None:
        super().__init__()
        self.model_path = model_path
        self.input_device = input_device
        self.pause_seconds = pause_seconds
        self.silence_threshold = silence_threshold
        self.engine = engine
        self.compute_device = compute_device
        self._audio_queue: queue.Queue[bytes] = queue.Queue(
            maxsize=MAX_QUEUED_BLOCKS
        )
        self._overflowed = False

    def _audio_callback(self, indata, frames, time_info, status) -> None:
        if status:
            self.error_occurred.emit(f"Lỗi microphone: {status}")
        try:
            self._audio_queue.put_nowait(bytes(indata))
        except queue.Full:
            self._overflowed = True
            raise sd.CallbackAbort

    def _finish_sentence(
        self,
        recognizer,
        segments: list[str],
        partial: str = "",
    ) -> None:
        result = json.loads(recognizer.FinalResult())
        final_text = result.get("text", "").strip() or partial
        if final_text:
            segments.append(final_text)
        sentence = format_sentence(join_segments(segments))
        if sentence:
            self.sentence_ready.emit(sentence)
        segments.clear()
        self.preview_changed.emit("")

    def _finish_whisper_sentence(
        self,
        model,
        recorded_audio: bytearray,
    ) -> None:
        if not recorded_audio:
            self.preview_changed.emit("")
            return
        samples = np.frombuffer(recorded_audio, dtype=np.int16).astype(np.float32)
        samples /= 32768.0
        transcribed = []
        try:
            segments, _ = model.transcribe(
                samples,
                language="vi",
                beam_size=5,
                best_of=1,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            transcribed = [
                segment.text.strip()
                for segment in segments
                if segment.text.strip()
            ]
        finally:
            recorded_audio.clear()
        sentence = format_sentence(join_segments(transcribed))
        if sentence:
            self.sentence_ready.emit(sentence)
        self.preview_changed.emit("")

    def _load_whisper_model(self, whisper_model_class, target: ComputeTarget):
        """Load on the chosen device; fall back to CPU if the GPU fails."""
        if target.device == "cuda":
            try:
                model = whisper_model_class(
                    self.model_path,
                    device="cuda",
                    device_index=target.device_index,
                    compute_type=target.compute_type,
                )
                # CUDA libraries (cuBLAS/cuDNN) load on first use, so a short
                # warm-up finds a broken GPU setup now, not mid-sentence.
                segments, _ = model.transcribe(
                    np.zeros(SAMPLE_RATE // 2, dtype=np.float32),
                    language="vi",
                    beam_size=1,
                    without_timestamps=True,
                )
                list(segments)
                return model, target
            except Exception as error:
                self.error_occurred.emit(
                    f"Không dùng được {target.label} ({error}). Chuyển sang CPU."
                )
                target = cpu_target()
        model = whisper_model_class(
            self.model_path,
            device=target.device,
            compute_type=target.compute_type,
        )
        return model, target

    def _report_transcription_error(self, future: Future) -> None:
        error = future.exception()
        if error is not None:
            self.error_occurred.emit(f"Lỗi nhận dạng: {error}")

    def run(self) -> None:
        stream = None
        error_message: str | None = None
        try:
            device_info = sd.query_devices(self.input_device, "input")
            input_sample_rate = int(round(device_info["default_samplerate"]))
            if input_sample_rate <= 0:
                raise RuntimeError("Microphone báo tần số lấy mẫu không hợp lệ.")
            resampler = StreamingResampler(input_sample_rate, SAMPLE_RATE)
            silence_gate = SilenceGate(
                self.pause_seconds,
                self.silence_threshold,
            )

            def open_stream():
                # Open the microphone only after the model is loaded, so audio
                # does not pile up in the bounded queue while loading.
                opened = sd.RawInputStream(
                    samplerate=input_sample_rate,
                    blocksize=max(1, round(input_sample_rate * BLOCK_DURATION_SECONDS)),
                    dtype="int16",
                    channels=1,
                    device=self.input_device,
                    callback=self._audio_callback,
                )
                opened.start()
                return opened

            if is_whisper_engine(self.engine):
                whisper_label = WHISPER_MODELS[self.engine].label
                target = resolve_compute(
                    self.compute_device,
                    0 if self.compute_device == COMPUTE_CPU else cuda_device_count(),
                )
                self.status_changed.emit(
                    f"Đang nạp {whisper_label} trên {target.label}…"
                )
                try:
                    from faster_whisper import WhisperModel
                except ImportError as error:
                    raise RuntimeError(
                        "Thiếu thư viện faster-whisper. Cài lại ứng dụng hoặc chạy "
                        "python -m pip install faster-whisper."
                    ) from error
                whisper_model, target = self._load_whisper_model(
                    WhisperModel,
                    target,
                )
                recorded_audio = bytearray()
                # One background thread transcribes sentences in order, so this
                # loop keeps draining the microphone queue while Whisper runs.
                transcriber = ThreadPoolExecutor(
                    max_workers=1,
                    thread_name_prefix="voice-type-whisper",
                )

                def submit_sentence() -> None:
                    audio = bytearray(recorded_audio)
                    recorded_audio.clear()
                    future = transcriber.submit(
                        self._finish_whisper_sentence,
                        whisper_model,
                        audio,
                    )
                    future.add_done_callback(self._report_transcription_error)

                def process_whisper_audio(audio: bytes) -> None:
                    samples = np.frombuffer(audio, dtype=np.int16)
                    rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
                    converted_audio = resampler.process(audio)
                    if converted_audio:
                        recorded_audio.extend(converted_audio)
                        if len(recorded_audio) >= SAMPLE_RATE * 2:
                            self.preview_changed.emit("Đang ghi âm để nhận dạng…")
                    if (
                        silence_gate.observe(rms, time.monotonic())
                        and len(recorded_audio) >= SAMPLE_RATE
                    ):
                        self.preview_changed.emit("Đang nhận dạng…")
                        submit_sentence()
                        silence_gate.reset()

                try:
                    stream = open_stream()
                    self.status_changed.emit(
                        f"Đang nghe {whisper_label} trên {target.label} "
                        f"({input_sample_rate:,} Hz → {SAMPLE_RATE:,} Hz)"
                    )
                    while not self.isInterruptionRequested():
                        try:
                            audio = self._audio_queue.get(timeout=0.1)
                        except queue.Empty:
                            continue
                        process_whisper_audio(audio)
                        if self._overflowed:
                            raise RuntimeError(
                                "Âm thanh đầu vào vượt quá khả năng xử lý."
                            )

                    if stream.active:
                        stream.stop()
                    while True:
                        try:
                            process_whisper_audio(self._audio_queue.get_nowait())
                        except queue.Empty:
                            break
                    remaining_audio = resampler.flush()
                    if remaining_audio:
                        recorded_audio.extend(remaining_audio)
                    if len(recorded_audio) >= SAMPLE_RATE:
                        submit_sentence()
                finally:
                    # Stop the microphone, then let queued sentences finish
                    # before reporting "stopped".
                    if stream is not None and stream.active:
                        try:
                            stream.stop()
                        except Exception:
                            pass  # The outer cleanup reports stream errors.
                    transcriber.shutdown(wait=True)
            else:
                self.status_changed.emit("Đang nạp mô hình tiếng Việt…")
                model = Model(self.model_path)
                recognizer = KaldiRecognizer(model, SAMPLE_RATE)
                recognizer.SetWords(False)
                segments: list[str] = []
                partial = ""
                stream = open_stream()
                self.status_changed.emit(
                    f"Đang nghe tiếng Việt "
                    f"({input_sample_rate:,} Hz → {SAMPLE_RATE:,} Hz)"
                )

                def process_recognition(audio: bytes) -> None:
                    nonlocal partial
                    if recognizer.AcceptWaveform(audio):
                        recognized = json.loads(recognizer.Result()).get(
                            "text",
                            "",
                        ).strip()
                        if recognized:
                            segments.append(recognized)
                        partial = ""
                    else:
                        partial = json.loads(recognizer.PartialResult()).get(
                            "partial",
                            "",
                        ).strip()

                def process_audio(audio: bytes) -> None:
                    nonlocal partial
                    samples = np.frombuffer(audio, dtype=np.int16)
                    rms = float(
                        np.sqrt(np.mean(samples.astype(np.float32) ** 2))
                    )
                    converted_audio = resampler.process(audio)
                    if converted_audio:
                        process_recognition(converted_audio)

                    pending_text = join_segments([*segments, partial])
                    self.preview_changed.emit(pending_text)

                    if (
                        silence_gate.observe(rms, time.monotonic())
                        and pending_text
                    ):
                        self._finish_sentence(
                            recognizer,
                            segments,
                            partial,
                        )
                        partial = ""
                        silence_gate.reset()

                while not self.isInterruptionRequested():
                    try:
                        audio = self._audio_queue.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    process_audio(audio)
                    if self._overflowed:
                        raise RuntimeError(
                            "Âm thanh đầu vào vượt quá khả năng xử lý."
                        )

                if stream.active:
                    stream.stop()
                while True:
                    try:
                        process_audio(self._audio_queue.get_nowait())
                    except queue.Empty:
                        break

                remaining_audio = resampler.flush()
                if remaining_audio:
                    process_recognition(remaining_audio)

                if segments or partial:
                    self._finish_sentence(recognizer, segments, partial)
        except Exception as error:
            error_message = str(error)
            self.error_occurred.emit(error_message)
        finally:
            if stream is not None:
                try:
                    if stream.active:
                        stream.stop()
                    stream.close()
                except Exception as cleanup_error:
                    if error_message is None:
                        error_message = str(cleanup_error)
                        self.error_occurred.emit(error_message)
            if error_message is None:
                self.status_changed.emit("Đã dừng nghe")
            else:
                self.status_changed.emit(f"Lỗi: {error_message}")
            self.preview_changed.emit("")
