from voice_type.silence import SilenceGate


def test_silence_gate_waits_for_voice_then_full_pause():
    gate = SilenceGate(pause_seconds=3, threshold=500)

    assert not gate.observe(0, 0)
    assert not gate.observe(600, 1)
    assert not gate.observe(0, 3.9)
    assert gate.observe(0, 4)


def test_new_speech_restarts_pause_and_reset_clears_state():
    gate = SilenceGate(pause_seconds=3, threshold=500)

    gate.observe(600, 1)
    gate.observe(0, 3)
    assert not gate.observe(600, 3.5)
    assert not gate.observe(0, 6)
    assert gate.observe(0, 6.5)

    gate.reset()
    assert not gate.observe(0, 20)
