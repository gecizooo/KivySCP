"""Képernyők: archívum, dosszié, rendszerdiagnosztika, oldalsávok."""

from __future__ import annotations

import math
import os
import random
import time
from collections import Counter
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, ColorProperty, NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

import theme as t
from data import SECTIONS, TOTAL_RECORDS, SECTION_BY_KEY, Entry, RawSection, Section
from widgets import (
    AutoLabel,
    ClipBox,
    Barcode,
    ClassChip,
    Divider,
    HazardBar,
    ListHeader,
    LogFeed,
    Oscilloscope,
    Pill,
    Radar,
    refresh_hover_tree,
    ScpLogo,
    SearchInput,
    SectionButton,
    SegmentGauge,
    StatusDot,
    TechButton,
    TechPanel,
    make_label,
)


def _auto_height(widget: BoxLayout) -> BoxLayout:
    widget.size_hint_y = None
    widget.bind(minimum_height=widget.setter("height"))
    return widget


def _panel_header(number: str, title: str, *, color: str = t.MUTED) -> BoxLayout:
    row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(20), spacing=dp(9))
    row.add_widget(make_label(number, size=8, color=t.RED_BRIGHT, bold=True, width=dp(20), size_hint_x=None))
    row.add_widget(make_label(title.upper(), size=8.2, color=color, bold=True, size_hint_x=1))
    rule = Divider(color=t.hexc(t.LINE))
    rule.size_hint_x = 1
    rule.size_hint_y = None
    rule.height = dp(1)
    rule.width = dp(40)
    row.add_widget(rule)
    return row


class BulletLine(BoxLayout):
    def __init__(self, text: str, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("spacing", dp(8))
        super().__init__(orientation="horizontal", **kwargs)
        marker = make_label("◆", size=7.5, color=t.RED_BRIGHT, width=dp(14), size_hint_x=None, valign="top")
        marker.height = dp(16)
        body = AutoLabel(
            text=text,
            font_name=t.FONT_SANS,
            font_size=sp(12.2),
            color=t.hexc(t.INK_SOFT),
            line_height=1.42,
        )
        body.bind(height=self._sync_height)
        self.add_widget(marker)
        self.add_widget(body)
        self._sync_height()

    def _sync_height(self, *_args) -> None:
        heights = [child.height for child in self.children]
        self.height = max(heights) + dp(5)


class MetaCell(BoxLayout):
    def __init__(self, caption: str, value: str, **kwargs):
        kwargs.setdefault("size_hint", (1, None))
        kwargs.setdefault("height", dp(61))
        kwargs.setdefault("padding", (dp(10), dp(7)))
        kwargs.setdefault("spacing", dp(3))
        super().__init__(orientation="vertical", **kwargs)
        self.add_widget(make_label(caption.upper(), size=7.1, color=t.FAINT, bold=True))
        self._value = make_label(
            value or "—",
            size=10.2,
            color=t.INK_SOFT,
            font=t.FONT_SANS,
            shorten=True,
            size_hint_y=None,
            height=dp(17),
        )
        self.add_widget(self._value)
        with self.canvas.after:
            self._line_instr = Color(*t.hexc(t.LINE, 0.65))
            self._line = Line(points=[])
            self._right_instr = Color(*t.hexc(t.LINE, 0.45))
            self._right = Line(points=[])
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self._line.points = [self.x, self.y, self.right, self.y]
        self._right.points = [self.right, self.y, self.right, self.top]


class MetaGrid(TechPanel):
    def __init__(self, fields: list[tuple[str, str]], **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (0, 0, 0, 0))
        kwargs.setdefault("spacing", 0)
        super().__init__(**kwargs)
        fields = fields[:12]
        rows = max(1, (len(fields) + 3) // 4)
        grid = GridLayout(
            cols=4,
            spacing=0,
            size_hint_y=None,
            height=dp(61) * rows,
        )
        for caption, value in fields:
            grid.add_widget(MetaCell(caption, value))
        self.add_widget(grid)
        self.height = grid.height


class SectionPanel(TechPanel):
    def __init__(self, index: int, section: RawSection, lang: str, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (dp(16), dp(13)))
        kwargs.setdefault("spacing", dp(8))
        kwargs.setdefault("accent_color", t.hexc(t.RED, 0.55))
        super().__init__(**kwargs)
        label = section.label_en if lang == "EN" and section.label_en else section.label_hu
        self.add_widget(_panel_header(f"{index:02d}", label or "DOKUMENTÁCIÓ"))
        body = section.hu
        paragraphs = section.paragraphs_hu
        if lang == "EN":
            body = section.en or section.hu
            paragraphs = section.paragraphs_en or section.paragraphs_hu
        if body:
            paragraphs = list(paragraphs) + [part.strip() for part in str(body).split("\n") if part.strip()]
        if not paragraphs:
            self.add_widget(AutoLabel(text="A bejegyzés tartalma nem elérhető.", font_name=t.FONT_SERIF, font_size=sp(12), color=t.hexc(t.FAINT)))
        else:
            for paragraph in paragraphs:
                if section.bullets:
                    self.add_widget(BulletLine(paragraph))
                else:
                    self.add_widget(
                        AutoLabel(
                            text=paragraph,
                            font_name=t.FONT_SERIF,
                            font_size=sp(13.1),
                            color=t.hexc(t.INK_SOFT),
                            line_height=1.52,
                        )
                    )
        self._auto_size()

    def _auto_size(self, *_args) -> None:
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))
        self.height = self.minimum_height


class QuotePanel(TechPanel):
    def __init__(self, quote: str, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (dp(18), dp(12)))
        kwargs.setdefault("accent_color", t.hexc(t.RED))
        super().__init__(**kwargs)
        self.add_widget(make_label("IDÉZET / QUOTE", size=7.2, color=t.RED_BRIGHT, bold=True))
        quote = quote.strip()
        if quote.startswith("„"):
            quote = quote[1:]
        if quote.endswith("”"):
            quote = quote[:-1]
        self.add_widget(
            AutoLabel(
                text=f"„{quote}”",
                font_name=t.FONT_SERIF_ITALIC,
                font_size=sp(14.5),
                color=t.hexc(t.INK),
                line_height=1.35,
            )
        )
        self.bind(minimum_height=self.setter("height"))
        self.height = self.minimum_height


