"""Újrafelhasználható, túltervezett terminál-widgetek.

Minden widget saját canvas-szal dolgozik, hogy a Kivy alapértelmezett
szürke gombjai és lekerekedő panelei helyett éles, műszaki megjelenést
kapjunk.
"""

from __future__ import annotations

import math
import random
from datetime import datetime

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (
    Color,
    Ellipse,
    Line,
    Rectangle,
    StencilPop,
    StencilPush,
    StencilUnUse,
    StencilUse,
)
from kivy.metrics import dp, sp
from kivy.properties import (
    BooleanProperty,
    ColorProperty,
    ListProperty,
    NumericProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import theme as t


# --------------------------------------------------------------------------- #
# Alapok
# --------------------------------------------------------------------------- #


def make_label(
    text: str = "",
    *,
    size: float = t.MONO_BODY,
    color: str = t.INK,
    font: str | None = None,
    bold: bool = False,
    halign: str = "left",
    valign: str = "middle",
    **kwargs,
) -> Label:
    kwargs.setdefault("size_hint_y", None)
    kwargs.setdefault("height", dp(18))
    widget = Label(
        text=text,
        font_size=sp(size),
        color=t.hexc(color),
        font_name=font or (t.FONT_MONO_BOLD if bold else t.FONT_MONO),
        halign=halign,
        valign=valign,
        **kwargs,
    )
    widget.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))
    return widget


class AutoLabel(Label):
    """A szöveg szélességéhez igazodó, automatikus magasságú címke."""

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(18))
        kwargs.setdefault("text_size", (dp(100), None))
        super().__init__(**kwargs)
        self.bind(width=self._sync_width, texture_size=self._sync_height)
        self._sync_width()

    def _sync_width(self, *_args) -> None:
        if self.text_size[0] != self.width:
            self.text_size = (self.width, None)

    def _sync_height(self, *_args) -> None:
        self.height = max(self.texture_size[1], dp(10))


class HoverMixin:
    hovered = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not getattr(self, "_hover_bound", False):
            self._hover_scrolls: list[ScrollView] = []
            Window.bind(mouse_pos=self._on_hover_pos)
            self.bind(pos=self._refresh_hover, size=self._refresh_hover)
            self._hover_bound = True

    def _on_hover_pos(self, _window, _pos) -> None:
        self._refresh_hover()

    def _refresh_hover(self, *_args) -> None:
        if not self.get_parent_window():
            inside = False
        else:
            try:
                mouse_x, mouse_y = Window.mouse_pos
                if self.parent is not None:
                    # A Kivy collide_point a szülő koordinátarendszerében várja
                    # a pontot. ScrollView/RelativeLayout alatt ez nem azonos
                    # az ablakkoordinátákkal.
                    mouse_x, mouse_y = self.parent.to_widget(mouse_x, mouse_y)
                inside = (
                    self.x <= mouse_x < self.right
                    and self.y <= mouse_y < self.top
                )
            except Exception:
                inside = False
        if inside != self.hovered:
            self.hovered = inside


def refresh_hover_tree(root_widget) -> None:
    """A következő képkockán újraszámolja a hover-widgetek állapotát.

    Görgetéskor a ScrollView előbb értesít minket, mint hogy a gyerekek
    új pozíciót kapnának, ezért egy képkockával későbbre ütemezünk.
    """
    if root_widget is None:
        return
    if getattr(root_widget, "_hover_refresh_pending", False):
        return
    root_widget._hover_refresh_pending = True

    def _refresh(_dt) -> None:
        root_widget._hover_refresh_pending = False
        if hasattr(root_widget, "_refresh_hover"):
            root_widget._refresh_hover()
        for child in root_widget.walk():
            if hasattr(child, "_refresh_hover"):
                child._refresh_hover()

    Clock.schedule_once(_refresh, 0)


class Divider(Widget):
    color = ColorProperty(t.hexc(t.LINE))
    thickness = NumericProperty(1)
    vertical = BooleanProperty(False)

    def __init__(self, vertical: bool = False, **kwargs):
        self.vertical = vertical
        if vertical:
            kwargs.setdefault("size_hint_x", None)
            kwargs.setdefault("width", dp(1))
        else:
            kwargs.setdefault("size_hint_y", None)
            kwargs.setdefault("height", dp(1))
        super().__init__(**kwargs)
        with self.canvas:
            self._instr = Color(*self.color)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync, color=self._sync_color)

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size

    def _sync_color(self, *_args) -> None:
        self._instr.rgba = self.color


