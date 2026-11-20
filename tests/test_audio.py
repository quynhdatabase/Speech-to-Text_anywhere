import numpy as np

from voice_type.audio import StreamingResampler


def test_streaming_resampler_converts_48000_hz_to_16000_hz():
    resampler = StreamingResampler(source_rate=48_000, target_rate=16_000)
    samples = np.full(4_800, 1_000, dtype=np.int16)

    chunks = [
        resampler.process(samples[:1_200].tobytes()),
        resampler.process(samples[1_200:3_100].tobytes()),
        resampler.process(samples[3_100:].tobytes()),
        resampler.flush(),
    ]
    output = np.frombuffer(b"".join(chunks), dtype=np.int16)

    assert output.size == 1_600
    assert np.all(output == 1_000)


def test_streaming_resampler_preserves_phase_across_exact_rate_boundaries():
    resampler = StreamingResampler(source_rate=48_000, target_rate=16_000)
    samples = np.arange(48_000, dtype=np.int16)

    output = np.frombuffer(
        resampler.process(samples[:16_000].tobytes())
        + resampler.process(samples[16_000:32_000].tobytes())
        + resampler.process(samples[32_000:].tobytes())
        + resampler.flush(),
        dtype=np.int16,
    )

    assert output.size == 16_000
    assert np.array_equal(output, samples[::3])


def test_streaming_resampler_converts_8000_hz_and_flushes_final_samples():
    resampler = StreamingResampler(source_rate=8_000, target_rate=16_000)
    samples = np.arange(80, dtype=np.int16)

    output = np.frombuffer(
        resampler.process(samples[:31].tobytes())
        + resampler.process(samples[31:].tobytes())
        + resampler.flush(),
        dtype=np.int16,
    )

    assert output.size == 160
    assert output[0] == 0
    assert output[-1] == samples[-1]


def test_streaming_resampler_preserves_audio_at_matching_sample_rate():
    resampler = StreamingResampler(source_rate=16_000, target_rate=16_000)
    audio = np.arange(100, dtype=np.int16).tobytes()

    assert resampler.process(audio) == audio
    assert resampler.flush() == b""
