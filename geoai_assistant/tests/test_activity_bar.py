import time

from geoai_assistant.activity_bar import ActivityBar, capitalize_first


def test_capitalize_first_handles_punctuation():
    assert capitalize_first("resolviendo geometrías…") == "Resolviendo geometrías…"
    assert capitalize_first("¡arr! consultando…") == "¡Arr! consultando…"
    assert capitalize_first("AXO está pensando…") == "AXO está pensando…"
    assert capitalize_first("") == ""


def test_activity_bar_starts_hidden(qapp):
    bar = ActivityBar()
    assert not bar.isVisible()
    assert bar.running is False


def test_activity_bar_types_text_and_stops(qapp):
    bar = ActivityBar()
    bar.start("Pensando...")
    time.sleep(0.05)
    assert bar.running is True
    # Typewriter: the text is revealed progressively, not all at once.
    assert bar.label.text() != "Pensando..."
    assert "Pensando...".startswith(bar.label.text())
    assert bar.isVisible()
    movie = bar.movie_label.movie()
    assert movie is not None
    assert movie.state() == 2  # QMovie.Running
    bar.stop()
    assert bar.running is False
    assert not bar.isVisible()


def test_activity_bar_alternates_base_and_messages(qapp):
    bar = ActivityBar()
    phrases = ["resolviendo geometrías…", "procesando solicitud…"]
    bar.start("AXO está pensando…", phrases=phrases)
    assert bar.phrases == [
        "AXO está pensando…",
        "Resolviendo geometrías…",
        "AXO está pensando…",
        "Procesando solicitud…",
    ]
    assert bar.current_phrase == "AXO está pensando…"
    # Advance manually to the next phrase (no need to wait the full timer).
    bar._show_next_phrase()
    assert bar.current_phrase == "Resolviendo geometrías…"
    bar._show_next_phrase()
    assert bar.current_phrase == "AXO está pensando…"
    bar._show_next_phrase()
    assert bar.current_phrase == "Procesando solicitud…"
    bar._show_next_phrase()
    assert bar.current_phrase == "AXO está pensando…"
    bar._char_timer.stop()
    bar._rotate_timer.stop()
    bar.stop()


def test_activity_bar_reveals_full_text_over_time(qapp):
    bar = ActivityBar()
    bar.start("Listo")
    for _ in range(60):
        qapp.processEvents()
        time.sleep(0.02)
        if bar.label.text() == "Listo":
            break
    assert bar.label.text() == "Listo"
    bar._char_timer.stop()
    bar._rotate_timer.stop()
    bar.stop()


def test_activity_bar_shows_final_message(qapp):
    bar = ActivityBar()
    bar.start("Generando...")
    bar.finish("Listo.")
    assert bar.running is False
    assert bar.label.text() == "Listo."
    assert bar.isVisible()
