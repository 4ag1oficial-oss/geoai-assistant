"""AXO: a minimal pixel-art pink axolotl with optional personal icons."""

import math
from importlib import resources
from pathlib import Path

from qgis.PyQt.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QPainter, QPixmap
from qgis.PyQt.QtWidgets import QGraphicsOpacityEffect, QLabel

from .i18n import tr
from .settings import bool_setting, setting

STATES = (
    "idle",
    "thinking",
    "success",
    "error",
    "welcome",
    "happy",
    "sad",
    "sleepy",
    "surprised",
    "angry",
)
# States that personal-icon folders are expected to provide; the extra
# emotions are built-in only.
CORE_STATES = ("idle", "thinking", "success", "error", "welcome")
STATE_LABELS = {
    "idle": "AXO descansando",
    "thinking": "AXO está pensando",
    "success": "AXO está feliz",
    "error": "AXO está preocupado",
    "welcome": "AXO te da la bienvenida",
    "happy": "AXO está contentísimo",
    "sad": "AXO está triste",
    "sleepy": "AXO tiene sueño",
    "surprised": "AXO está sorprendido",
    "angry": "AXO está enojado",
}
# Palette taken from the mascot reference.
BODY = "#F9BCCB"
OUTLINE = "#B23A63"
SHADE = "#EFA0B8"
HIGHLIGHT = "#FDDCE5"
GILL = "#F188A6"
GILL_TIP = "#FBD0DC"
EYE = "#1A0710"
BACKGROUND = "#000000"
BLUSH = QColor(224, 106, 147, 205)
WHITE = QColor("#FFFFFF")
GRID = 3  # 32 logical pixels rendered on a 96 px canvas, crisp pixels.
SIZE = 32

# 32x32 pixel map matching the reference axolotl:
#   - Round head, feathered gills with light tips (G)
#   - Narrow short body
#   - Tail curving LEFT with a light tip (ggG)
#   '.' empty, '#' outline, '+' body, 's' shade, '*' highlight,
#   'g' gills, 'G' gill tips.
# Eyes and mouth are painted dynamically (over the head area).
PIXEL_MAP = (
    "................................",  # 0
    "................................",  # 1
    "................................",  # 2
    "....##....................##....",  # 3
    "...#GG##................##GG#...",  # 4
    "....#Ggg##............##ggG#....",  # 5
    ".....#gggg##..####..##gggg#.....",  # 6
    "......#ggggg##++++##ggggg#......",  # 7
    "....##.#gggg++++++++gggg#.##....",  # 8
    "...#GG##+gg++*+++++++gg+##GG#...",  # 9
    "...#GGgggg++*+++++++++ggggGG#...",  # 10
    "....##gggg++++++++++++gggg##....",  # 11
    "......##gg++++++++++++gg##......",  # 12
    ".......#++++++++++++++++#.......",  # 13
    ".......#gg++++++++++++gg#.......",  # 14
    "......#ggg++++++++++++ggg#......",  # 15
    ".....#Gggg++++++++++++gggG#.....",  # 16
    "....#GG####++++++++ss####GG#....",  # 17
    "....#G#....##++++++##....#G#....",  # 18
    ".....#......#++++++#......#.....",  # 19
    "...........#++++++++#...........",  # 20
    "...........#++++++++#...........",  # 21
    "...........#++++++++#...........",  # 22
    "...........#++++++++#...........",  # 23
    "...........#++++++ss#...........",  # 24
    "...........#++++++++#...........",  # 25
    "..........#++++ss++++#..........",  # 26
    "..........#++++##s++s#..........",  # 27
    "...........#++#..#ss#...........",  # 28
    "............##....##............",  # 29
    "................................",  # 30
    "................................",  # 31
)
PIXEL_CHARS = frozenset(".#+*gGs")
# Eyes and mouth anchors on the 32x32 grid.
# Eyes sit lower than before so the head reads rounder, matching the reference.
EYE_LEFT = (12, 13)
EYE_RIGHT = (17, 13)

