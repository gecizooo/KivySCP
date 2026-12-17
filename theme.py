"""SCP Entitásarchívum – Kivy terminál megjelenés.

A projekt szándékosan túltervezett, „containment terminal” hangulatú:
sűrű tipográfia, monospace címkék, vörös akcentus, műszaki rácsvonalak.
"""

from __future__ import annotations

import os

from kivy.core.text import LabelBase
from kivy.metrics import dp, sp
from kivy.utils import get_color_from_hex

# --------------------------------------------------------------------------- #
# Színek
# --------------------------------------------------------------------------- #

BG = "#07080a"
BG_DEEP = "#040507"
PANEL = "#0d1015"
PANEL_ALT = "#11151b"
PANEL_HI = "#161b23"
INK = "#e9e5dc"
INK_SOFT = "#c9c5bc"
MUTED = "#8c9199"
FAINT = "#5d636c"
GHOST = "#3d434c"
LINE = "#20252d"
LINE_STRONG = "#333a45"

RED = "#df453a"
RED_BRIGHT = "#ff6d5f"
RED_DIM = "#2a1113"
RED_LINE = "#5d2623"
GOLD = "#c8a86a"
GOLD_DIM = "#2a2414"
GREEN = "#70d394"
GREEN_DIM = "#10241a"
BLUE = "#6fa9d8"
BLUE_DIM = "#10202c"
VIOLET = "#b083d6"
VIOLET_DIM = "#21162b"
CYAN = "#66c8c3"
CYAN_DIM = "#102524"
AMBER = "#d9a34f"
AMBER_DIM = "#2b2110"

CLASS_COLORS = {
    "SAFE": GREEN,
    "EUCLID": GOLD,
    "KETER": RED_BRIGHT,
    "THAUMIEL": BLUE,
    "APOLLYON": VIOLET,
    "NEUTRALIZED": FAINT,
    "EXPLAINED": CYAN,
    "ESOTERIC": AMBER,
    "ARCHON": "#e08b4a",
    "MTF": CYAN,
    "GRADE 4": GREEN,
    "GRADE 3": CYAN,
    "GRADE 2": GOLD,
    "GRADE 1": RED_BRIGHT,
    "SPECIAL GRADE": VIOLET,
    "COMMON": INK_SOFT,
    "UNCOMMON": GREEN,
    "LEGENDARY": AMBER,
    "BOSS": RED_BRIGHT,
    "LUNAR": BLUE,
    "VOID": VIOLET,
    "EQUIPMENT": "#e08b4a",
    "FIDRA": GOLD,
    "DIDRA": CYAN,
    "SIDRA": BLUE,
    "ASIDRA": VIOLET,
    "KADRIA": RED_BRIGHT,
    "DARIA": "#f08bd0",
    "FIKAAIDS": "#f08bd0",
    "KÖTET": GOLD,
    "TANÁCS": BLUE,
    "SZINT": VIOLET,
    "DIMENZIÓ": CYAN,
    "UNCLASSIFIED": MUTED,
}

CLASS_RANK = {
    "SAFE": 1,
    "EXPLAINED": 1,
    "NEUTRALIZED": 0,
    "EUCLID": 3,
    "KETER": 5,
    "THAUMIEL": 4,
    "APOLLYON": 5,
    "ESOTERIC": 3,
    "GRADE 4": 1,
    "GRADE 3": 2,
    "GRADE 2": 3,
    "GRADE 1": 4,
    "SPECIAL GRADE": 5,
    "COMMON": 1,
    "UNCOMMON": 2,
    "LEGENDARY": 4,
    "BOSS": 5,
    "LUNAR": 4,
    "VOID": 4,
    "EQUIPMENT": 3,
    "FIDRA": 1,
    "DIDRA": 2,
    "SIDRA": 3,
    "ASIDRA": 4,
    "KADRIA": 5,
    "DARIA": 5,
    "FIKAAIDS": 3,
}

# --------------------------------------------------------------------------- #
# Tipográfia
# --------------------------------------------------------------------------- #

FONT_DIRS = (
    "/usr/share/fonts/TTF",
    "/usr/share/fonts/truetype",
    "/usr/share/fonts/noto",
)

