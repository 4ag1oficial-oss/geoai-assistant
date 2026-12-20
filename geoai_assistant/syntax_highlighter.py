"""Small, Python-3.9-compatible QSyntaxHighlighter for generated code."""

from qgis.PyQt.QtCore import QRegularExpression
from qgis.PyQt.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

PALETTES = {
    "axo": {
        "base": "#FDDCE5",
        "keyword": "#F8B4C6",
        "string": "#FFD9A0",
        "comment": "#A86B7E",
        "number": "#FF9EC4",
        "function": "#FFB3D1",
        "class": "#E06A93",
        "operator": "#F8B4C6",
    },
    "hacker": {
        "base": "#00ff41",
        "keyword": "#00ffff",
        "string": "#ffff66",
        "comment": "#5f8f5f",
        "number": "#ff66ff",
        "function": "#66ff99",
        "class": "#ff9966",
        "operator": "#00ff41",
    },
    "dark": {
        "base": "#e8eaed",
        "keyword": "#8ab4f8",
        "string": "#fdd663",
        "comment": "#9aa0a6",
        "number": "#f28b82",
        "function": "#81c995",
        "class": "#ffbb77",
        "operator": "#e8eaed",
    },
    "light": {
        "base": "#202124",
        "keyword": "#174ea6",
        "string": "#a50e0e",
        "comment": "#5f6368",
        "number": "#9334e6",
        "function": "#137333",
        "class": "#b06000",
        "operator": "#202124",
    },
}
KEYWORDS = "and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield True False None".split()


class PythonHighlighter(QSyntaxHighlighter):
    def __init__(self, document, theme_name="hacker"):
        super().__init__(document)
        self.rules = []
        self.set_theme(theme_name)

    def _format(self, color, italic=False, bold=False):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        fmt.setFontItalic(italic)
        if bold:
            fmt.setFontWeight(QFont.Bold)
        return fmt

    def set_theme(self, theme_name):
        self.palette = PALETTES.get(theme_name, PALETTES["dark"])
        self.rules = []
        for keyword in KEYWORDS:
            self._add(r"\b" + keyword + r"\b", "keyword", bold=True)
        self._add(r"\b(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?)\b", "number")
        self._add(r"\bdef\s+(\w+)", "function", capture=1)
        self._add(r"\bclass\s+(\w+)", "class", capture=1)
        self._add(r"\b([A-Za-z_]\w*)\s*(?=\()", "function", capture=1)
        self._add(r"[+\-*/%=<>!&|^~]+", "operator")
        self._add(r"#[^\n]*", "comment", italic=True)
        self._add(r"'(?:[^'\\]|\\.)*'", "string")
        self._add(r'"(?:[^"\\]|\\.)*"', "string")
        self.rehighlight()

    def _add(self, pattern, kind, capture=0, italic=False, bold=False):
        self.rules.append((QRegularExpression(pattern), self._format(self.palette[kind], italic, bold), capture))

    def highlightBlock(self, text):
        base = self._format(self.palette["base"])
        self.setFormat(0, len(text), base)
        for expression, fmt, capture in self.rules:
            iterator = expression.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                start = match.capturedStart(capture)
                length = match.capturedLength(capture)
                if start >= 0:
                    self.setFormat(start, length, fmt)