HEART = (
    ".x.x.",
    "xxxxx",
    "xxxxx",
    ".xxx.",
    "..x..",
)

Z_PATTERN = (
    "xxx",
    "..x",
    ".x.",
    "x..",
    "xxx",
)

# The user's own pixel-art axolotl (generated with axolote_pixel.py) becomes the
# base art when no personal icon overrides it. The baked face can still blink
# and emote because the eye/mouth boxes are covered and repainted dynamically.
USER_SPRITE_FILE = "axo_sprite.png"
USER_EYE_LEFT = (30, 29, 7, 9)
USER_EYE_RIGHT = (59, 29, 7, 9)
USER_MOUTH = (41, 38, 14, 8)
TEAR = QColor(127, 212, 242)
FACE_PINK_FALLBACK = "#FDBAC6"


def _user_sprite_pixmap():
    """Return the user's axolotl sprite scaled to the 96 px canvas, or None."""
    data = resources.files("geoai_assistant.resources").joinpath(USER_SPRITE_FILE).read_bytes()
    pixmap = QPixmap()
    pixmap.loadFromData(data)
    if pixmap.isNull():
        return None
    return _scaled(pixmap)


def _build_mask():
    """Build body and outline pixel sets from the 32x32 map."""
    mask = set()
    outline = set()
    for y, row in enumerate(PIXEL_MAP):
        for x, char in enumerate(row):
            if char == "#":
                outline.add((x, y))
            elif char != ".":
                mask.add((x, y))
    return frozenset(mask), frozenset(outline)


MASK, OUTLINE_PIXELS = _build_mask()


def _fallback_pixmap(state):
    data = resources.files("geoai_assistant.resources.axo_fallback").joinpath(state + ".svg").read_bytes()
    pixmap = QPixmap()
    pixmap.loadFromData(data)
    return pixmap


def _scaled(pixmap):
    return pixmap.scaled(96, 96, Qt.KeepAspectRatio, Qt.FastTransformation)