class ClipBox(FloatLayout):
    """Levágja a gyerekeit a saját téglalapjára (RecycleView-túlcsordulás ellen)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            StencilPush()
            self._stencil_rect = Rectangle(pos=self.pos, size=self.size)
            StencilUse()
        with self.canvas.after:
            StencilUnUse()
            StencilPop()
        self.bind(pos=self._sync_stencil, size=self._sync_stencil)

    def _sync_stencil(self, *_args) -> None:
        self._stencil_rect.pos = self.pos
        self._stencil_rect.size = self.size


class TechPanel(BoxLayout):
    """Éles sarkú panel sarokjelölőkkel."""

    bg_color = ColorProperty(t.hexc(t.PANEL))
    border_color = ColorProperty(t.hexc(t.LINE))
    accent_color = ColorProperty(t.hexc(t.RED))
    corner = NumericProperty(10)
    show_corners = BooleanProperty(True)

    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        super().__init__(**kwargs)
        with self.canvas.before:
            self._bg = Color(*self.bg_color)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            self._border = Color(*self.border_color)
            self._border_line = Line(rectangle=(*self.pos, *self.size), width=1)
        with self.canvas.after:
            self._accent = Color(*self.accent_color)
            self._corner_lines = [Line(width=1.4) for _ in range(4)]
            self._accent_bar = Color(*self.accent_color)
            self._accent_rect = Rectangle(pos=self.pos, size=(dp(2), dp(0)))
        self.bind(
            pos=self._sync,
            size=self._sync,
            bg_color=self._sync_colors,
            border_color=self._sync_colors,
            accent_color=self._sync_colors,
            show_corners=self._sync,
        )
        self._sync()

    def _sync(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._border_line.rectangle = (*self.pos, *self.size)
        self._accent_rect.pos = (self.x, self.y)
        self._accent_rect.size = (dp(2), self.height)
        if not self.show_corners:
            for line in self._corner_lines:
                line.points = []
            return
        x, y = self.pos
        w, h = self.size
        c = min(self.corner, w / 3, h / 3)
        self._corner_lines[0].points = [x, y + c, x, y, x + c, y]
        self._corner_lines[1].points = [x + w - c, y, x + w, y, x + w, y + c]
        self._corner_lines[2].points = [x + w, y + h - c, x + w, y + h, x + w - c, y + h]
        self._corner_lines[3].points = [x + c, y + h, x, y + h, x, y + h - c]

    def _sync_colors(self, *_args) -> None:
        self._bg.rgba = self.bg_color
        self._border.rgba = self.border_color
        self._accent.rgba = self.accent_color
        self._accent_bar.rgba = self.accent_color


class ScpLogo(Widget):
    """Kör alakú SCP-szigillum három befelé mutató nyíllal."""

    color = ColorProperty(t.hexc(t.INK))
    accent = ColorProperty(t.hexc(t.RED))

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(30), dp(30)))
        super().__init__(**kwargs)
        with self.canvas:
            self._c1 = Color(*self.color)
            self._circle = Line(circle=(self.center_x, self.center_y, 0), width=1.2)
            self._c2 = Color(*self.accent)
            self._arrow_lines = [Line(width=1.3, close=True) for _ in range(3)]
        self.bind(pos=self._sync, size=self._sync, color=self._sync_colors, accent=self._sync_colors)
        self._sync()

    def _sync(self, *_args) -> None:
        radius = min(self.width, self.height) / 2 - dp(2)
        self._circle.circle = (self.center_x, self.center_y, max(radius, 1))
        for index, line in enumerate(self._arrow_lines):
            angle = math.radians(90 + index * 120)
            points: list[float] = []
            for radius_factor, half_width in (
                (0.84, 0.10),
                (0.52, 0.10),
                (0.52, 0.24),
                (0.20, 0.0),
                (0.52, -0.24),
                (0.52, -0.10),
                (0.84, -0.10),
            ):
                r = radius * radius_factor
                offset = radius * half_width
                px = self.center_x + math.cos(angle) * r - math.sin(angle) * offset
                py = self.center_y + math.sin(angle) * r + math.cos(angle) * offset
                points.extend((px, py))
            line.points = points

    def _sync_colors(self, *_args) -> None:
        self._c1.rgba = self.color
        self._c2.rgba = self.accent


class HazardBar(Widget):
    """Átlós vörös-fekete osztályozósáv."""

    stripe_color = ColorProperty(t.hexc(t.RED, 0.52))
    base_color = ColorProperty(t.hexc(t.RED_DIM, 0.6))

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(t.STRIPE_H))
        super().__init__(**kwargs)
        with self.canvas:
            self._bg = Color(*self.base_color)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            self._stripe_instrs = []
            self._stripe_lines = []
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self.canvas.clear()
        with self.canvas:
            self.canvas.add(Color(*self.base_color))
            self.canvas.add(Rectangle(pos=self.pos, size=self.size))
            self.canvas.add(Color(*self.stripe_color))
            w, h = self.size
            step = max(dp(10), 11)
            for offset in range(-int(h), int(w) + int(h), int(step)):
                segment = self._clip_line(-h + offset, w, h)
                if not segment:
                    continue
                x1, y1, x2, y2 = segment
                self.canvas.add(Line(points=[x1, y1, x2, y2], width=dp(4)))

    def _clip_line(self, c: float, w: float, h: float):
        """Az y = x + c egyenes szakasza a téglalapon belül."""
        candidates = []
        for x in (0.0, w):
            y = x + c
            if 0 <= y <= h:
                candidates.append((x, y))
        for y in (0.0, h):
            x = y - c
            if 0 <= x <= w:
                candidates.append((x, y))
        unique = []
        for point in candidates:
            if not any(abs(point[0] - other[0]) < 0.1 and abs(point[1] - other[1]) < 0.1 for other in unique):
                unique.append(point)
        if len(unique) < 2:
            return None
        return unique[0][0], unique[0][1], unique[1][0], unique[1][1]


class GridBackdrop(Widget):
    """Halvány műszaki rács a teljes ablak mögé."""

    grid_color = ColorProperty(t.hexc(t.LINE, 0.45))
    major_color = ColorProperty(t.hexc(t.LINE, 0.85))
    step = NumericProperty(48)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self._minor_instr = Color(*self.grid_color)
            self._minor_lines: list[Line] = []
            self._major_instr = Color(*self.major_color)
            self._major_lines: list[Line] = []
        self.bind(pos=self._sync, size=self._sync, grid_color=self._sync_colors, major_color=self._sync_colors)
        self._sync()

    def _sync(self, *_args) -> None:
        self._minor_lines.clear()
        self._major_lines.clear()
        self.canvas.clear()
        w, h = self.size
        step = max(dp(24), self.step)
        x = 0
        index = 0
        while x <= w:
            with self.canvas.before:
                self.canvas.before.add(Color(*self.major_color if index % 5 == 0 else self.grid_color))
                self.canvas.before.add(Line(points=[x, 0, x, h], width=1))
            x += step
            index += 1
        y = 0
        index = 0
        while y <= h:
            with self.canvas.before:
                self.canvas.before.add(Color(*self.major_color if index % 5 == 0 else self.grid_color))
                self.canvas.before.add(Line(points=[0, y, w, y], width=1))
            y += step
            index += 1

    def _sync_colors(self, *_args) -> None:
        self._sync()


# --------------------------------------------------------------------------- #
# Gombok, chipek, navigáció
# --------------------------------------------------------------------------- #


class TechButton(HoverMixin, ButtonBehavior, BoxLayout):
    text = StringProperty("")
    variant = StringProperty("ghost")
    active = BooleanProperty(False)
    accent = ColorProperty(t.hexc(t.RED))

    _VARIANTS = {
        "ghost": (t.PANEL, t.INK, t.LINE, t.PANEL_HI),
        "quiet": (t.BG, t.MUTED, t.LINE, t.PANEL_ALT),
        "primary": (t.RED, "#ffffff", t.RED, t.RED_BRIGHT),
        "outline": (t.BG, t.INK_SOFT, t.LINE_STRONG, t.PANEL_ALT),
        "danger": (t.RED_DIM, t.RED_BRIGHT, t.RED_LINE, "#3a1719"),
        "nav": (t.BG, t.MUTED, t.LINE, t.PANEL_ALT),
        "chip": (t.PANEL, t.MUTED, t.LINE, t.PANEL_HI),
    }

    def __init__(self, **kwargs):
        text = kwargs.pop("text", "")
        variant = kwargs.pop("variant", "ghost")
        active = kwargs.pop("active", False)
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("height", dp(30))
        kwargs.setdefault("width", dp(104))
        kwargs.setdefault("padding", (dp(10), 0))
        super().__init__(orientation="horizontal", **kwargs)
        self._label = Label(
            text=text,
            font_size=sp(9.5),
            font_name=t.FONT_MONO_BOLD,
            color=t.hexc(t.INK),
            halign="center",
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        self.add_widget(self._label)
        with self.canvas.before:
            self._bg = Color(t.PANEL)
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._border = Color(*t.hexc(t.LINE))
            self._border_line = Line(rectangle=(*self.pos, *self.size), width=1)
        with self.canvas.after:
            self._accent = Color(*self.accent)
            self._accent_rect = Rectangle(pos=self.pos, size=(dp(2), dp(0)))
        self.bind(
            pos=self._sync,
            size=self._sync,
            text=self._sync_text,
            hovered=self._sync_style,
            active=self._sync_style,
            variant=self._sync_style,
            disabled=self._sync_style,
        )
        self.variant = variant
        self.active = active
        self.text = text
        self._sync_style()

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._border_line.rectangle = (*self.pos, *self.size)
        self._accent_rect.pos = (self.x, self.y)
        self._accent_rect.size = (dp(2), self.height if self.active else 0)
        self._label.text_size = (self.width - dp(8), self.height)
        self._label.size = (self.width, self.height)

    def _sync_text(self, *_args) -> None:
        self._label.text = self.text

    def _sync_style(self, *_args) -> None:
        bg, fg, border, hover_bg = self._VARIANTS.get(self.variant, self._VARIANTS["ghost"])
        if self.disabled:
            bg, fg, border = t.PANEL, t.GHOST, t.LINE
        elif self.variant == "nav" and self.active:
            bg, fg, border = t.PANEL, t.INK, t.LINE
            hover_bg = t.PANEL_HI
        elif self.active:
            bg, fg, border = t.RED_DIM, t.RED_BRIGHT, t.RED_LINE
        elif self.hovered:
            bg, fg = hover_bg, t.INK

        alpha = 0.0 if self.variant == "nav" and not self.active and not self.hovered else 1.0
        self._bg.rgba = t.hexc(bg, alpha)
        self._border.rgba = t.hexc(border, 0.8 if not self.active else 1.0)
        self._label.color = t.hexc(fg)
        if self.variant == "primary" or (self.variant == "nav" and self.active):
            self._accent_rect.size = (dp(2), self.height)
        elif self.active:
            self._accent_rect.size = (dp(2), self.height)
        else:
            self._accent_rect.size = (dp(2), 0)

    def on_release(self) -> None:
        pass


class SectionButton(HoverMixin, ButtonBehavior, BoxLayout):
    section_key = StringProperty("")
    code = StringProperty("")
    name = StringProperty("")
    count = NumericProperty(0)
    active = BooleanProperty(False)

    def __init__(self, **kwargs):
        section_key = kwargs.pop("section_key", "")
        code = kwargs.pop("code", "")
        name = kwargs.pop("name", "")
        count = kwargs.pop("count", 0)
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(38))
        kwargs.setdefault("padding", (dp(9), 0, dp(8), 0))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(orientation="horizontal", **kwargs)
        self.section_key = section_key
        self.code = code
        self.name = name
        self.count = count
        self._code = make_label(code, size=8, color=t.RED_BRIGHT, bold=True, width=dp(48), size_hint_x=None, halign="left")
        self._name = make_label(name, size=10.5, color=t.INK_SOFT, font=t.FONT_SANS, size_hint_x=1)
        self._count = make_label(f"{count:,}".replace(",", " "), size=8.5, color=t.FAINT, width=dp(46), size_hint_x=None, halign="right")
        for child in (self._code, self._name, self._count):
            child.pos_hint = {"center_y": 0.5}
            self.add_widget(child)
        with self.canvas.before:
            self._bg = Color(*t.hexc(t.PANEL, 0))
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._line_instr = Color(*t.hexc(t.LINE, 0.65))
            self._bottom = Line(points=[])
        with self.canvas.after:
            self._accent = Color(*t.hexc(t.RED))
            self._accent_rect = Rectangle(pos=self.pos, size=(dp(3), 0))
        self.bind(
            pos=self._sync,
            size=self._sync,
            hovered=self._sync_style,
            active=self._sync_style,
            count=self._sync_count,
        )
        self._sync()
        self._sync_style()

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._bottom.points = [self.x + dp(8), self.y, self.right - dp(8), self.y]
        self._accent_rect.pos = (self.x, self.y)
        self._accent_rect.size = (dp(3), self.height if self.active else 0)

    def _sync_count(self, *_args) -> None:
        self._count.text = f"{self.count:,}".replace(",", " ")

    def _sync_style(self, *_args) -> None:
        if self.active:
            self._bg.rgba = t.hexc(t.PANEL_HI)
            self._accent_rect.size = (dp(3), self.height)
            self._code.color = t.hexc(t.RED_BRIGHT)
            self._name.color = t.hexc(t.INK)
            self._count.color = t.hexc(t.GOLD)
        else:
            self._bg.rgba = t.hexc(t.PANEL_HI, 0.9) if self.hovered else (0, 0, 0, 0)
            self._accent_rect.size = (dp(3), 0)
            self._code.color = t.hexc(t.RED_BRIGHT if self.hovered else t.MUTED)
            self._name.color = t.hexc(t.INK if self.hovered else t.INK_SOFT)
            self._count.color = t.hexc(t.FAINT)


class ClassChip(HoverMixin, ButtonBehavior, BoxLayout):
    label = StringProperty("")
    count = NumericProperty(0)
    chip_color = ColorProperty(t.hexc(t.MUTED))
    active = BooleanProperty(False)

    def __init__(self, **kwargs):
        label = kwargs.pop("label", "")
        count = kwargs.pop("count", 0)
        chip_color = kwargs.pop("chip_color", t.MUTED)
        active = kwargs.pop("active", False)
        text_width = len(label) * dp(5.9)
        count_width = len(str(count)) * dp(5.4)
        width = dp(22) + dp(5) + dp(12) + text_width + count_width
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("height", dp(25))
        kwargs.setdefault("width", width)
        kwargs.setdefault("padding", (dp(8), 0, dp(8), 0))
        kwargs.setdefault("spacing", dp(6))
        super().__init__(orientation="horizontal", **kwargs)
        self.label = label
        self.count = count
        self.chip_color = t.hexc(chip_color)
        self.active = active
        self._dot = Widget(size_hint=(None, None), size=(dp(5), dp(5)))
        with self._dot.canvas:
            self._dot_color = Color(*self.chip_color)
            self._dot_rect = Rectangle(pos=self._dot.pos, size=self._dot.size)
        self._dot.bind(pos=self._sync_dot, size=self._sync_dot)
        self._text = make_label(label, size=8.5, color=t.INK_SOFT, bold=True, size_hint_x=None, width=text_width)
        self._count_label = make_label(str(count), size=8, color=t.FAINT, size_hint_x=None, width=count_width)
        self._dot.pos_hint = {"center_y": 0.5}
        self._text.pos_hint = {"center_y": 0.5}
        self._count_label.pos_hint = {"center_y": 0.5}
        self.add_widget(self._dot)
        self.add_widget(self._text)
        self.add_widget(self._count_label)
        with self.canvas.before:
            self._bg = Color(*t.hexc(t.PANEL))
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._border = Color(*t.hexc(t.LINE))
            self._border_line = Line(rectangle=(*self.pos, *self.size), width=1)
        self.bind(pos=self._sync, size=self._sync, hovered=self._sync_style, active=self._sync_style)
        self._sync()
        self._sync_style()

    def _sync_dot(self, *_args) -> None:
        self._dot_rect.pos = self._dot.pos
        self._dot_rect.size = self._dot.size

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._border_line.rectangle = (*self.pos, *self.size)

    def _sync_style(self, *_args) -> None:
        if self.active:
            self._bg.rgba = t.hexc(t.RED_DIM)
            self._border.rgba = t.hexc(t.RED_LINE)
            self._text.color = t.hexc(t.RED_BRIGHT)
            self._count_label.color = t.hexc(t.RED_BRIGHT)
        else:
            self._bg.rgba = t.hexc(t.PANEL_HI, 1.0) if self.hovered else t.hexc(t.PANEL, 0.8)
            self._border.rgba = t.hexc(t.LINE_STRONG if self.hovered else t.LINE)
            self._text.color = t.hexc(t.INK if self.hovered else t.INK_SOFT)
            self._count_label.color = t.hexc(t.FAINT)


class Pill(BoxLayout):
    def __init__(self, text: str, color: str = t.GREEN, bg: str | None = None, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("height", dp(20))
        width = dp(14) + len(text) * dp(5.8)
        kwargs.setdefault("width", width)
        kwargs.setdefault("padding", (dp(6), 0))
        super().__init__(orientation="horizontal", **kwargs)
        self._label = make_label(text, size=8, color=color, bold=True, halign="center")
        self.add_widget(self._label)
        with self.canvas.before:
            self._bg_color = Color(*t.hexc(bg or color, 0.10))
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._border = Color(*t.hexc(color, 0.34))
            self._line = Line(rectangle=(*self.pos, *self.size), width=1)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rectangle = (*self.pos, *self.size)


# --------------------------------------------------------------------------- #
# Kereső, lista
# --------------------------------------------------------------------------- #


class SearchInput(BoxLayout):
    hint = StringProperty("KERESÉS…")

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(42))
        kwargs.setdefault("padding", (dp(11), 0, dp(8), 0))
        kwargs.setdefault("spacing", dp(9))
        super().__init__(orientation="horizontal", **kwargs)
        self._prefix = make_label("/", size=13, color=t.RED_BRIGHT, bold=True, width=dp(11), size_hint_x=None)
        self.text_input = TextInput(
            text="",
            hint_text=self.hint,
            multiline=False,
            write_tab=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=t.hexc(t.INK),
            hint_text_color=t.hexc(t.FAINT),
            cursor_color=t.hexc(t.RED_BRIGHT),
            cursor_width=dp(1.4),
            selection_color=t.hexc(t.RED, 0.3),
            padding=(0, dp(11)),
            font_size=sp(12),
            font_name=t.FONT_MONO,
        )
        self.add_widget(self._prefix)
        self.add_widget(self.text_input)
        with self.canvas.before:
            self._bg = Color(*t.hexc(t.BG_DEEP, 0.9))
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._border = Color(*t.hexc(t.LINE_STRONG))
            self._line = Line(rectangle=(*self.pos, *self.size), width=1)
            self._edge = Color(*t.hexc(t.RED))
            self._edge_rect = Rectangle(pos=self.pos, size=(dp(2), self.height))
        self.bind(pos=self._sync, size=self._sync)
        self.text_input.bind(focus=self._on_focus)
        self._sync()

    def _on_focus(self, _input, focused: bool) -> None:
        self._border.rgba = t.hexc(t.RED if focused else t.LINE_STRONG)

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rectangle = (*self.pos, *self.size)
        self._edge_rect.pos = self.pos
        self._edge_rect.size = (dp(2), self.height)

    @property
    def text(self) -> str:
        return self.text_input.text


class ResultRow(HoverMixin, RecycleDataViewBehavior, ButtonBehavior, BoxLayout):
    """Egy sor az archívum-táblázatban."""

    row_index = NumericProperty(0)
    class_color = ColorProperty(t.hexc(t.MUTED))

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(t.ROW_H))
        kwargs.setdefault("padding", (dp(12), 0, dp(12), 0))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(orientation="horizontal", **kwargs)
        self._index = make_label("0000", size=8, color=t.FAINT, width=dp(42), size_hint_x=None)
        self._code = make_label("SCP-000", size=10, color=t.INK, bold=True, width=dp(118), size_hint_x=None)
        self._title = make_label("", size=11.5, color=t.INK_SOFT, font=t.FONT_SANS, size_hint_x=1, shorten=True)
        self._class = make_label("SAFE", size=8, color=t.MUTED, bold=True, width=dp(102), size_hint_x=None)
        self._series = make_label("I. SOROZAT", size=8, color=t.FAINT, width=dp(96), size_hint_x=None, halign="right")
        for child in (self._index, self._code, self._title, self._class, self._series):
            child.pos_hint = {"center_y": 0.5}
            self.add_widget(child)
        self.entry_uid = ""
        self.row_index_value = 0
        with self.canvas.before:
            self._bg = Color(*t.hexc(t.PANEL, 0))
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._sep_instr = Color(*t.hexc(t.LINE, 0.55))
            self._sep = Line(points=[])
        with self.canvas.after:
            self._bar = Color(*t.hexc(t.RED, 0))
            self._bar_rect = Rectangle(pos=self.pos, size=(dp(2), self.height))
        self.bind(pos=self._sync, size=self._sync, hovered=self._sync_style)
        self._sync()

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._sep.points = [self.x + dp(10), self.y, self.right - dp(10), self.y]
        self._bar_rect.pos = self.pos
        self._bar_rect.size = (dp(2), self.height)

    def refresh_view_attrs(self, rv, index, data):
        self.entry_uid = data.get("entry_uid", "")
        self.row_index = index
        self._index.text = f"{index + 1:04d}"
        self._code.text = data.get("code", "")
        self._title.text = data.get("title", "")
        self._class.text = data.get("class_label", "—")
        self._series.text = data.get("series", "")
        color = t.hexc(data.get("class_color", t.MUTED))
        self._class.color = color
        self.class_color = color
        self._title.color = t.hexc(t.INK)
        self._sync_style()
        return super().refresh_view_attrs(rv, index, data)

    def _sync_style(self, *_args) -> None:
        if self.hovered:
            self._bg.rgba = t.hexc(t.PANEL_HI, 0.92)
            self._bar.rgba = t.hexc(t.RED, 0.9)
            self._title.color = t.hexc(t.INK)
        else:
            self._bg.rgba = t.hexc(t.PANEL, 0.32) if self.row_index % 2 else (0.0, 0.0, 0.0, 0.0)
            self._bar.rgba = t.hexc(t.RED, 0)
            self._title.color = t.hexc(t.INK_SOFT)

    def on_release(self) -> None:
        app = App.get_running_app()
        if app and self.entry_uid:
            app.open_entry_uid(self.entry_uid)


class ListHeader(BoxLayout):
    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(27))
        kwargs.setdefault("padding", (dp(12), 0, dp(12), 0))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(orientation="horizontal", **kwargs)
        for text, width, align in (
            ("#", 42, "left"),
            ("AZONOSÍTÓ", 118, "left"),
            ("MEGNEVEZÉS", 0, "left"),
            ("OSZTÁLY", 102, "left"),
            ("SOROZAT", 96, "right"),
        ):
            label = make_label(text, size=7.5, color=t.FAINT, bold=True, halign=align)
            if width:
                label.width = dp(width)
                label.size_hint_x = None
            else:
                label.size_hint_x = 1
            label.pos_hint = {"center_y": 0.5}
            self.add_widget(label)
        with self.canvas:
            self._instr = Color(*t.hexc(t.LINE_STRONG))
            self._line = Line(points=[])
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self._line.points = [self.x, self.y, self.right, self.y]


# --------------------------------------------------------------------------- #
# Műszerek
# --------------------------------------------------------------------------- #


class SegmentGauge(Widget):
    value = NumericProperty(0.72)
    color = ColorProperty(t.hexc(t.GREEN))
    segments = NumericProperty(20)
    gap = NumericProperty(2)

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(18))
        super().__init__(**kwargs)
        with self.canvas:
            self._colors = []
            self._rects = []
        self.bind(pos=self._sync, size=self._sync, value=self._sync, color=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self.canvas.clear()
        count = max(1, int(self.segments))
        gap = dp(self.gap)
        width = max(1.0, (self.width - gap * (count - 1)) / count)
        filled = round(max(0.0, min(1.0, self.value)) * count)
        for index in range(count):
            x = self.x + index * (width + gap)
            with self.canvas:
                color = self.color if index < filled else t.hexc(t.LINE, 0.9)
                self.canvas.add(Color(*color))
                self.canvas.add(Rectangle(pos=(x, self.y), size=(width, self.height)))


class Oscilloscope(Widget):
    color = ColorProperty(t.hexc(t.RED_BRIGHT))
    secondary = ColorProperty(t.hexc(t.RED, 0.25))
    signature = ListProperty([])

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(64))
        super().__init__(**kwargs)
        self._phase = 0.0
        with self.canvas:
            self._grid = Color(*t.hexc(t.LINE, 0.85))
            self._grid_lines = [Line(width=1) for _ in range(8)]
            self._axis = Color(*t.hexc(t.LINE_STRONG))
            self._axis_line = Line(width=1)
            self._trace_color = Color(*self.color)
            self._trace = Line(width=1.2)
            self._ghost_color = Color(*self.secondary)
            self._ghost = Line(width=1)
            self._cursor_instr = Color(*t.hexc(t.RED))
            self._cursor = Line(width=1)
        self.bind(pos=self._sync_geometry, size=self._sync_geometry, color=self._sync_colors)
        self._sync_geometry()
        self._event = Clock.schedule_interval(self._tick, 1 / 24)
        self.bind(parent=self._on_parent)

    def _on_parent(self, _widget, parent) -> None:
        if parent is None and getattr(self, "_event", None):
            self._event.cancel()

    def _sync_colors(self, *_args) -> None:
        self._trace_color.rgba = self.color
        self._ghost_color.rgba = self.secondary

    def _sync_geometry(self, *_args) -> None:
        x, y, w, h = self.pos[0], self.pos[1], self.width, self.height
        self._grid_lines[0].points = [x, y + h * 0.25, x + w, y + h * 0.25]
        self._grid_lines[1].points = [x, y + h * 0.5, x + w, y + h * 0.5]
        self._grid_lines[2].points = [x, y + h * 0.75, x + w, y + h * 0.75]
        self._grid_lines[3].points = [x + w * 0.25, y, x + w * 0.25, y + h]
        self._grid_lines[4].points = [x + w * 0.5, y, x + w * 0.5, y + h]
        self._grid_lines[5].points = [x + w * 0.75, y, x + w * 0.75, y + h]
        self._grid_lines[6].points = [x, y, x + w, y]
        self._grid_lines[7].points = [x, y + h, x + w, y + h]
        self._axis_line.points = [x, y + h / 2, x + w, y + h / 2]
        self._cursor.points = [x, y, x, y + h]
        self._tick(0)

    def _tick(self, dt: float | None) -> None:
        if not self.width or not self.height:
            return
        self._phase += (dt or 0) * 2.0
        x, y, w, h = self.pos[0], self.pos[1], self.width, self.height
        points = []
        ghost = []
        samples = 72
        signature = self.signature or [0.4, 0.7, 0.5, 0.8, 0.55, 0.35, 0.7]
        for index in range(samples):
            ratio = index / (samples - 1)
            base = signature[index % len(signature)]
            value = (
                math.sin(ratio * 15 + self._phase) * 0.21
                + math.sin(ratio * 37 - self._phase * 1.7) * 0.09
                + (base - 0.5) * 0.18
            )
            py = y + h * 0.5 + value * h
            px = x + ratio * w
            points.extend((px, py))
            ghost.extend((px, y + h * 0.5 + value * h * 0.45 + h * 0.13))
        self._trace.points = points
        self._ghost.points = ghost
        cursor_x = x + ((self._phase * 23) % max(1.0, w))
        self._cursor.points = [cursor_x, y, cursor_x, y + h]


class Radar(Widget):
    color = ColorProperty(t.hexc(t.CYAN))
    blip_color = ColorProperty(t.hexc(t.RED_BRIGHT))
    seed = NumericProperty(7)

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(238), dp(238)))
        super().__init__(**kwargs)
        self._angle = 0.0
        self._blips = self._make_blips(self.seed)
        with self.canvas:
            self._ring_color = Color(*t.hexc(t.CYAN, 0.23))
            self._rings = [Line(circle=(self.center_x, self.center_y, 0), width=1) for _ in range(4)]
            self._cross_color = Color(*t.hexc(t.CYAN, 0.18))
            self._cross = [Line(width=1) for _ in range(2)]
            self._sweep_color = Color(*t.hexc(t.CYAN, 0.5))
            self._sweep = Line(width=1.2)
            self._trail_color = Color(*t.hexc(t.CYAN, 0.10))
            self._trails = [Line(width=1) for _ in range(9)]
            self._blip_colors = []
            self._blip_ellipses = []
            for _ in self._blips:
                self._blip_colors.append(Color(*t.hexc(t.RED_BRIGHT, 0)))
                self._blip_ellipses.append(
                    Ellipse(pos=(self.center_x, self.center_y), size=(dp(3), dp(3)))
                )
        self.bind(pos=self._sync_geometry, size=self._sync_geometry)
        self._sync_geometry()
        self._event = Clock.schedule_interval(self._tick, 1 / 26)
        self.bind(parent=self._on_parent)

    @staticmethod
    def _make_blips(seed: int) -> list[tuple[float, float, float]]:
        rng = random.Random(int(seed) + 913)
        blips = []
        for _ in range(13):
            angle = rng.random() * math.tau
            radius = math.sqrt(rng.random()) * 0.83
            speed = rng.uniform(0.4, 1.7)
            blips.append((angle, radius, speed))
        return blips

    def _on_parent(self, _widget, parent) -> None:
        if parent is None and getattr(self, "_event", None):
            self._event.cancel()

    def _sync_geometry(self, *_args) -> None:
        radius = min(self.width, self.height) / 2 - dp(4)
        for index, ring in enumerate(self._rings):
            ring.circle = (self.center_x, self.center_y, radius * (index + 1) / 4)
        self._cross[0].points = [self.center_x - radius, self.center_y, self.center_x + radius, self.center_y]
        self._cross[1].points = [self.center_x, self.center_y - radius, self.center_x, self.center_y + radius]
        self._tick(0)

    def _tick(self, dt: float | None) -> None:
        if not self.width:
            return
        self._angle = (self._angle + (dt or 0) * 0.8) % math.tau
        radius = min(self.width, self.height) / 2 - dp(4)
        cx, cy = self.center_x, self.center_y
        ex = cx + math.cos(self._angle) * radius
        ey = cy + math.sin(self._angle) * radius
        self._sweep.points = [cx, cy, ex, ey]
        for index, trail in enumerate(self._trails):
            angle = self._angle - (index + 1) * 0.035
            self._trails_color = None
            trail.points = [
                cx,
                cy,
                cx + math.cos(angle) * radius,
                cy + math.sin(angle) * radius,
            ]
        for index, (angle, distance, speed) in enumerate(self._blips):
            pulse = (math.sin(self._angle * 2.2 + angle * 5) + 1) / 2
            bx = cx + math.cos(angle + self._angle * 0.02 * speed) * radius * distance
            by = cy + math.sin(angle + self._angle * 0.02 * speed) * radius * distance
            size = dp(2.2) + pulse * dp(1.7)
            self._blip_colors[index].rgba = t.hexc(t.RED_BRIGHT, 0.25 + 0.6 * pulse)
            self._blip_ellipses[index].pos = (bx - size / 2, by - size / 2)
            self._blip_ellipses[index].size = (size, size)


class Barcode(Widget):
    seed = NumericProperty(1)
    color = ColorProperty(t.hexc(t.INK, 0.82))

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(32))
        super().__init__(**kwargs)
        self.bind(pos=self._sync, size=self._sync, seed=self._sync, color=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self.canvas.clear()
        if self.width < 8:
            return
        rng = random.Random(int(self.seed) or 1)
        with self.canvas:
            self.canvas.add(Color(*self.color))
            self.canvas.add(Rectangle(pos=(self.x, self.y), size=(self.width, dp(1))))
        total = 0.0
        bars = []
        while total < self.width - dp(4):
            bar = rng.choice((1.0, 1.4, 2.0, 2.6, 3.2))
            gap = rng.choice((1.0, 1.4, 2.0, 2.6))
            bars.append((bar, gap))
            total += (bar + gap) * dp(1)
        scale = (self.width - dp(4)) / max(total, 1)
        x = self.x + dp(2)
        for bar, gap in bars:
            bar_w = bar * dp(1) * scale
            gap_w = gap * dp(1) * scale
            with self.canvas:
                self.canvas.add(Color(*self.color))
                self.canvas.add(Rectangle(pos=(x, self.y), size=(max(1.0, bar_w), self.height - dp(1))))
            x += bar_w + gap_w


class LogFeed(BoxLayout):
    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("spacing", dp(4))
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self._lines: list[Label] = []
        self.bind(width=self._sync_width)

    def _sync_width(self, *_args) -> None:
        for line in self._lines:
            line.text_size = (self.width, None)

    def add(self, message: str, tone: str = "info") -> None:
        prefix_color = {
            "info": t.MUTED,
            "ok": t.GREEN,
            "warn": t.AMBER,
            "crit": t.RED_BRIGHT,
        }.get(tone, t.MUTED)
        timestamp = datetime.now().strftime("%H:%M:%S")
        label = AutoLabel()
        label.text = f"[{timestamp}] [{tone.upper():<4}] {message}"
        label.font_name = t.FONT_MONO
        label.font_size = sp(8.3)
        label.color = t.hexc(t.INK_SOFT if tone == "info" else prefix_color)
        label.text_size = (self.width, None)
        self.add_widget(label)
        self._lines.append(label)
        while len(self._lines) > 6:
            old = self._lines.pop(0)
            self.remove_widget(old)
        self.height = sum(line.height + dp(4) for line in self._lines)


class TickerBar(BoxLayout):
    messages = ListProperty([])
    _index = NumericProperty(0)

    def __init__(self, messages: list[str] | None = None, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(t.FOOTER_H))
        kwargs.setdefault("padding", (dp(12), 0))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(orientation="horizontal", **kwargs)
        self.messages = messages or [
            "MINDEN TÁROLÓEGYSÉG ZÁRVA",
            "A 4. SZINTŰ HOZZÁFÉRÉS ENGEDÉLYEZVE",
            "MEMETIKUS SZŰRŐ: AKTÍV",
        ]
        self._badge_panel = BoxLayout(size_hint=(None, None), size=(dp(68), dp(16)), padding=0, pos_hint={"center_y": 0.5})
        with self._badge_panel.canvas.before:
            self._badge_c = Color(*t.hexc(t.RED))
            self._badge_rect = Rectangle(pos=self._badge_panel.pos, size=self._badge_panel.size)
        self._badge_panel.bind(pos=self._sync_badge, size=self._sync_badge)
        self._badge = make_label("FIGYELEM", size=7.5, color=t.BG, bold=True, size_hint=(1, 1), halign="center")
        self._badge_panel.add_widget(self._badge)
        self._message = make_label(self.messages[0], size=8.2, color=t.INK_SOFT)
        self._message.pos_hint = {"center_y": 0.5}
        self.add_widget(self._badge_panel)
        self.add_widget(self._message)
        self._event = Clock.schedule_interval(self._next, 7.5)

    def _sync_badge(self, *_args) -> None:
        self._badge_rect.pos = self._badge_panel.pos
        self._badge_rect.size = self._badge_panel.size

    def _next(self, _dt: float) -> None:
        self._index = (self._index + 1) % max(1, len(self.messages))
        anim = Animation(opacity=0, duration=0.18) + Animation(opacity=1, duration=0.22)
        self._message.text = self.messages[self._index]
        anim.start(self._message)


class StatusDot(Widget):
    color = ColorProperty(t.hexc(t.GREEN))

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(10), dp(10)))
        super().__init__(**kwargs)
        self._pulse = 0.0
        with self.canvas:
            self._glow_c = Color(*t.hexc(t.GREEN, 0.16))
            self._glow = Ellipse(pos=self.pos, size=self.size)
            self._dot_c = Color(*self.color)
            self._dot = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync, color=self._sync_colors)
        self._event = Clock.schedule_interval(self._tick, 1 / 15)
        self.bind(parent=self._on_parent)
        self._sync()

    def _on_parent(self, _widget, parent) -> None:
        if parent is None and getattr(self, "_event", None):
            self._event.cancel()

    def _tick(self, dt: float) -> None:
        self._pulse += dt
        alpha = 0.10 + 0.10 * (math.sin(self._pulse * 2.4) + 1) / 2
        self._glow_c.rgba = t.rgba(self.color, alpha)
        size = self.width * (1.0 + 0.5 * (math.sin(self._pulse * 2.4) + 1) / 2)
        self._glow.pos = (self.center_x - size / 2, self.center_y - size / 2)
        self._glow.size = (size, size)

    def _sync(self, *_args) -> None:
        self._dot.pos = self.pos
        self._dot.size = self.size
        self._glow.pos = self.pos
        self._glow.size = self.size

    def _sync_colors(self, *_args) -> None:
        self._dot_c.rgba = self.color
        self._glow_c.rgba = t.rgba(self.color, 0.16)
