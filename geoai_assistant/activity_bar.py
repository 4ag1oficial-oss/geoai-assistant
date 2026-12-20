"""Small animated activity indicator shown right above the chat input."""

from importlib import resources

from qgis.PyQt.QtCore import Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QMovie
from qgis.PyQt.QtWidgets import QHBoxLayout, QLabel, QWidget

GIF_SIZE = 28
AXOLLOT_COUNT = 3
CHAR_INTERVAL_MS = 28
ROTATE_INTERVAL_MS = 1600


def capitalize_first(text):
    """Return ``text`` with its first alphabetic character upper-cased.

    Leading punctuation such as ``¡`` or opening quotes is skipped, so
    ``"¡arr! consultando…"`` becomes ``"¡Arr! consultando…"``.
    """
    value = str(text or "")
    for index, char in enumerate(value):
        if char.isalpha():
            upper = char.upper()
            if upper != char:
                return value[:index] + upper + value[index + 1 :]
            return value
    return value


class ActivityBar(QWidget):
    """Three running axolotls in a row with the status text right beside them.

    It lives directly above the message box, so the user always sees that the
    agent is thinking, generating code or executing it. The status text is
    typed letter by letter and can alternate between several phrases (for
    example between "AXO está pensando…" and the personality messages).
    """

    phraseChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("activityBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(6)

        # Row of running axolotls on the left...
        self.axolots_row = QHBoxLayout()
        self.axolots_row.setContentsMargins(0, 0, 0, 0)
        self.axolots_row.setSpacing(2)
        self.movie_labels = []
        for _ in range(AXOLLOT_COUNT):
            label = QLabel()
            label.setObjectName("activitySpinner")
            label.setFixedWidth(GIF_SIZE)
            label.setFixedHeight(GIF_SIZE)
            label.setAlignment(Qt.AlignCenter)
            self.axolots_row.addWidget(label)
            self.movie_labels.append(label)
        layout.addLayout(self.axolots_row)

        # ...and the status text immediately to their right.
        self.label = QLabel()
        self.label.setObjectName("activityLabel")
        self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(self.label, 1)
        layout.addStretch(0)

        # Backwards-compatible alias for the first axolotl.
        self.movie_label = self.movie_labels[0]

        self._movies = []
        self._phrases = []
        self._phrase_index = 0
        self._current_phrase = ""
        self._typed = 0
        self._char_timer = QTimer(self)
        self._char_timer.setInterval(CHAR_INTERVAL_MS)
        self._char_timer.timeout.connect(self._type_next_char)
        self._rotate_timer = QTimer(self)
        self._rotate_timer.setSingleShot(True)
        self._rotate_timer.setInterval(ROTATE_INTERVAL_MS)
        self._rotate_timer.timeout.connect(self._show_next_phrase)
        self.hide()

    @property
    def running(self):
        movie = self.movie_label.movie()
        return movie is not None and movie.state() == QMovie.Running

    @property
    def phrases(self):
        """Phrases currently being alternated (capitalized, read-only copy)."""
        return list(self._phrases)

    @property
    def current_phrase(self):
        """The full phrase being typed right now."""
        return self._current_phrase

    def _clear_movies(self):
        for movie in self._movies:
            movie.stop()
            movie.deleteLater()
        self._movies = []
        for label in self.movie_labels:
            label.setMovie(None)

    def _build_phrases(self, text, phrases):
        base = capitalize_first(text)
        sequence = [base] if base else []
        extras = [capitalize_first(item) for item in (phrases or []) if str(item or "").strip()]
        if extras and base:
            # Alternate: base -> message 1 -> base -> message 2 -> (wrap to base)
            sequence = [base]
            for extra in extras:
                sequence.append(extra)
                sequence.append(base)
            sequence = sequence[:-1] if len(sequence) > 1 else sequence
        elif extras:
            sequence = extras
        return sequence

    def _start_typing(self):
        self._char_timer.stop()
        self._rotate_timer.stop()
        if not self._phrases:
            self.label.setText("")
            return
        self._current_phrase = self._phrases[self._phrase_index % len(self._phrases)]
        self._typed = 0
        self.label.setText("")
        self.phraseChanged.emit(self._current_phrase)
        if not self._current_phrase:
            return
        # Reveal the first character right away so the label never looks empty.
        self._type_next_char()
        if self._typed < len(self._current_phrase):
            self._char_timer.start()
        else:
            self._schedule_rotation()

    def _type_next_char(self):
        if self._typed >= len(self._current_phrase):
            self._char_timer.stop()
            return
        self._typed += 1
        self.label.setText(self._current_phrase[: self._typed])
        if self._typed >= len(self._current_phrase):
            self._char_timer.stop()
            self._schedule_rotation()

    def _schedule_rotation(self):
        if len(self._phrases) > 1:
            self._rotate_timer.start(ROTATE_INTERVAL_MS)

    def _show_next_phrase(self):
        if len(self._phrases) < 2:
            return
        self._phrase_index = (self._phrase_index + 1) % len(self._phrases)
        self._start_typing()

    def _set_sequence(self, text, phrases=None):
        self._phrase_index = 0
        self._phrases = self._build_phrases(text, phrases)
        self._start_typing()

    def start(self, text, phrases=None):
        """Show the bar with the running axolotls and the given status text.

        When ``phrases`` is provided the label alternates between ``text`` and
        each phrase, typing every one letter by letter.
        """
        self._set_sequence(text, phrases)
        self._clear_movies()
        try:
            gif_path = resources.files("geoai_assistant.resources") / "AXO_Corriendo.gif"
            for label in self.movie_labels:
                movie = QMovie(str(gif_path))
                movie.setScaledSize(label.size())
                movie.setSpeed(100)
                label.setMovie(movie)
                movie.start()
                self._movies.append(movie)
            self.show()
        except Exception as e:  # pragma: no cover - defensive fallback
            print(f"Error loading AXO_Corriendo.gif: {e}")
            self.show()

    def set_text(self, text):
        """Replace the text with a single typed phrase (stops rotation)."""
        self._set_sequence(text)

    def stop(self, final_text=None, hide=True):
        """Stop animating; optionally leave a short final message visible."""
        self._char_timer.stop()
        self._rotate_timer.stop()
        self._clear_movies()
        if final_text:
            self._phrases = [capitalize_first(final_text)]
            self._current_phrase = self._phrases[0]
            self.label.setText(self._current_phrase)
        if hide:
            self.hide()
        else:
            self.show()

    def finish(self, final_text):
        """Show a final message briefly, then hide automatically."""
        self.stop(final_text, hide=False)
        QTimer.singleShot(2200, self._auto_hide)

    def _auto_hide(self):
        if not self.running:
            self.hide()
