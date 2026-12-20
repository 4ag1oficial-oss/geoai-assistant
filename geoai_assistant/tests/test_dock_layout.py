from geoai_assistant.dock_widget import COMPACT_WIDTH, is_compact


def test_compact_mode_threshold():
    assert is_compact(COMPACT_WIDTH - 1) is True
    assert is_compact(COMPACT_WIDTH) is False
    assert is_compact(400) is True
    assert is_compact(900) is False