class DocHeader(BoxLayout):
    def __init__(self, entry: Entry, lang: str, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("spacing", dp(6))
        super().__init__(**kwargs)
        kicker = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(22), spacing=dp(8))
        logo = ScpLogo(size=(dp(17), dp(17)))
        kicker.add_widget(logo)
        kicker.add_widget(
            make_label(
                f"ENTITÁSDOKUMENTUM  /  {entry.series}  /  {entry.object_class}",
                size=7.6,
                color=t.RED_BRIGHT,
                bold=True,
                size_hint_x=None,
            )
        )
        self.add_widget(kicker)
        self.add_widget(make_label(entry.code, size=10.5, color=t.RED_BRIGHT, bold=True))
        title = AutoLabel(
            text=entry.label(lang),
            font_name=t.FONT_DISPLAY,
            font_size=sp(38),
            color=t.hexc(t.INK),
            line_height=1.0,
        )
        self.add_widget(title)
        if entry.subtitle:
            self.add_widget(
                AutoLabel(
                    text=entry.subtitle,
                    font_name=t.FONT_SERIF_ITALIC,
                    font_size=sp(13),
                    color=t.hexc(t.MUTED),
                )
            )
        pills = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(24), spacing=dp(6))
        pills.add_widget(Pill(entry.object_class, t.class_color(entry.object_class)))
        pills.add_widget(Pill(entry.status, t.GREEN if "AKTÍV" in entry.status.upper() or "TÁROLT" in entry.status.upper() else t.MUTED))
        pills.add_widget(Pill(f"{entry.clearance}. SZINT", t.GOLD))
        pills.add_widget(Pill(f"KOCKÁZAT {entry.danger}/5", t.RED_BRIGHT if entry.danger >= 4 else t.AMBER))
        self.add_widget(pills)
        self.add_widget(Divider(color=t.hexc(t.LINE), height=dp(1)))
        self.bind(minimum_height=self.setter("height"))
        self.height = self.minimum_height


class DocSideData(TechPanel):
    def __init__(self, entry: Entry, lang: str, redacted: bool = False, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (dp(14), dp(11)))
        kwargs.setdefault("spacing", dp(6))
        kwargs.setdefault("accent_color", t.hexc(t.RED, 0.5))
        super().__init__(**kwargs)
        self.add_widget(_panel_header("Σ", "DOSSZIÉ-INTEGRITÁS"))
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(62), spacing=dp(16))
        left = BoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(4))
        left.add_widget(Barcode(seed=entry.barcode_seed, height=dp(34)))
        left.add_widget(make_label("CRC ████ ████ ████ ████" if redacted else f"CRC {entry.checksum}", size=7.2, color=t.FAINT))
        row.add_widget(left)
        right = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(250), spacing=dp(3))
        words = len(entry.intro_hu.split()) + sum(len(section.hu.split()) for section in entry.raw_sections)
        read_minutes = max(1, math.ceil(words / 180))
        for caption, value in (
            ("OLVASÁSI IDŐ", f"~{read_minutes} perc"),
            ("FRISSÍTVE", "████-██-██" if redacted else entry.stamp),
            ("KOORDINÁTA", "██.████° / █.████°" if redacted else f"41.4036° N / 2.1744° E"),
            ("DOKUMENTUM NYELVE", lang),
        ):
            line = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(13), spacing=dp(6))
            line.add_widget(make_label(caption, size=6.8, color=t.FAINT, size_hint_x=1))
            line.add_widget(make_label(value, size=7.2, color=t.INK_SOFT, halign="right", size_hint_x=None))
            right.add_widget(line)
        row.add_widget(right)
        self.add_widget(row)
        self.bind(minimum_height=self.setter("height"))
        self.height = self.minimum_height


class RelatedPanel(TechPanel):
    def __init__(self, entry: Entry, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (dp(15), dp(12)))
        kwargs.setdefault("spacing", dp(9))
        super().__init__(**kwargs)
        self.add_widget(_panel_header("↗", "KAPCSOLÓDÓ DOKUMENTUMOK"))
        if not entry.related:
            self.add_widget(make_label("Nincs regisztrált kereszthivatkozás.", size=9, color=t.FAINT))
        else:
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(28), spacing=dp(6))
            for code in entry.related[:6]:
                button = TechButton(text=code, variant="outline", width=dp(42) + len(code) * dp(6.2), height=dp(26))
                button.bind(on_release=lambda _btn, c=code: App.get_running_app().open_code(c))
                row.add_widget(button)
            if len(entry.related) > 6:
                row.add_widget(make_label(f"+{len(entry.related) - 6}", size=8, color=t.FAINT))
            self.add_widget(row)
        self.bind(minimum_height=self.setter("height"))
        self.height = self.minimum_height


class DocEndBar(BoxLayout):
    def __init__(self, entry: Entry, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(24))
        kwargs.setdefault("padding", (dp(2), 0))
        super().__init__(orientation="horizontal", **kwargs)
        self.add_widget(make_label("■ DOKUMENTUM VÉGE", size=7.2, color=t.FAINT, bold=True, size_hint_x=None))
        self.add_widget(Widget(size_hint_x=1))
        self.add_widget(make_label(f"{entry.code}  //  {entry.checksum}", size=7.2, color=t.FAINT))


# --------------------------------------------------------------------------- #
# Archívum
# --------------------------------------------------------------------------- #


class ArchiveScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(name="archive", **kwargs)
        self.entries: list[Entry] = []
        self.entry_map: dict[str, Entry] = {}
        self.class_filter = ""
        self.descending = False
        self._search_event = None
        self._filter_events = 0
        self._last_elapsed = 0.0

        self.root = BoxLayout(orientation="vertical", spacing=dp(8))
        self.add_widget(self.root)

        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(76), spacing=dp(16))
        left = BoxLayout(orientation="vertical", spacing=dp(1), size_hint=(1, None), height=dp(70), pos_hint={"center_y": 0.5})
        self.kicker = make_label("ADATBÁZIS // SCP", size=7.5, color=t.RED_BRIGHT, bold=True)
        title_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(34), spacing=dp(8))
        title_row.add_widget(
            Label(
                text="ARCHÍVUM",
                font_name=t.FONT_DISPLAY,
                font_size=sp(29),
                color=t.hexc(t.INK),
                halign="left",
                valign="middle",
                size_hint_x=None,
                width=dp(198),
            )
        )
        self.section_title = make_label("FŐARCHÍVUM", size=8, color=t.FAINT, bold=True)
        title_row.add_widget(self.section_title)
        left.add_widget(self.kicker)
        left.add_widget(title_row)
        self.total_label = make_label("3 000 BEJEGYZÉS", size=8, color=t.GOLD, bold=True, halign="right")
        left.add_widget(self.total_label)
        header.add_widget(left)
        header.add_widget(Widget(size_hint_x=1))
        action_col = BoxLayout(orientation="vertical", size_hint=(None, None), size=(dp(112), dp(58)), spacing=dp(4), pos_hint={"center_y": 0.5})
        self.refresh_button = TechButton(text="FRISSÍTÉS", variant="outline", width=dp(112), height=dp(28))
        self.refresh_button.bind(on_release=lambda _b: App.get_running_app().refresh_current())
        self.system_button = TechButton(text="DIAGNOSZTIKA", variant="quiet", width=dp(112), height=dp(26))
        self.system_button.bind(on_release=lambda _b: App.get_running_app().go_system())
        action_col.add_widget(self.refresh_button)
        action_col.add_widget(self.system_button)
        header.add_widget(action_col)
        self.root.add_widget(header)

        search_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(42), spacing=dp(6))
        self.search = SearchInput(size_hint_x=1, hint="KERESÉS — ID, CÍM, TARTALOM, class:KETER, series:II")
        self.search.text_input.bind(text=self._on_query_changed)
        search_row.add_widget(self.search)
        self.clear_button = TechButton(text="TÖRLÉS", variant="quiet", width=dp(67), height=dp(42))
        self.clear_button.bind(on_release=lambda _b: self.clear_search())
        self.sort_button = TechButton(text="ID ↑", variant="outline", width=dp(74), height=dp(42))
        self.sort_button.bind(on_release=lambda _b: self._toggle_sort())
        search_row.add_widget(self.clear_button)
        search_row.add_widget(self.sort_button)
        self.root.add_widget(search_row)

        chips_wrap = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(28), spacing=dp(8))
        chips_wrap.add_widget(make_label("OSZTÁLY", size=7.2, color=t.FAINT, bold=True, width=dp(58), size_hint_x=None))
        self.chips_scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=True,
            do_scroll_y=False,
            bar_width=dp(2),
            bar_color=t.hexc(t.RED, 0.55),
            bar_inactive_color=t.hexc(t.LINE),
            scroll_type=["bars", "content"],
        )
        self.chips_box = BoxLayout(orientation="horizontal", size_hint=(None, 1), spacing=dp(6))
        self.chips_box.bind(minimum_width=self.chips_box.setter("width"))
        self.chips_scroll.add_widget(self.chips_box)
        self.chips_scroll.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.chips_box),
            scroll_y=lambda *_args: refresh_hover_tree(self.chips_box),
        )
        chips_wrap.add_widget(self.chips_scroll)
        self.root.add_widget(chips_wrap)

        list_panel = TechPanel(size_hint=(1, 1), padding=(0, 0, 0, 0), spacing=0)
        list_panel.show_corners = False
        top_pad = Widget(size_hint_y=None, height=dp(4))
        list_panel.add_widget(top_pad)
        list_panel.add_widget(ListHeader())
        self.rv = self._build_recycleview()
        self.rv.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.rv),
            scroll_y=lambda *_args: refresh_hover_tree(self.rv),
        )
        list_content = ClipBox(size_hint=(1, 1))
        list_content.add_widget(self.rv)
        self.empty = Label(
            text="NINCS TALÁLAT\n\nA lekérdezés nem adott vissza egyetlen dossziét sem.\nPróbáld törölni a szűrőket, vagy más kulcsszót használni.",
            font_name=t.FONT_MONO,
            font_size=sp(10),
            color=t.hexc(t.FAINT),
            halign="center",
            valign="middle",
            text_size=(dp(500), None),
            size_hint=(None, None),
            size=(dp(500), dp(90)),
            pos_hint={"center_x": 0.5, "center_y": 0.54},
            opacity=0,
        )
        list_content.add_widget(self.empty)
        list_panel.add_widget(list_content)
        self.list_footer = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(24), padding=(dp(12), 0), spacing=dp(8))
        self.result_label = make_label("MEGJELENÍTVE: 0 / 0", size=7.2, color=t.FAINT, bold=True, pos_hint={"center_y": 0.5})
        self.timing_label = make_label("", size=7.2, color=t.FAINT, pos_hint={"center_y": 0.5})
        self.list_footer.add_widget(self.result_label)
        self.list_footer.add_widget(Widget(size_hint_x=1))
        self.list_footer.add_widget(self.timing_label)
        list_panel.add_widget(self.list_footer)
        self.progress = SegmentGauge(value=0.0, segments=40, height=dp(3), color=t.hexc(t.RED, 0.9))
        list_panel.add_widget(self.progress)
        self.root.add_widget(list_panel)

        self._key_hint = make_label(
            "CTRL+F KERESÉS   ·   CTRL+R VÉLETLEN DOSSZIÉ   ·   ESC VISSZA   ·   F1 SÚGÓ",
            size=6.8,
            color=t.FAINT,
        )
        self.root.add_widget(self._key_hint)

    def _build_recycleview(self):
        from kivy.factory import Factory
        from kivy.uix.recycleboxlayout import RecycleBoxLayout
        from kivy.uix.recycleview import RecycleView
        from widgets import ResultRow

        Factory.register("ResultRow", cls=ResultRow)
        rv = RecycleView(
            size_hint=(1, 1),
            bar_width=dp(5),
            bar_color=t.hexc(t.RED, 0.55),
            bar_inactive_color=t.hexc(t.LINE_STRONG),
            scroll_type=["bars", "content"],
            effect_cls="ScrollEffect",
        )
        layout = RecycleBoxLayout(
            default_size=(None, dp(t.ROW_H)),
            default_size_hint=(1, None),
            size_hint_y=None,
            orientation="vertical",
            spacing=0,
        )
        layout.bind(minimum_height=layout.setter("height"))
        rv.add_widget(layout)
        rv.viewclass = "ResultRow"
        return rv

    def focus_search(self) -> None:
        self.search.text_input.focus = True

    def apply_query(self, text: str) -> None:
        self.search.text_input.text = text
        self.apply_filter()

    def clear_search(self) -> None:
        self.search.text_input.text = ""
        self.class_filter = ""
        self._sync_chips()
        self.apply_filter()
        self.focus_search()

    def _on_query_changed(self, *_args) -> None:
        if self._search_event:
            self._search_event.cancel()
        self._search_event = Clock.schedule_once(self.apply_filter, 0.16)

    def _toggle_sort(self) -> None:
        self.descending = not self.descending
        self.sort_button.text = "ID ↓" if self.descending else "ID ↑"
        self.apply_filter()

    def set_section(self, section: Section, entries: list[Entry]) -> None:
        self.entries = entries
        self.entry_map = {entry.uid: entry for entry in entries}
        self.section_title.text = section.name.upper()
        self.kicker.text = f"ADATBÁZIS // {section.code} // {len(entries):,} REKORD".replace(",", " ")
        self.total_label.text = f"{len(entries):,} BEJEGYZÉS".replace(",", " ")
        self.class_filter = ""
        self.search.text_input.text = ""
        self._build_chips()
        self.apply_filter()

    def _build_chips(self) -> None:
        counts = Counter(entry.object_class for entry in self.entries)
        self._chip_specs = [("MIND", len(self.entries), t.INK)] + [
            (name, count, t.class_color(name)) for name, count in counts.most_common(10)
        ]
        self._sync_chips()

    def _sync_chips(self) -> None:
        self.chips_box.clear_widgets()
        chips = []
        for name, count, color in getattr(self, "_chip_specs", []):
            active = (name == "MIND" and not self.class_filter) or (name == self.class_filter)
            chip = ClassChip(label=name, count=count, chip_color=color, active=active)
            chip.bind(on_release=lambda _chip, value=name: self._set_class_filter("" if value == "MIND" else value))
            self.chips_box.add_widget(chip)
            chips.append(chip)
        self.chips_box.width = sum(chip.width + dp(6) for chip in chips)

    def _set_class_filter(self, value: str) -> None:
        self.class_filter = value
        self._sync_chips()
        self.apply_filter()

    def apply_filter(self, *_args) -> None:
        self._search_event = None
        started = time.perf_counter()
        query = self.search.text.strip().lower()
        tokens = [token for token in query.split() if token]
        rows: list[dict] = []
        for entry in self.entries:
            if self.class_filter and entry.object_class.upper() != self.class_filter.upper():
                continue
            matched = True
            for token in tokens:
                if token.startswith("class:") or token.startswith("osztaly:"):
                    wanted = token.split(":", 1)[1]
                    if not entry.object_class.lower().startswith(wanted):
                        matched = False
                        break
                elif token.startswith("series:") or token.startswith("szeria:"):
                    wanted = token.split(":", 1)[1]
                    if wanted.lower() not in entry.series.lower():
                        matched = False
                        break
                elif token.startswith("id:"):
                    wanted = token.split(":", 1)[1]
                    if wanted.lower() not in entry.code.lower():
                        matched = False
                        break
                elif token not in entry.search_text:
                    matched = False
                    break
            if not matched:
                continue
            rows.append(
                {
                    "entry_uid": entry.uid,
                    "code": entry.code,
                    "title": entry.title,
                    "class_label": entry.object_class,
                    "class_color": t.class_color(entry.object_class),
                    "series": entry.series,
                }
            )
        if self.descending:
            rows.reverse()
        self._last_elapsed = (time.perf_counter() - started) * 1000
        self.rv.data = rows
        self._filter_events = len(rows)
        self.empty.text = "NINCS TALÁLAT\n\nA lekérdezés nem adott vissza egyetlen dossziét sem.\nPróbáld törölni a szűrőket, vagy más kulcsszót használni."
        self.empty.opacity = 1 if not rows else 0
        self.result_label.text = f"MEGJELENÍTVE: {len(rows):,} / {len(self.entries):,}".replace(",", " ")
        self.timing_label.text = f"LEKÉRDEZÉS {self._last_elapsed:.1f} ms  ·  RENDEZÉS {'ID ↓' if self.descending else 'ID ↑'}"
        self.progress.value = (len(rows) / len(self.entries)) if self.entries else 0.0
        if rows:
            self.rv.scroll_y = 1.0


