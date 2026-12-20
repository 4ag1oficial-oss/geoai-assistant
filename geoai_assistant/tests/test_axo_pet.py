from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap

import geoai_assistant.axo_pet as axo_pet
from geoai_assistant.axo_pet import CORE_STATES, GRID, PIXEL_CHARS, PIXEL_MAP, SIZE, AxoPet, _fallback_pixmap, _scaled

ALL_STATES = CORE_STATES + ("happy", "sad", "sleepy", "surprised", "angry")


def test_sprite_is_32x32_with_three_pixel_grid():
    assert SIZE == 32
    assert GRID == 3
    assert len(PIXEL_MAP) == SIZE
    assert all(len(row) == SIZE for row in PIXEL_MAP)
    assert set("".join(PIXEL_MAP)) <= PIXEL_CHARS


def test_sprite_has_gills_highlights_and_shading():
    sprite = "".join(PIXEL_MAP)
    assert "g" in sprite  # gills use their own tone, like the mascot reference
    assert "G" in sprite  # light gill tips
    assert "*" in sprite  # head shine
    assert "s" in sprite  # soft shading on the body


def test_sprite_body_is_single_connected_shape():
    body = {(x, y) for y, row in enumerate(PIXEL_MAP) for x, c in enumerate(row) if c != "."}
    assert body
    seen = set()
    stack = [next(iter(body))]
    while stack:
        x, y = stack.pop()
        if (x, y) in seen:
            continue
        seen.add((x, y))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + dy) in body:
                stack.append((x + dx, y + dy))
    assert seen == body  # Gills stay attached: no floating islands.


def test_axo_can_shrink_to_compact_size(qapp):
    pet = AxoPet(enabled=False, size=48)
    assert pet.width() == 48
    assert pet.height() == 48
    pet.set_size(96)
    assert pet.width() == 96
    assert not pet.grab().toImage().isNull()


def image(pet):
    return pet.pixmap().toImage()


def test_missing_folder_uses_fallback(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(axo_pet, "_user_sprite_pixmap", lambda: None)
    pet = AxoPet(tmp_path / "missing", enabled=True)
    assert image(pet) == _scaled(_fallback_pixmap("idle")).toImage()


def test_each_missing_state_uses_fallback(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(axo_pet, "_user_sprite_pixmap", lambda: None)
    icon = QPixmap(20, 20)
    icon.fill(Qt.red)
    assert icon.save(str(tmp_path / "idle.png"))
    pet = AxoPet(tmp_path, enabled=True)
    assert image(pet) != _scaled(_fallback_pixmap("idle")).toImage()
    pet.set_state("error", animate=False)
    assert image(pet) == _scaled(_fallback_pixmap("error")).toImage()


def test_set_state_changes_pixmap(qapp, tmp_path):
    pet = AxoPet(tmp_path, enabled=False)
    before = pet.grab().toImage()
    pet.set_state("thinking", animate=False)
    assert pet.grab().toImage() != before


def test_personality_variant_falls_back_to_base(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(axo_pet, "_user_sprite_pixmap", lambda: None)
    pet = AxoPet(tmp_path, enabled=True)
    pet.set_personality({"axo_variant": "kawaii.png"})
    assert image(pet) == _scaled(_fallback_pixmap("idle")).toImage()
    variant = QPixmap(30, 30)
    variant.fill(Qt.blue)
    assert variant.save(str(tmp_path / "kawaii.png"))
    pet.set_personality({"axo_variant": "kawaii.png"})
    assert image(pet) != _scaled(_fallback_pixmap("idle")).toImage()


def test_all_states_paint_animated_expression(qapp, tmp_path):
    pet = AxoPet(tmp_path, enabled=True)
    assert pet._timer.isActive()
    for state in ALL_STATES:
        pet.set_state(state, animate=False)
        pet._tick = 7
        grab = pet.grab()
        assert not grab.isNull()
        assert pet._state == state
        assert "AXO" in pet.toolTip()
        assert not grab.toImage().isNull()


def test_user_sprite_is_default_art_with_extra_emotions(qapp, tmp_path):
    pet = AxoPet(tmp_path / "missing", enabled=False)
    assert pet._user_art is True
    assert pet.state == "idle"
    for state in ("happy", "sad", "sleepy", "surprised", "angry"):
        pet.set_state(state, animate=False)
        pet._tick = 5
        assert not pet.grab().toImage().isNull()


def test_tooltip_follows_language(qapp, tmp_path):
    pet = AxoPet(tmp_path, enabled=False)
    pet.set_state("thinking", animate=False)
    pet.set_language("en")
    assert pet.toolTip().endswith("AXO · AXO is thinking")
    pet.set_language("es")
    assert pet.toolTip().endswith("AXO · AXO está pensando")


def test_emotions_look_different(qapp, tmp_path):
    pet = AxoPet(tmp_path, enabled=False)
    frames = {}
    for state in ALL_STATES:
        pet.set_state(state, animate=False)
        pet._tick = 3
        frames[state] = pet.grab().toImage()
    for first in frames:
        for second in frames:
            if first < second:
                assert frames[first] != frames[second]
