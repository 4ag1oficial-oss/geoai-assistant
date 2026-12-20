"""QSS theme loading compatible with zipped QGIS plugins."""

from importlib import resources

VALID_THEMES = {"axo", "hacker", "dark", "light"}

# Popup menus of QComboBox are separate top-level windows that do not always
# inherit the widget stylesheet; they are styled explicitly per theme.
POPUP_COLORS = {
    "axo": {"bg": "#0d0509", "fg": "#FDDCE5", "sel_bg": "#B83B66", "sel_fg": "#000000", "border": "#3a1626"},
    "hacker": {"bg": "#000000", "fg": "#00ff41", "sel_bg": "#005f20", "sel_fg": "#00ff41", "border": "#00b300"},
    "dark": {"bg": "#292a2d", "fg": "#e8eaed", "sel_bg": "#8ab4f8", "sel_fg": "#202124", "border": "#5f6368"},
    "light": {"bg": "#ffffff", "fg": "#202124", "sel_bg": "#d2e3fc", "sel_fg": "#202124", "border": "#80868b"},
}


def load_theme(theme_name):
    if theme_name not in VALID_THEMES:
        theme_name = "dark"
    return resources.files("geoai_assistant.themes").joinpath(theme_name + ".qss").read_text(encoding="utf-8")


def _combo_popup_style(colors):
    return (
        "QAbstractItemView { background-color: %(bg)s; color: %(fg)s; border: 1px solid %(border)s; "
        "outline: 0; selection-background-color: %(sel_bg)s; selection-color: %(sel_fg)s; padding: 2px; }" % colors
    )


def style_combo(combo, theme_name):
    """Force a readable dark/light popup on a QComboBox."""
    from qgis.PyQt.QtWidgets import QListView

    colors = POPUP_COLORS.get(theme_name) or POPUP_COLORS["dark"]
    try:
        if not isinstance(combo.view(), QListView):
            combo.setView(QListView())
        combo.view().setStyleSheet(_combo_popup_style(colors))
    except Exception:
        pass


def style_combos(widget, theme_name):
    from qgis.PyQt.QtWidgets import QComboBox

    for combo in widget.findChildren(QComboBox):
        style_combo(combo, theme_name)


def apply_theme(widget, theme_name):
    if theme_name not in VALID_THEMES:
        theme_name = "dark"
    stylesheet = load_theme(theme_name)
    widget.setStyleSheet(stylesheet)
    style_combos(widget, theme_name)
    return stylesheet