# --------------------------------------------------------------------------- #
# Dosszié
# --------------------------------------------------------------------------- #


class DossierScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(name="dossier", **kwargs)
        self.entry: Entry | None = None
        self.root = BoxLayout(orientation="vertical", spacing=dp(7))
        self.add_widget(self.root)

        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(6))
        self.back_button = TechButton(text="‹  ARCHÍVUM", variant="outline", width=dp(104), height=dp(30))
        self.back_button.pos_hint = {"center_y": 0.5}
        self.back_button.bind(on_release=lambda _b: App.get_running_app().go_archive())
        self.crumb = make_label("ADATBÁZIS / SCP / —", size=7.2, color=t.FAINT, bold=True)
        self.lang_button = TechButton(text="NYELV: HU", variant="quiet", width=dp(92), height=dp(30))
        self.lang_button.pos_hint = {"center_y": 0.5}
        self.lang_button.bind(on_release=lambda _b: App.get_running_app().toggle_language())
        self.redact_button = TechButton(text="REDAKCIÓ: KI", variant="quiet", width=dp(116), height=dp(30))
        self.redact_button.pos_hint = {"center_y": 0.5}
        self.redact_button.bind(on_release=lambda _b: App.get_running_app().toggle_redaction())
        self.copy_button = TechButton(text="MÁSOLÁS", variant="quiet", width=dp(76), height=dp(30))
        self.copy_button.pos_hint = {"center_y": 0.5}
        self.copy_button.bind(on_release=lambda _b: App.get_running_app().copy_current())
        self.inventory_button = TechButton(text="INVENTORY+", variant="outline", width=dp(94), height=dp(30))
        self.inventory_button.pos_hint = {"center_y": 0.5}
        self.inventory_button.bind(on_release=lambda _b: App.get_running_app().add_current_to_inventory())
        self.html_button = TechButton(text="HTML", variant="quiet", width=dp(58), height=dp(30))
        self.html_button.pos_hint = {"center_y": 0.5}
        self.html_button.bind(on_release=lambda _b: App.get_running_app().open_html_current())
        top.add_widget(self.back_button)
        top.add_widget(self.crumb)
        top.add_widget(Widget(size_hint_x=1))
        top.add_widget(self.lang_button)
        top.add_widget(self.redact_button)
        top.add_widget(self.inventory_button)
        top.add_widget(self.copy_button)
        top.add_widget(self.html_button)
        self.root.add_widget(top)

        self.scroll = ScrollView(
            size_hint=(1, 1),
            bar_width=dp(6),
            bar_color=t.hexc(t.RED, 0.5),
            bar_inactive_color=t.hexc(t.LINE_STRONG),
            scroll_type=["bars", "content"],
        )
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(9), padding=(0, 0, dp(10), dp(12)))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        self.scroll.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.content),
            scroll_y=lambda *_args: refresh_hover_tree(self.content),
        )
        self.root.add_widget(self.scroll)

    def load(self, entry: Entry) -> None:
        self.entry = entry
        self._rebuild()

    def refresh_state(self) -> None:
        app = App.get_running_app()
        if app:
            self.lang_button.text = f"NYELV: {app.language}"
            self.redact_button.text = "REDAKCIÓ: BE" if app.redaction else "REDAKCIÓ: KI"
        if self.entry:
            self._rebuild()

    def _rebuild(self) -> None:
        app = App.get_running_app()
        lang = app.language if app else "HU"
        entry = self.entry
        if not entry:
            return
        self.crumb.text = f"ADATBÁZIS / {SECTION_BY_KEY[entry.section_key].code} / {entry.code}"
        self.content.clear_widgets()
        header = DocHeader(entry, lang)
        self.content.add_widget(header)
        meta = list(entry.meta)
        if app and app.redaction:
            redacted = {
                "Telephely": "██████ / ██",
                "Engedély": "█. SZINT",
                "Ellenőrzőösszeg": "████ ████ ████ ████",
                "Frissítve": "████-██-██",
                "Kockázat": "█ / █",
            }
            meta = [(label, redacted.get(label, value)) for label, value in meta]
        self.content.add_widget(MetaGrid(meta))
        intro = TechPanel(size_hint_y=None, padding=(dp(18), dp(15)), spacing=dp(7), accent_color=t.hexc(t.RED))
        intro.add_widget(_panel_header("00", "DOKUMENTÁCIÓ / BEVEZETŐ"))
        intro.add_widget(
            AutoLabel(
                text=entry.intro(lang) or entry.summary,
                font_name=t.FONT_SERIF,
                font_size=sp(14.8),
                color=t.hexc(t.INK),
                line_height=1.55,
            )
        )
        intro.bind(minimum_height=intro.setter("height"))
        intro.height = intro.minimum_height
        self.content.add_widget(intro)
        if entry.quote:
            self.content.add_widget(QuotePanel(entry.quote))
        for index, section in enumerate(entry.sections(lang), start=1):
            self.content.add_widget(SectionPanel(index, section, lang))
        self.content.add_widget(RelatedPanel(entry))
        self.content.add_widget(DocSideData(entry, lang, redacted=bool(app and app.redaction)))
        self.content.add_widget(DocEndBar(entry))
        Clock.schedule_once(lambda _dt: setattr(self.scroll, "scroll_y", 1.0), 0)


