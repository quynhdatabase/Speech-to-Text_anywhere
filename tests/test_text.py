from voice_type.text import format_sentence, join_segments


def test_join_segments_normalizes_whitespace():
    assert join_segments([" xin chào ", "", "bạn  nhé "]) == "xin chào bạn nhé"


def test_format_sentence_adds_terminal_punctuation_and_capitalizes():
    assert format_sentence("xin chào bạn") == "Xin chào bạn."
    assert format_sentence("xin chào bạn!") == "Xin chào bạn!"
    assert format_sentence("  ") == ""