MONO_CANDIDATES = {
    "regular": (
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Regular.ttf",
        "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    ),
    "bold": (
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Bold.ttf",
        "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
    ),
    "medium": (
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Medium.ttf",
        "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    ),
}

SANS_CANDIDATES = {
    "regular": (
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
    ),
    "bold": (
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/noto/NotoSans-Bold.ttf",
    ),
    "condensed": (
        "/usr/share/fonts/TTF/DejaVuSansCondensed.ttf",
        "/usr/share/fonts/TTF/DejaVuSansCondensed-Bold.ttf",
        "/usr/share/fonts/noto/NotoSansCondensed-Bold.ttf",
    ),
}

SERIF_CANDIDATES = {
    "regular": (
        "/usr/share/fonts/TTF/DejaVuSerif.ttf",
        "/usr/share/fonts/TTF/DejaVuSerifCondensed.ttf",
    ),
    "bold": (
        "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSerifCondensed-Bold.ttf",
    ),
    "italic": (
        "/usr/share/fonts/TTF/DejaVuSerif-Italic.ttf",
        "/usr/share/fonts/TTF/DejaVuSerifCondensed-Italic.ttf",
    ),
}

FONT_MONO = "SCPMono"
FONT_MONO_BOLD = "SCPMonoBold"
FONT_MONO_MED = "SCPMonoMedium"
FONT_SANS = "SCPSans"
FONT_SANS_BOLD = "SCPSansBold"
FONT_DISPLAY = "SCPDisplay"
FONT_SERIF = "SCPSerif"
FONT_SERIF_BOLD = "SCPSerifBold"
FONT_SERIF_ITALIC = "SCPSerifItalic"


def _first_existing(paths: tuple[str, ...]) -> str | None:
    for path in paths:
        if path and os.path.exists(path):
            return path
    return None


def _register(name: str, paths: tuple[str, ...]) -> bool:
    path = _first_existing(paths)
    if not path:
        return False
    try:
        LabelBase.register(name, path)
        return True
    except Exception:
        return False


def register_fonts() -> None:
    global FONT_MONO, FONT_MONO_BOLD, FONT_MONO_MED
    global FONT_SANS, FONT_SANS_BOLD, FONT_DISPLAY
    global FONT_SERIF, FONT_SERIF_BOLD, FONT_SERIF_ITALIC

    if _register(FONT_MONO, MONO_CANDIDATES["regular"]):
        _register(FONT_MONO_BOLD, MONO_CANDIDATES["bold"])
        _register(FONT_MONO_MED, MONO_CANDIDATES["medium"])
    else:
        FONT_MONO = FONT_MONO_BOLD = FONT_MONO_MED = "RobotoMono"

    if _register(FONT_SANS, SANS_CANDIDATES["regular"]):
        if _register(FONT_SANS_BOLD, SANS_CANDIDATES["bold"]):
            FONT_DISPLAY = FONT_SANS_BOLD
        _register(FONT_DISPLAY, SANS_CANDIDATES["condensed"])
    else:
        FONT_SANS = FONT_SANS_BOLD = FONT_DISPLAY = "Roboto"

    if _register(FONT_SERIF, SERIF_CANDIDATES["regular"]):
        _register(FONT_SERIF_BOLD, SERIF_CANDIDATES["bold"])
        _register(FONT_SERIF_ITALIC, SERIF_CANDIDATES["italic"])
    else:
        FONT_SERIF = FONT_SERIF_BOLD = FONT_SERIF_ITALIC = "Roboto"


# --------------------------------------------------------------------------- #
# Segédek
# --------------------------------------------------------------------------- #


def hexc(value: str, alpha: float = 1.0) -> list[float]:
    color = get_color_from_hex(value)
    if len(color) == 3:
        color = [color[0], color[1], color[2], 1.0]
    else:
        color = list(color)
    color[3] = alpha
    return color


def rgba(value, alpha: float | None = None) -> list[float]:
    """Hex stringből vagy Kivy ColorProperty listából rgba listát készít."""
    if isinstance(value, str):
        color = hexc(value, 1.0 if alpha is None else alpha)
    else:
        color = list(value)
        if len(color) == 3:
            color.append(1.0)
        if alpha is not None:
            color[3] = alpha
    return color


def class_color(name: str | None) -> str:
    if not name:
        return MUTED
    key = name.strip().upper()
    if key in CLASS_COLORS:
        return CLASS_COLORS[key]
    for prefix, color in CLASS_COLORS.items():
        if key.startswith(prefix):
            return color
    return MUTED


def class_rank(name: str | None) -> int:
    if not name:
        return 2
    key = name.strip().upper()
    if key in CLASS_RANK:
        return CLASS_RANK[key]
    for prefix, rank in CLASS_RANK.items():
        if key.startswith(prefix):
            return rank
    return 2


# --------------------------------------------------------------------------- #
# Metrikák
# --------------------------------------------------------------------------- #

HEADER_H = 62
STRIPE_H = 7
FOOTER_H = 30
LEFT_W = 248
RIGHT_W = 292
GAP = 12
PAD = 12
ROW_H = 52

TITLE_XL = sp(42)
TITLE_L = sp(28)
TITLE_M = sp(20)
BODY = sp(13.5)
BODY_SMALL = sp(12)
LABEL = sp(9)
LABEL_SM = sp(8)
MONO_BODY = sp(12)
MONO_SM = sp(10)