# --------------------------------------------------------------------------- #
# Oldalsávok
# --------------------------------------------------------------------------- #


class MetricBlock(BoxLayout):
    def __init__(self, caption: str, value: str, ratio: float, color: str, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(31))
        kwargs.setdefault("spacing", dp(3))
        super().__init__(**kwargs)
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(13), spacing=dp(4))
        row.add_widget(make_label(caption, size=7.0, color=t.FAINT, bold=True, size_hint_x=1, height=dp(13)))
        row.add_widget(make_label(value, size=7.0, color=color, bold=True, halign="right", size_hint_x=None, height=dp(13)))
        self.add_widget(row)
        self.add_widget(SegmentGauge(value=ratio, segments=24, height=dp(9), color=t.hexc(color)))


class ActiveDocPanel(TechPanel):
    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(78))
        kwargs.setdefault("padding", (dp(12), dp(8)))
        kwargs.setdefault("spacing", dp(2))
        super().__init__(**kwargs)
        self.add_widget(make_label("AKTÍV DOSSZIÉ", size=7.0, color=t.FAINT, bold=True))
        self.code_label = make_label("—", size=10.5, color=t.RED_BRIGHT, bold=True)
        self.title_label = make_label("Nincs megnyitott dokumentum.", size=7.8, color=t.MUTED, shorten=True)
        self.add_widget(self.code_label)
        self.add_widget(self.title_label)

    def set_entry(self, entry: Entry | None) -> None:
        if entry:
            self.code_label.text = entry.code
            self.title_label.text = entry.title
        else:
            self.code_label.text = "—"
            self.title_label.text = "Nincs megnyitott dokumentum."


