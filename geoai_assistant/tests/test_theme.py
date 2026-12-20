from qgis.PyQt.QtWidgets import QComboBox, QPlainTextEdit

from geoai_assistant.syntax_highlighter import PALETTES, PythonHighlighter
from geoai_assistant.theme import POPUP_COLORS, apply_theme, style_combo


def test_combo_popup_has_readable_colors_per_theme(qapp):
    for theme, colors in POPUP_COLORS.items():
        combo = QComboBox()
        combo.addItems(["uno", "dos"])
        style_combo(combo, theme)
        qss = combo.view().styleSheet()
        assert colors["bg"] in qss
        assert colors["fg"] in qss
        assert colors["sel_bg"] in qss
        assert colors["sel_fg"] in qss


def test_apply_theme_styles_combos(qapp):
    widget = QPlainTextEdit()
    combo = QComboBox(widget)
    combo.addItems(["uno", "dos"])
    apply_theme(widget, "light")
    assert "#d2e3fc" in combo.view().styleSheet()
    apply_theme(widget, "axo")
    assert "#B83B66" in combo.view().styleSheet()


def test_hacker_theme(qapp):
    widget = QPlainTextEdit()
    stylesheet = apply_theme(widget, "hacker")
    assert "#00ff41" in stylesheet
    assert widget.styleSheet() == stylesheet


def test_axo_theme_is_black_and_pink(qapp):
    widget = QPlainTextEdit()
    stylesheet = apply_theme(widget, "axo")
    assert "#000000" in stylesheet
    assert "#F8B4C6" in stylesheet
    assert "#B83B66" in stylesheet
    assert "#chatBubbleUser" in stylesheet


def test_default_theme_is_axo():
    from geoai_assistant.settings import DEFAULTS

    assert DEFAULTS["ui/theme"] == "axo"


def test_unknown_theme_falls_back_to_dark(qapp):
    widget = QPlainTextEdit()
    stylesheet = apply_theme(widget, "unknown")
    assert stylesheet == apply_theme(widget, "dark")


def test_highlighter_uses_each_palette(qapp):
    editor = QPlainTextEdit()
    highlighter = PythonHighlighter(editor.document(), "hacker")
    assert highlighter.palette == PALETTES["hacker"]
    highlighter.set_theme("light")
    assert highlighter.palette == PALETTES["light"]
    editor.setPlainText("def area(value):\n    return value * 2\n")
    highlighter.rehighlight()