class AxoPet(QLabel):
    """Animated pixel-art axolotl with a different emotion per state.

    Personal PNG/SVG icons still take precedence. When one is available it is
    shown as-is with small animated effects, so the plugin never copies or
    alters the user's private AXO artwork.
    """

    def __init__(self, icons_path=None, enabled=None, parent=None, size=96):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignCenter)
        self.setScaledContents(False)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._icons_path = Path(icons_path).expanduser() if icons_path else Path(setting("axo/icons_path")).expanduser()
        self._enabled = bool_setting("axo/enabled") if enabled is None else enabled
        self._personality = None
        self._state = "idle"
        self._has_custom_icon = False
        self._user_art = False
        self._user_base = None
        self._language = None
        self._tick = 0
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity)
        self._animation = QPropertyAnimation(self._opacity, b"opacity", self)
        self._animation.setDuration(150)
        self._animation.setEasingCurve(QEasingCurve.InOutQuad)
        self._timer = QTimer(self)
        self._timer.setInterval(110)
        self._timer.timeout.connect(self._animate)
        self._timer.start()
        self.set_state("idle", animate=False)

    def _animate(self):
        self._tick = (self._tick + 1) % 100000
        self.update()

    def _blinking(self):
        return self._tick % 36 in (0, 1) and self._state not in ("success", "error")

    def set_icons_path(self, path):
        self._icons_path = Path(path).expanduser()
        self.set_state(self._state, animate=False)

    def set_language(self, language):
        self._language = language
        self.setToolTip(tr("axo.tooltip", language, state=tr("axo.state." + self._state, language)))

    def _local_pixmap(self, state):
        if not (self._enabled and self._icons_path.is_dir()):
            return None
        candidates = []
        if self._personality and self._personality.get("axo_variant"):
            candidates.append(self._personality["axo_variant"])
        candidates.extend([state + ".png", state + ".svg"])
        for filename in candidates:
            candidate = self._icons_path / filename
            if candidate.is_file():
                pixmap = QPixmap(str(candidate))
                if not pixmap.isNull():
                    return _scaled(pixmap)
        return None

    def _pixmap(self, state):
        local = self._local_pixmap(state)
        self._has_custom_icon = local is not None
        if local is not None:
            self._user_art = False
            return local
        user = _user_sprite_pixmap()
        self._user_art = user is not None
        self._user_base = user
        if user is not None:
            return user
        return _scaled(_fallback_pixmap(state))

    def set_state(self, state, animate=True):
        if state not in STATES:
            raise ValueError("Estado AXO desconocido: " + state)
        self._state = state
        self._tick = 0
        if animate:
            self._animation.stop()
            self._opacity.setOpacity(0.25)
            self._animation.setStartValue(0.25)
            self._animation.setEndValue(1.0)
        self.setPixmap(self._pixmap(state))
        self.setToolTip(tr("axo.tooltip", self._language, state=tr("axo.state." + state, self._language)))
        if animate:
            self._animation.start()
        self.update()

    def set_personality(self, personality):
        if hasattr(personality, "value"):
            from .personality import get_profile

            personality = get_profile(personality, self._language)
        self._personality = personality
        self.set_state(self._state)

    def set_size(self, size):
        """Resize the canvas keeping crisp pixels (96 px map scaled evenly)."""
        self.setFixedSize(size, size)
        self.update()

    @property
    def state(self):
        return self._state

    def paintEvent(self, event):
        if self._has_custom_icon:
            super().paintEvent(event)
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, False)
            self._paint_effects(painter)
            painter.end()
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)
        side = min(self.width(), self.height())
        if side != 96:
            painter.scale(side / 96.0, side / 96.0)
        if self._user_art:
            self._paint_user_axo(painter)
        else:
            self._paint_axo(painter)
        painter.end()

    # ------------------------------------------------------------------ body
    def _fill(self, painter, color, x, y, w=1, h=1):
        painter.fillRect(QRectF(x * GRID, y * GRID, w * GRID, h * GRID), color)

    def _paint_axo(self, painter):
        painter.setPen(Qt.NoPen)
        background = QColor(BACKGROUND)
        # Black badge with rounded corners, like the reference sprite.
        self._fill(painter, background, 1, 0, SIZE - 2, 1)
        self._fill(painter, background, 0, 1, SIZE, SIZE - 2)
        self._fill(painter, background, 1, SIZE - 1, SIZE - 2, 1)

        bob = 1 if math.sin(self._tick / 9.0) > 0.55 else 0
        painter.save()
        painter.translate(0, bob * GRID)

        colors = {
            "#": QColor(OUTLINE),
            "+": QColor(BODY),
            "s": QColor(SHADE),
            "*": QColor(HIGHLIGHT),
            "g": QColor(GILL),
            "G": QColor(GILL_TIP),
        }
        for y, row in enumerate(PIXEL_MAP):
            for x, char in enumerate(row):
                if char != ".":
                    self._fill(painter, colors[char], x, y)

        # Blush: just under each eye, over the cheeks.
        self._fill(painter, BLUSH, 11, 16, 2, 1)
        self._fill(painter, BLUSH, 19, 16, 2, 1)

        for index, (eye_x, eye_y) in enumerate((EYE_LEFT, EYE_RIGHT)):
            self._paint_eye(painter, eye_x, eye_y, QColor(EYE), index)
        self._paint_mouth(painter, QColor(OUTLINE))
        self._paint_effects(painter)
        painter.restore()

    # ------------------------------------------------------ user sprite art
    def _face_color(self, box):
        """Sample the local face colour so overlays blend with the sprite."""
        image = self._user_base.toImage()
        color = QColor(image.pixelColor(box[0] + box[2] // 2, max(0, box[1] - 3)))
        if color.alpha() < 100:
            color = QColor(FACE_PINK_FALLBACK)
        return color

    def _cover_face(self, painter, box):
        painter.fillRect(QRectF(*box), self._face_color(box))

    def _user_arc(self, painter, box):
        """A '^' happy eye over the baked one."""
        dark = QColor(EYE)
        x, y, w, _h = box
        painter.fillRect(QRectF(x, y + 5, 2, 2), dark)
        painter.fillRect(QRectF(x + 2, y + 3, w - 4, 2), dark)
        painter.fillRect(QRectF(x + w - 2, y + 5, 2, 2), dark)

    def _paint_user_axo(self, painter):
        painter.setPen(Qt.NoPen)
        bob = 1 if math.sin(self._tick / 9.0) > 0.55 else 0
        if self._state == "happy":
            bob = 1 if math.sin(self._tick / 4.0) > 0.0 else 0
        elif self._state == "thinking":
            bob = 1 if math.sin(self._tick / 5.0) > 0.0 else 0
        painter.save()
        painter.translate(0, bob * GRID)
        painter.drawPixmap(0, 0, self._user_base)
        self._paint_user_face(painter)
        self._paint_effects(painter)
        painter.restore()

    def _paint_user_face(self, painter):
        state = self._state
        dark = QColor(EYE)
        left, right, mouth = USER_EYE_LEFT, USER_EYE_RIGHT, USER_MOUTH
        covered = state in ("happy", "sad", "sleepy", "surprised", "angry") or self._blinking()
        if covered:
            self._cover_face(painter, left)
            self._cover_face(painter, right)
        if self._blinking() and state not in ("happy", "surprised"):
            for box in (left, right):
                painter.fillRect(QRectF(box[0], box[1] + box[3] - 2, box[2], 2), dark)
        if state == "happy":
            for box in (left, right):
                self._user_arc(painter, box)
        elif state == "surprised":
            for box in (left, right):
                painter.fillRect(QRectF(box[0] + 1, box[1] + 1, box[2] - 2, box[3] - 2), dark)
                painter.fillRect(QRectF(box[0] + 1, box[1] + 1, 2, 2), WHITE)
            self._cover_face(painter, mouth)
            painter.fillRect(QRectF(mouth[0] + 4, mouth[1] + 1, mouth[2] - 8, mouth[3] - 2), dark)
        elif state == "sad":
            for box in (left, right):
                painter.fillRect(QRectF(box[0], box[1] + box[3] - 3, box[2], 2), dark)
            self._cover_face(painter, mouth)
            painter.fillRect(QRectF(mouth[0] + 3, mouth[1] + 4, mouth[2] - 6, 2), dark)
            for box in (left, right):
                painter.fillRect(QRectF(box[0] + 1, box[1] + box[3] + 1, 3, 5), TEAR)
        elif state == "sleepy":
            for box in (left, right):
                painter.fillRect(QRectF(box[0], box[1] + box[3] - 3, box[2], 2), dark)
            self._pixel_z(painter, 25, 1, QColor(GILL))
        elif state == "angry":
            # Narrowed eyes, deep slanted brows and a grumpy frown.
            for index, box in enumerate((left, right)):
                painter.fillRect(QRectF(box[0], box[1] + 5, box[2], 3), dark)
                if index == 0:
                    painter.fillRect(QRectF(box[0] - 1, box[1] - 1, 4, 2), dark)
                    painter.fillRect(QRectF(box[0] + 3, box[1] + 1, 4, 2), dark)
                else:
                    painter.fillRect(QRectF(box[0] + box[2] - 3, box[1] - 1, 4, 2), dark)
                    painter.fillRect(QRectF(box[0] + box[2] - 7, box[1] + 1, 4, 2), dark)
            self._cover_face(painter, mouth)
            painter.fillRect(QRectF(mouth[0], mouth[1] + mouth[3] - 3, 3, 2), dark)
            painter.fillRect(QRectF(mouth[0] + mouth[2] - 3, mouth[1] + mouth[3] - 3, 3, 2), dark)
            painter.fillRect(QRectF(mouth[0] + 4, mouth[1] + 2, mouth[2] - 8, 2), dark)
        elif state == "error":
            # Worried brows slanting down towards the centre + frown on the
            # user's smiling baked face.
            for index, box in enumerate((left, right)):
                if index == 0:
                    painter.fillRect(QRectF(box[0] + 1, box[1] - 3, 3, 2), dark)
                else:
                    painter.fillRect(QRectF(box[0] + box[2] - 4, box[1] - 3, 3, 2), dark)
            self._cover_face(painter, mouth)
            painter.fillRect(QRectF(mouth[0], mouth[1] + mouth[3] - 3, 3, 2), dark)
            painter.fillRect(QRectF(mouth[0] + mouth[2] - 3, mouth[1] + mouth[3] - 3, 3, 2), dark)
            painter.fillRect(QRectF(mouth[0] + 4, mouth[1] + 2, mouth[2] - 8, 2), dark)

    # ------------------------------------------------------------------ face
    def _paint_eye(self, painter, x, y, dark, index):
        state = self._state
        if self._blinking():
            self._fill(painter, dark, x, y + 1, 3, 1)
            return

        if state in ("error", "angry"):
            self._fill(painter, dark, x, y, 3, 3)
            # Worried brows slanting down towards the centre.
            if index == 0:
                self._fill(painter, dark, x + 1, y - 1, 2, 1)
            else:
                self._fill(painter, dark, x, y - 1, 2, 1)
            return

        if state == "thinking":
            self._fill(painter, dark, x, y, 3, 3)
            self._fill(painter, WHITE, x, y, 1, 1)  # looks up
            return

        # Big shiny eyes: 3x3 dark block with two white glints (like the mascot).
        self._fill(painter, dark, x, y, 3, 3)
        if index == 0:
            self._fill(painter, WHITE, x, y, 1, 1)
            self._fill(painter, WHITE, x + 1, y, 1, 1)
        else:
            self._fill(painter, WHITE, x + 2, y + 2, 1, 1)

    def _paint_mouth(self, painter, outline):
        state = self._state
        # Mouth sits 1 row below the eyes (eyes at rows 13-15, mouth at 17-18).
        if state in ("error", "angry"):
            # Frown: corners down, centre up.
            self._fill(painter, outline, 14, 18, 1, 1)
            self._fill(painter, outline, 17, 18, 1, 1)
            self._fill(painter, outline, 15, 17, 2, 1)
        elif state == "thinking":
            self._fill(painter, outline, 15, 17, 2, 2)
        else:
            # Happy smile: corners up, centre down.
            self._fill(painter, outline, 14, 17, 1, 1)
            self._fill(painter, outline, 17, 17, 1, 1)
            self._fill(painter, outline, 15, 18, 2, 1)

    def _paint_effects(self, painter):
        state = self._state
        tick = self._tick
        if state == "thinking":
            # Bubbles rise in the free space above the head, between the gills.
            offset = int((tick / 6) % 3)
            self._pixel_bubble(painter, 15 + offset, 3 - offset, QColor(GILL), size=2)
            self._pixel_bubble(painter, 19 + offset, 1, QColor(GILL), size=1)
            self._pixel_bubble(painter, 22, 0, QColor(GILL), size=1)
            # Thought cloud with animated typing dots: unmistakable "thinking".
            self._pixel_thought(painter, 22, 3, QColor(GILL), tick)
        elif state == "success":
            self._pixel_heart(painter, 14, 0, QColor(GILL))
            if (tick // 6) % 2 == 0:
                self._pixel_sparkle(painter, 9, 2, QColor(HIGHLIGHT))
                self._pixel_sparkle(painter, 23, 2, QColor(HIGHLIGHT))
        elif state == "error":
            # Small exclamation mark above the head.
            self._fill(painter, QColor(GILL), 15, 0, 2, 3)
            self._fill(painter, QColor(GILL), 15, 4, 2, 1)
            if (tick // 6) % 2 == 0:
                self._pixel_sparkle(painter, 21, 1, QColor(HIGHLIGHT))
        elif state == "welcome":
            self._pixel_heart(painter, 14, 0, QColor(GILL))
            self._pixel_sparkle(painter, 8, 3, QColor(HIGHLIGHT))
            self._pixel_sparkle(painter, 23, 3, QColor(HIGHLIGHT))
            self._pixel_bubble(painter, 25, 24, QColor(HIGHLIGHT), size=1)
            self._pixel_bubble(painter, 27, 27, QColor(GILL), size=1)
        elif state == "happy":
            self._pixel_heart(painter, 14, 0, QColor(GILL))
            self._pixel_sparkle(painter, 8, 3, QColor(HIGHLIGHT))
            self._pixel_sparkle(painter, 24, 4, QColor(HIGHLIGHT))
            if (tick // 6) % 2 == 0:
                self._pixel_sparkle(painter, 26, 10, QColor(HIGHLIGHT))
        elif state == "sad":
            self._pixel_bubble(painter, 24, 2, QColor(GILL), size=2)
        elif state == "surprised":
            self._fill(painter, QColor(GILL), 15, 0, 2, 3)
            self._fill(painter, QColor(GILL), 15, 4, 2, 1)
            self._pixel_sparkle(painter, 8, 2, QColor(HIGHLIGHT))
            self._pixel_sparkle(painter, 24, 2, QColor(HIGHLIGHT))
        elif state == "angry":
            # Steam puffs on both sides of the head.
            steam = QColor("#FF8FA8")
            for x, y in ((6, 5), (24, 5)):
                self._pixel_bubble(painter, x, y, steam, size=3)
                self._pixel_bubble(painter, x - 1, y + 3, QColor(HIGHLIGHT), size=1)

    def _pixel_z(self, painter, x, y, color):
        for row, pattern in enumerate(Z_PATTERN):
            for column, cell in enumerate(pattern):
                if cell == "x":
                    self._fill(painter, color, x + column, y + row)

    def _pixel_heart(self, painter, x, y, color):
        for row, pattern in enumerate(HEART):
            for column, cell in enumerate(pattern):
                if cell == "x":
                    self._fill(painter, color, x + column, y + row, 1, 1)

    def _pixel_sparkle(self, painter, x, y, color):
        self._fill(painter, color, x, y, 1, 1)
        self._fill(painter, color, x - 1, y, 1, 1)
        self._fill(painter, color, x + 1, y, 1, 1)
        self._fill(painter, color, x, y - 1, 1, 1)
        self._fill(painter, color, x, y + 1, 1, 1)

    def _pixel_bubble(self, painter, x, y, color, size=2):
        self._fill(painter, color, x, y, size, size)
        if size > 1:
            self._fill(painter, QColor(HIGHLIGHT), x, y, 1, 1)

    def _pixel_thought(self, painter, x, y, color, tick):
        """Thought cloud with an animated '...' typing indicator."""
        # Cloud: two overlapping rounded blobs.
        self._fill(painter, color, x, y, 6, 3)
        self._fill(painter, color, x + 1, y - 1, 4, 1)
        self._fill(painter, color, x + 1, y + 3, 4, 1)
        # Trail bubbles down towards the head.
        self._fill(painter, color, x - 2, y + 4, 1, 1)
        self._fill(painter, color, x - 3, y + 6, 2, 2)
        # Animated dots inside the cloud (dark over the light cloud).
        dark = QColor(OUTLINE)
        phase = (tick // 5) % 4
        for index in range(3):
            if index < phase:
                self._fill(painter, dark, x + 1 + index, y + 1, 1, 1)

    @staticmethod
    def missing_icons(path):
        folder = Path(path).expanduser()
        return [
            state + ".png"
            for state in CORE_STATES
            if not any((folder / (state + ext)).is_file() for ext in (".png", ".svg"))
        ]