class RightRail(BoxLayout):
    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_x", None)
        kwargs.setdefault("width", dp(t.RIGHT_W))
        kwargs.setdefault("spacing", dp(9))
        super().__init__(**kwargs)

        status = TechPanel(size_hint_y=None, height=dp(232), padding=(dp(12), dp(10)), spacing=dp(6))
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(18), spacing=dp(6))
        head.add_widget(make_label("MEGFIGYELŐ", size=8, color=t.INK, bold=True, size_hint_x=1))
        dot = StatusDot(size=(dp(8), dp(8)))
        head.add_widget(dot)
        head.add_widget(make_label("ÉLŐ", size=7.2, color=t.GREEN, bold=True))
        status.add_widget(head)
        status.add_widget(MetricBlock("FENYEGETÉS", "MÉRSÉKELT", 0.62, t.RED_BRIGHT))
        status.add_widget(MetricBlock("TÁROLÁSI INTEGRITÁS", "99.982%", 0.998, t.GREEN))
        status.add_widget(MetricBlock("MEMETIKUS TERHELÉS", "41.2%", 0.412, t.AMBER))
        status.add_widget(Oscilloscope(height=dp(54), signature=[0.4, 0.7, 0.5, 0.8, 0.55, 0.35, 0.7, 0.45]))
        status.add_widget(
            make_label("CSATORNA 07  ·  41.4036°N 2.1744°E  ·  AES-256", size=6.4, color=t.FAINT)
        )
        self.add_widget(status)

        radar_panel = TechPanel(size_hint_y=None, height=dp(260), padding=(dp(10), dp(8)), spacing=dp(3))
        radar_head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(16), spacing=dp(4))
        radar_head.add_widget(make_label("SZEKTORRADAR", size=7.2, color=t.MUTED, bold=True, size_hint_x=1))
        radar_head.add_widget(make_label("0.8s", size=6.4, color=t.FAINT))
        radar_panel.add_widget(radar_head)
        radar = Radar(size=(dp(206), dp(206)), size_hint=(None, None))
        radar.pos_hint = {"center_x": 0.5}
        radar_panel.add_widget(radar)
        radar_panel.add_widget(make_label("13 KONTAKT  /  SZEKTOR 04–11", size=6.4, color=t.FAINT, halign="center"))
        self.add_widget(radar_panel)

        self.active = ActiveDocPanel()
        self.add_widget(self.active)

        log_panel = TechPanel(size_hint_y=1, padding=(dp(10), dp(8)), spacing=dp(3))
        log_head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(16), spacing=dp(4))
        log_head.add_widget(make_label("RENDSZERNAPLÓ", size=7.2, color=t.MUTED, bold=True, size_hint_x=1))
        log_head.add_widget(make_label("LIVE", size=6.4, color=t.GREEN, bold=True))
        log_panel.add_widget(log_head)
        self.log_scroll = ScrollView(
            size_hint=(1, 1),
            bar_width=dp(2),
            bar_color=t.hexc(t.RED, 0.5),
            bar_inactive_color=t.hexc(t.LINE),
            scroll_type=["bars", "content"],
        )
        self.feed = LogFeed(size_hint_y=None)
        self.feed.bind(minimum_height=self.feed.setter("height"))
        self.log_scroll.add_widget(self.feed)
        log_panel.add_widget(self.log_scroll)
        self.add_widget(log_panel)

        quick = TechPanel(size_hint_y=None, height=dp(68), padding=(dp(10), dp(7)), spacing=dp(4))
        quick.add_widget(make_label("MŰVELETI PARANCSOK", size=6.8, color=t.FAINT, bold=True))
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(27), spacing=dp(5))
        random_button = TechButton(text="VÉLETLEN", variant="primary", width=dp(122), height=dp(27))
        random_button.bind(on_release=lambda _b: App.get_running_app().random_entry())
        next_button = TechButton(text="KÖVETKEZŐ", variant="outline", width=dp(122), height=dp(27))
        next_button.bind(on_release=lambda _b: App.get_running_app().next_entry())
        row.add_widget(random_button)
        row.add_widget(next_button)
        quick.add_widget(row)
        self.add_widget(quick)

    def set_entry(self, entry: Entry | None) -> None:
        self.active.set_entry(entry)

    def log(self, message: str, tone: str = "info") -> None:
        self.feed.add(message, tone)
        Clock.schedule_once(lambda _dt: setattr(self.log_scroll, "scroll_y", 0), 0)


class LeftRail(TechPanel):
    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_x", None)
        kwargs.setdefault("width", dp(t.LEFT_W))
        kwargs.setdefault("height", 1)
        kwargs.setdefault("padding", (dp(10), dp(10)))
        kwargs.setdefault("spacing", dp(7))
        super().__init__(**kwargs)
        self.section_buttons: dict[str, SectionButton] = {}

        brand_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(38), spacing=dp(8))
        brand_row.add_widget(ScpLogo(size=(dp(28), dp(28))))
        text_col = BoxLayout(orientation="vertical", spacing=0)
        text_col.add_widget(make_label("SCP", size=20, color=t.INK, bold=True, height=dp(24)))
        text_col.add_widget(make_label("ENTITÁS//TERMINÁL", size=6.6, color=t.RED_BRIGHT, bold=True))
        brand_row.add_widget(text_col)
        self.add_widget(brand_row)
        self.add_widget(Divider(color=t.hexc(t.LINE_STRONG), height=dp(1)))

        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(17), spacing=dp(4))
        header.add_widget(make_label("SZAKTÁR", size=7.3, color=t.FAINT, bold=True, size_hint_x=1))
        header.add_widget(make_label(f"{TOTAL_RECORDS:,}".replace(",", " "), size=7.0, color=t.GOLD, bold=True))
        self.add_widget(header)

        self.section_scroll = ScrollView(
            size_hint=(1, 1),
            bar_width=dp(3),
            bar_color=t.hexc(t.RED, 0.5),
            bar_inactive_color=t.hexc(t.LINE),
            scroll_type=["bars", "content"],
        )
        list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=0)
        list_box.bind(minimum_height=list_box.setter("height"))
        current_group = None
        for section in SECTIONS:
            if section.group != current_group:
                current_group = section.group
                group_label = make_label(
                    current_group,
                    size=6.5,
                    color=t.RED_BRIGHT if current_group == "MAG" else t.FAINT,
                    bold=True,
                    size_hint_y=None,
                    height=dp(20),
                )
                list_box.add_widget(group_label)
            button = SectionButton(
                section_key=section.key,
                code=section.code,
                name=section.name,
                count=section.count,
            )
            button.bind(on_release=lambda _b, key=section.key: App.get_running_app().select_section(key))
            self.section_buttons[section.key] = button
            list_box.add_widget(button)
        self.section_scroll.add_widget(list_box)
        self.section_scroll.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.section_scroll),
            scroll_y=lambda *_args: refresh_hover_tree(self.section_scroll),
        )
        self.add_widget(self.section_scroll)
        self.add_widget(Divider(color=t.hexc(t.LINE), height=dp(1)))

        access = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(94), spacing=dp(3))
        access_head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(16), spacing=dp(4))
        access_head.add_widget(make_label("HOZZÁFÉRÉSI SZINT", size=6.8, color=t.FAINT, bold=True, size_hint_x=1))
        access_head.add_widget(make_label("O5-LINK", size=6.6, color=t.RED_BRIGHT, bold=True, size_hint_x=None, width=dp(48), halign="right"))
        access.add_widget(access_head)
        level_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(29), spacing=dp(6))
        level_row.add_widget(make_label("04", size=25, color=t.RED_BRIGHT, bold=True, width=dp(42), size_hint_x=None))
        level_col = BoxLayout(orientation="vertical", spacing=0)
        level_col.add_widget(make_label("MEGADVA", size=6.5, color=t.FAINT, bold=True))
        level_col.add_widget(make_label("O-7741 / M. HÍRNÖK", size=6.8, color=t.INK_SOFT))
        level_row.add_widget(level_col)
        access.add_widget(level_row)
        access.add_widget(SegmentGauge(value=0.8, segments=18, height=dp(5), color=t.hexc(t.RED)))
        for text, color in (
            ("MEMETIKUS SZŰRŐ · BE", t.GREEN),
            ("MENTÁLIS KARANTÉN · NINCS", t.FAINT),
        ):
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(13), spacing=dp(4))
            row.add_widget(make_label(text, size=6.2, color=color, size_hint_x=1, shorten=True, height=dp(13)))
            row.add_widget(make_label("OK", size=6.2, color=color, bold=True, size_hint_x=None, width=dp(18), halign="right"))
            access.add_widget(row)
        self.add_widget(access)

    def set_active(self, key: str) -> None:
        for section_key, button in self.section_buttons.items():
            button.active = section_key == key


# --------------------------------------------------------------------------- #
# Rendszerdiagnosztika
# --------------------------------------------------------------------------- #


class StatCard(TechPanel):
    def __init__(self, caption: str, value: str, note: str, color: str, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(90))
        kwargs.setdefault("padding", (dp(12), dp(9)))
        kwargs.setdefault("spacing", dp(2))
        super().__init__(**kwargs)
        self.add_widget(make_label(caption, size=6.9, color=t.FAINT, bold=True))
        self.add_widget(make_label(value, size=22, color=color, bold=True, font=t.FONT_DISPLAY, height=dp(28)))
        self.add_widget(make_label(note, size=6.6, color=t.MUTED))


class HBar(Widget):
    def __init__(self, ratio: float, color: str, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(5))
        super().__init__(**kwargs)
        self.ratio = max(0.02, min(1.0, ratio))
        with self.canvas:
            self._base = Color(*t.hexc(t.LINE, 0.8))
            self._base_rect = Rectangle(pos=self.pos, size=self.size)
            self._fill = Color(*t.hexc(color))
            self._fill_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self._base_rect.pos = self.pos
        self._base_rect.size = self.size
        self._fill_rect.pos = self.pos
        self._fill_rect.size = (self.width * self.ratio, self.height)


class SystemScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(name="system", **kwargs)
        root = BoxLayout(orientation="vertical", spacing=dp(9))
        self.add_widget(root)
        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(58), spacing=dp(8))
        titles = BoxLayout(orientation="vertical", spacing=0)
        titles.add_widget(make_label("BELSŐ RENDSZER // DIAGNOSZTIKA", size=7.2, color=t.RED_BRIGHT, bold=True))
        titles.add_widget(
            Label(
                text="MEGFIGYELŐ ÁLLOMÁS",
                font_name=t.FONT_DISPLAY,
                font_size=sp(27),
                color=t.hexc(t.INK),
                halign="left",
                valign="middle",
                size_hint_y=None,
                height=dp(31),
            )
        )
        top.add_widget(titles)
        top.add_widget(Widget(size_hint_x=1))
        self.diag_button = TechButton(text="DIAGNOSZTIKA", variant="primary", width=dp(116), height=dp(30))
        self.diag_button.bind(on_release=lambda _b: self._run_diagnostics())
        top.add_widget(self.diag_button)
        root.add_widget(top)

        stats = GridLayout(cols=4, size_hint_y=None, height=dp(90), spacing=dp(8))
        stats.add_widget(StatCard("AKTÍV BEJEGYZÉS", f"{TOTAL_RECORDS:,}".replace(",", " "), "MINDEN SZEKCIÓ", t.INK))
        stats.add_widget(StatCard("TÁROLÁSI INTEGRITÁS", "99.982%", "ELŐZŐ NAP: 99.979%", t.GREEN))
        stats.add_widget(StatCard("NYITOTT INCIDENS", "03", "FIGYELMEZTETÉSI SZINT: 2", t.RED_BRIGHT))
        stats.add_widget(StatCard("AKTÍV OPERÁTOR", "12", "O5-LINK CSATORNA", t.GOLD))
        root.add_widget(stats)

        middle = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(268), spacing=dp(9))
        scope_panel = TechPanel(padding=(dp(12), dp(10)), spacing=dp(7))
        scope_head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(17), spacing=dp(4))
        scope_head.add_widget(make_label("ANOMÁLIA-FREKVENCIA", size=7.4, color=t.MUTED, bold=True, size_hint_x=1))
        scope_head.add_widget(make_label("ÉLŐ / 24 FPS", size=6.6, color=t.GREEN, bold=True))
        scope_panel.add_widget(scope_head)
        scope_panel.add_widget(Oscilloscope(height=dp(110), signature=[0.4, 0.75, 0.55, 0.8, 0.4, 0.7, 0.3, 0.62]))
        metrics = GridLayout(cols=3, size_hint_y=None, height=dp(50), spacing=dp(8))
        for caption, value, ratio, color in (
            ("JEL/ZAJ", "38.4 dB", 0.72, t.GREEN),
            ("SZINKRON", "0.004 ms", 0.91, t.GREEN),
            ("DEKOHERENCIA", "12.6%", 0.126, t.AMBER),
        ):
            metrics.add_widget(MetricBlock(caption, value, ratio, color, height=dp(44)))
        scope_panel.add_widget(metrics)
        scope_panel.add_widget(
            make_label(
                "A 0x4F típusú memetikus interferencia a 3. szektorból érkezik. A jel periodikus, nem adaptív.",
                size=7.6,
                color=t.FAINT,
            )
        )
        scope_panel.add_widget(Widget(size_hint_y=1))
        middle.add_widget(scope_panel)

        radar_panel = TechPanel(size_hint_x=None, width=dp(290), padding=(dp(10), dp(8)), spacing=dp(3))
        radar_head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(16), spacing=dp(4))
        radar_head.add_widget(make_label("SZEKTORRADAR / NAGY", size=7.2, color=t.MUTED, bold=True, size_hint_x=1))
        radar_head.add_widget(make_label("0.8s", size=6.4, color=t.FAINT))
        radar_panel.add_widget(radar_head)
        radar = Radar(size=(dp(230), dp(230)), size_hint=(None, None))
        radar.pos_hint = {"center_x": 0.5}
        radar_panel.add_widget(radar)
        radar_panel.add_widget(make_label("KONTAKT: 13  ·  ISMERETLEN: 02", size=6.4, color=t.FAINT, halign="center"))
        middle.add_widget(radar_panel)
        root.add_widget(middle)

        bottom = BoxLayout(orientation="horizontal", size_hint_y=1, spacing=dp(9))
        sectors = TechPanel(padding=(dp(12), dp(9)), spacing=dp(4))
        sectors.add_widget(_panel_header("▦", "SZEKTOR-KIHASZNÁLTSÁG"))
        max_count = max(section.count for section in SECTIONS)
        for section in SECTIONS[:9]:
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(20), spacing=dp(6))
            row.add_widget(make_label(section.code, size=7.0, color=t.RED_BRIGHT, bold=True, width=dp(52), size_hint_x=None))
            row.add_widget(make_label(section.name, size=7.4, color=t.INK_SOFT, size_hint_x=1))
            row.add_widget(
                make_label(f"{section.count:,}".replace(",", " "), size=7.0, color=t.FAINT, halign="right", width=dp(54), size_hint_x=None)
            )
            bar = HBar(section.count / max_count, t.class_color("SAFE" if section.group == "MAG" else "EUCLID"))
            row.add_widget(bar)
            sectors.add_widget(row)
        sectors.add_widget(make_label("A sávok a helyi JSON-archívum rekordszámát jelzik, nem valós idejű terhelést.", size=6.4, color=t.FAINT))
        sectors.add_widget(Widget(size_hint_y=1))
        bottom.add_widget(sectors)

        logs = TechPanel(size_hint_x=None, width=dp(332), padding=(dp(10), dp(9)), spacing=dp(4))
        logs.add_widget(_panel_header("≋", "RENDSZERNAPLÓ", color=t.GREEN))
        self.feed = LogFeed(size_hint_y=None)
        self.feed.bind(minimum_height=self.feed.setter("height"))
        log_scroll = ScrollView(size_hint=(1, 1), bar_width=dp(2), bar_color=t.hexc(t.RED, 0.4))
        log_scroll.add_widget(self.feed)
        logs.add_widget(log_scroll)
        self.log_scroll = log_scroll
        bottom.add_widget(logs)
        root.add_widget(bottom)

        self._seed_logs()

    def _seed_logs(self) -> None:
        for message, tone in (
            ("Operátor bejelentkezve: O-7741 / 4. szint", "ok"),
            ("Főarchívum index betöltve: 3 000 dosszié", "info"),
            ("SZEKTOR-04 memetikus szűrő kalibrálva", "info"),
            ("FIGYELEM: ismeretlen glyph-mintázat a 07-es csatornán", "warn"),
            ("Automatikus biztonsági mentés kész (04:12)", "ok"),
        ):
            self.feed.add(message, tone)

    def _run_diagnostics(self) -> None:
        app = App.get_running_app()
        messages = [
            ("Diagnosztika indítva", "info"),
            ("Tárolási integritás: 99.982% — megfelelő", "ok"),
            ("Memetikus szűrő: 41.2% terhelés — stabil", "ok"),
            ("Anomália-aláírás újraszámolva: 3000/3000", "info"),
            (f"Jelentés kész: {datetime.now().strftime('%H:%M:%S')}", "ok"),
        ]
        for message, tone in messages:
            self.feed.add(message, tone)
            if app:
                app.log(message, tone)
        self.log_scroll.scroll_y = 0
        if app:
            app.toast("DIAGNOSZTIKA LEFUTOTT — MINDEN RENDSZER STABIL", "ok")
