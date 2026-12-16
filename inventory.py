"""Nagy inventory és szettkezelő képernyő a Kivy terminálhoz.

A katalógusból bármelyik szekció bármelyik bejegyzése betehető az
inventoryba. A saját szettek névvel menthetők és visszatölthetők; az
előre beállított szettek opcionális kiindulópontként szolgálnak.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from kivy.app import App
from kivy.clock import Clock
from kivy.factory import Factory
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.properties import ColorProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import theme as t
from data import SECTIONS, SECTION_BY_KEY, Entry
from widgets import (
    ClipBox,
    HoverMixin,
    SearchInput,
    SegmentGauge,
    TechButton,
    TechPanel,
    make_label,
    refresh_hover_tree,
)

APP_DIR = Path(__file__).resolve().parent
DEFAULT_INVENTORY_FILE = APP_DIR / "inventory_sets.json"
CAPACITY = 256

PRESET_SETS: list[dict[str, Any]] = [
    {
        "name": "Kezdő relikviák",
        "description": "Nyolc alap SCP-RELIC-relikvia, köztük egy dupla példánnyal.",
        "items": [
            {"section": "RELIC", "code": "SCP-RELIC-001", "count": 2},
            {"section": "RELIC", "code": "SCP-RELIC-011", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-023", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-041", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-067", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-085", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-100", "count": 1},
        ],
    },
    {
        "name": "Műholdas PC-szett",
        "description": "Tizenkét műholdas és keringési hálózati SCP-PC-dosszié.",
        "items": [
            {"section": "PC", "code": code, "count": 1}
            for code in (
                "SCP-PC-401", "SCP-PC-402", "SCP-PC-411", "SCP-PC-421",
                "SCP-PC-431", "SCP-PC-441", "SCP-PC-451", "SCP-PC-461",
                "SCP-PC-471", "SCP-PC-481", "SCP-PC-491", "SCP-PC-500",
            )
        ],
    },
    {
        "name": "IT-túlélő csomag",
        "description": "Jótékony tárgyak, alap relikviák és egy műholdas PC-dosszié.",
        "items": [
            {"section": "ITEM", "code": "SCP-ITEM-001", "count": 1},
            {"section": "ITEM", "code": "SCP-ITEM-002", "count": 1},
            {"section": "ITEM", "code": "SCP-ITEM-005", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-001", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-041", "count": 1},
            {"section": "PC", "code": "SCP-PC-401", "count": 1},
        ],
    },
    {
        "name": "Nagy kevert szett",
        "description": "Vegyes válogatás a fő archívumból és több külön szekcióból.",
        "items": [
            {"section": "SCP", "code": "SCP-001", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-002", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-041", "count": 1},
            {"section": "RELIC", "code": "SCP-RELIC-100", "count": 1},
            {"section": "PC", "code": "SCP-PC-401", "count": 1},
            {"section": "PC", "code": "SCP-PC-500", "count": 1},
            {"section": "ITEM", "code": "SCP-ITEM-001", "count": 1},
            {"section": "JP", "code": "SCP-JP-001", "count": 1},
            {"section": "GHOUL", "code": "SCP-GHOUL-001", "count": 1},
            {"section": "SINS", "code": "SCP-SINS-001", "count": 1},
            {"section": "SHADOW", "code": "SCP-SHADOW-001", "count": 1},
            {"section": "JJK", "code": "SCP-JJK-001", "count": 1},
            {"section": "GU", "code": "SCP-GU-001", "count": 1},
        ],
    },
]


def _clean_refs(raw: Any) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return refs
    for item in raw:
        if not isinstance(item, dict):
            continue
        section = str(item.get("section", "")).strip().upper()
        code = str(item.get("code", "")).strip()
        if not section or not code:
            continue
        try:
            count = int(item.get("count", 1))
        except (TypeError, ValueError):
            count = 1
        if count <= 0:
            continue
        refs.append({"section": section, "code": code, "count": min(count, CAPACITY)})
    return refs


class InventoryStore:
    """Az inventory és a saját szettek JSON-tárolója."""

    def __init__(self, path: Path | None = None):
        env = os.environ.get("SCP_INVENTORY_FILE")
        if path is None:
            path = Path(env).expanduser() if env else DEFAULT_INVENTORY_FILE
        self.path = Path(path).expanduser()
        self.inventory: list[dict[str, Any]] = []
        self.sets: dict[str, dict[str, Any]] = {}
        self.error = ""
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            self.error = str(exc)
            return
        if not isinstance(payload, dict):
            return
        self.inventory = _clean_refs(payload.get("inventory"))
        raw_sets = payload.get("sets")
        if isinstance(raw_sets, dict):
            for name, value in raw_sets.items():
                if not isinstance(name, str) or not name.strip() or not isinstance(value, dict):
                    continue
                self.sets[name.strip()] = {
                    "items": _clean_refs(value.get("items")),
                    "updated": str(value.get("updated", "")),
                }

    def save(self) -> bool:
        payload = {
            "version": 1,
            "inventory": self.inventory,
            "sets": self.sets,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            return True
        except OSError as exc:
            self.error = str(exc)
            return False


class InventoryCatalogRow(HoverMixin, ButtonBehavior, BoxLayout):
    """Kattintható katalógussor: egy bejegyzés hozzáadása az inventoryhoz."""

    class_color = ColorProperty(t.hexc(t.MUTED))

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(40))
        kwargs.setdefault("padding", (dp(10), 0, dp(10), 0))
        kwargs.setdefault("spacing", dp(6))
        super().__init__(orientation="horizontal", **kwargs)
        self._code = make_label("SCP-000", size=8.8, color=t.INK, bold=True, width=dp(102), size_hint_x=None, shorten=True)
        self._title = make_label("", size=10.3, color=t.INK_SOFT, font=t.FONT_SANS, size_hint_x=1, shorten=True)
        self._class = make_label("SAFE", size=7.1, color=t.MUTED, bold=True, width=dp(70), size_hint_x=None, shorten=True)
        self._section = make_label("SCP", size=6.4, color=t.FAINT, bold=True, width=dp(48), size_hint_x=None, halign="right", shorten=True)
        self._plus = make_label("+", size=13, color=t.RED_BRIGHT, bold=True, width=dp(16), size_hint_x=None, halign="center")
        for child in (self._code, self._title, self._class, self._section, self._plus):
            child.pos_hint = {"center_y": 0.5}
            self.add_widget(child)
        self.entry_uid = ""
        self.row_index = 0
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
        self._sep.points = [self.x + dp(8), self.y, self.right - dp(8), self.y]
        self._bar_rect.pos = self.pos
        self._bar_rect.size = (dp(2), self.height)

    def set_data(self, index: int, data: dict[str, Any]) -> None:
        self.entry_uid = data.get("entry_uid", "")
        self.row_index = index
        self._code.text = data.get("code", "")
        self._title.text = data.get("title", "")
        self._class.text = data.get("class_label", "—")
        self._section.text = data.get("section_code", "")
        color = t.hexc(data.get("class_color", t.MUTED))
        self._class.color = color
        self.class_color = color
        self._title.color = t.hexc(t.INK)
        self._sync_style()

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
        if app and self.entry_uid and getattr(app, "inventory", None):
            app.inventory.add_by_uid(self.entry_uid)


def _panel_head(number: str, title: str, *, color: str = t.MUTED) -> BoxLayout:
    row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(20), spacing=dp(7))
    row.add_widget(make_label(number, size=8, color=t.RED_BRIGHT, bold=True, width=dp(18), size_hint_x=None))
    row.add_widget(make_label(title.upper(), size=8.2, color=color, bold=True, size_hint_x=1, shorten=True))
    return row


class InventoryScreen(Screen):
    """Katalógus + nagy inventory + saját és előre beállított szettek."""

    CAPACITY = CAPACITY

    def __init__(self, **kwargs):
        super().__init__(name="inventory", **kwargs)
        self.items: list[dict[str, Any]] = []
        self.custom_sets: dict[str, dict[str, Any]] = {}
        self.active_set_name = ""
        self._store: InventoryStore | None = None
        self._loaded = False
        self._section_chips: dict[str, TechButton] = {}
        self._current_section_key = "RELIC" if "RELIC" in SECTION_BY_KEY else SECTIONS[0].key
        self._catalog_entries: list[Entry] = []
        self._catalog_by_uid: dict[str, Entry] = {}
        self._entry_maps: dict[str, dict[str, Entry]] = {}
        self._search_event = None
        self._filtered_rows: list[dict[str, Any]] = []
        self._visible_limit = 100
        self._build_ui()

    # ------------------------------------------------------------------ #
    # Felépítés
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        self.root = BoxLayout(orientation="vertical", spacing=dp(6))
        self.add_widget(self.root)

        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(58), spacing=dp(12))
        left = BoxLayout(orientation="vertical", spacing=dp(0), size_hint=(1, 1), pos_hint={"center_y": 0.5})
        left.add_widget(make_label("LELTÁR // SZABAD ÖSSZEÁLLÍTÁS", size=7.3, color=t.RED_BRIGHT, bold=True, height=dp(13)))
        title_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(30), spacing=dp(9))
        title_row.add_widget(
            Label(
                text="INVENTORY",
                font_name=t.FONT_DISPLAY,
                font_size=sp(28),
                color=t.hexc(t.INK),
                halign="left",
                valign="middle",
                size_hint_x=None,
                width=dp(190),
            )
        )
        title_row.add_widget(make_label("BÁRMELYIK BEJEGYZÉS BETEHETŐ", size=7.4, color=t.FAINT, bold=True, size_hint_x=1, shorten=True))
        left.add_widget(title_row)
        header.add_widget(left)
        right = BoxLayout(orientation="vertical", spacing=dp(1), size_hint=(None, None), size=(dp(188), dp(40)), pos_hint={"center_y": 0.5})
        self.header_count = make_label("0 / 256 HELY", size=8.4, color=t.GOLD, bold=True, halign="right")
        self.header_storage = make_label("AUTO-MENTÉS AKTÍV", size=6.2, color=t.GREEN, bold=True, halign="right")
        right.add_widget(self.header_count)
        right.add_widget(self.header_storage)
        header.add_widget(right)
        self.root.add_widget(header)

        main_row = BoxLayout(orientation="horizontal", size_hint=(1, 1), spacing=dp(8))
        main_row.add_widget(self._build_catalog_panel())
        main_row.add_widget(self._build_inventory_panel())
        self.root.add_widget(main_row)

        self.root.add_widget(self._build_sets_panel())
        self.root.add_widget(
            make_label(
                "KATTINTS A KATALÓGUS SORÁRA: +1 HOZZÁADÁS   ·   A VÁLTOZÁSOK AUTOMATIKUSAN MENTŐDNEK   ·   CTRL+I INVENTORY",
                size=6.4,
                color=t.FAINT,
                height=dp(15),
                halign="center",
            )
        )

    def _build_catalog_panel(self) -> TechPanel:
        panel = TechPanel(size_hint_x=0.52, padding=(dp(9), dp(8)), spacing=dp(6))
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(20), spacing=dp(6))
        head.add_widget(make_label("01", size=8, color=t.RED_BRIGHT, bold=True, width=dp(18), size_hint_x=None))
        head.add_widget(make_label("KATALÓGUS // BÁRMELYIK BEJEGYZÉS", size=8.2, color=t.MUTED, bold=True, size_hint_x=1, shorten=True))
        self.catalog_meta = make_label("", size=7.0, color=t.GOLD, bold=True, halign="right", width=dp(112), size_hint_x=None, shorten=True)
        head.add_widget(self.catalog_meta)
        panel.add_widget(head)

        chips_scroll = ScrollView(
            size_hint=(1, None),
            height=dp(29),
            do_scroll_x=True,
            do_scroll_y=False,
            bar_width=dp(2),
            bar_color=t.hexc(t.RED, 0.55),
            bar_inactive_color=t.hexc(t.LINE),
            scroll_type=["bars", "content"],
        )
        chips_box = BoxLayout(orientation="horizontal", size_hint=(None, 1), spacing=dp(4))
        chips_box.bind(minimum_width=chips_box.setter("width"))
        for section in SECTIONS:
            button = TechButton(
                text=section.code,
                variant="chip",
                width=dp(max(62, 20 + len(section.code) * 7.2)),
                height=dp(25),
                active=section.key == self._current_section_key,
            )
            button.bind(on_release=lambda _b, key=section.key: self.select_section(key))
            chips_box.add_widget(button)
            self._section_chips[section.key] = button
        chips_scroll.add_widget(chips_box)
        panel.add_widget(chips_scroll)

        search_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(5))
        self.search = SearchInput(size_hint_x=1, hint="KERESÉS — ID, NÉV, LEÍRÁS")
        self.search.height = dp(36)
        self.search.text_input.bind(text=self._on_catalog_query)
        search_row.add_widget(self.search)
        clear_btn = TechButton(text="TÖRLÉS", variant="quiet", width=dp(58), height=dp(36))
        clear_btn.bind(on_release=lambda _b: self._clear_catalog_search())
        search_row.add_widget(clear_btn)
        panel.add_widget(search_row)

        head_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(20), padding=(dp(10), 0), spacing=dp(6))
        for text, width, align in (
            ("KÓD", 102, "left"),
            ("MEGNEVEZÉS", 0, "left"),
            ("OSZTÁLY", 70, "left"),
            ("SZAKTÁR", 48, "right"),
            ("+", 16, "center"),
        ):
            label = make_label(text, size=6.6, color=t.FAINT, bold=True, halign=align)
            if width:
                label.width = dp(width)
                label.size_hint_x = None
            else:
                label.size_hint_x = 1
            label.pos_hint = {"center_y": 0.5}
            head_row.add_widget(label)
        panel.add_widget(head_row)

        self.catalog_scroll = ScrollView(
            size_hint=(1, 1),
            bar_width=dp(5),
            bar_color=t.hexc(t.RED, 0.55),
            bar_inactive_color=t.hexc(t.LINE_STRONG),
            scroll_type=["bars", "content"],
        )
        self.catalog_list = BoxLayout(orientation="vertical", size_hint_y=None, spacing=0)
        self.catalog_list.bind(minimum_height=self.catalog_list.setter("height"))
        self.catalog_scroll.add_widget(self.catalog_list)
        self.catalog_scroll.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.catalog_list),
            scroll_y=lambda *_args: refresh_hover_tree(self.catalog_list),
        )
        panel.add_widget(self.catalog_scroll)

        foot = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(18), spacing=dp(6))
        self.catalog_count_label = make_label("TALÁLAT: 0 / 0", size=6.8, color=t.FAINT, bold=True)
        foot.add_widget(self.catalog_count_label)
        foot.add_widget(Widget(size_hint_x=1))
        foot.add_widget(make_label("KATTINTS A SORRA: +1", size=6.4, color=t.RED_BRIGHT, bold=True, halign="right"))
        panel.add_widget(foot)
        return panel

    def _build_inventory_panel(self) -> TechPanel:
        panel = TechPanel(size_hint_x=0.48, padding=(dp(9), dp(8)), spacing=dp(5), accent_color=t.hexc(t.RED))
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(22), spacing=dp(6))
        head.add_widget(make_label("02", size=8, color=t.RED_BRIGHT, bold=True, width=dp(18), size_hint_x=None))
        head.add_widget(make_label("NAGY INVENTORY", size=8.2, color=t.INK, bold=True, size_hint_x=1, shorten=True))
        self.inv_count_label = make_label("0 / 256", size=7.2, color=t.GOLD, bold=True, halign="right", width=dp(66), size_hint_x=None)
        head.add_widget(self.inv_count_label)
        clear_btn = TechButton(text="KIÜRÍTÉS", variant="quiet", width=dp(64), height=dp(22))
        clear_btn.bind(on_release=lambda _b: self.clear_inventory())
        head.add_widget(clear_btn)
        panel.add_widget(head)
        self.inv_gauge = SegmentGauge(value=0.0, segments=32, height=dp(4), color=t.hexc(t.RED, 0.9))
        panel.add_widget(self.inv_gauge)

        self.inv_scroll = ScrollView(
            size_hint=(1, 1),
            bar_width=dp(4),
            bar_color=t.hexc(t.RED, 0.55),
            bar_inactive_color=t.hexc(t.LINE_STRONG),
            scroll_type=["bars", "content"],
        )
        self.inv_list = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        self.inv_list.bind(minimum_height=self.inv_list.setter("height"))
        self.inv_scroll.add_widget(self.inv_list)
        self.inv_scroll.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.inv_list),
            scroll_y=lambda *_args: refresh_hover_tree(self.inv_list),
        )
        panel.add_widget(self.inv_scroll)

        foot = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(18), spacing=dp(6))
        self.inv_footer_label = make_label("AKTÍV SZETT: — · 0 DB", size=6.6, color=t.FAINT, bold=True, size_hint_x=1, shorten=True)
        foot.add_widget(self.inv_footer_label)
        foot.add_widget(make_label("AUTO-MENTÉS", size=6.2, color=t.GREEN, bold=True, halign="right", width=dp(68), size_hint_x=None))
        panel.add_widget(foot)
        return panel

    def _build_sets_panel(self) -> TechPanel:
        panel = TechPanel(size_hint_y=None, height=dp(208), padding=(dp(9), dp(7)), spacing=dp(5), accent_color=t.hexc(t.GOLD))
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(19), spacing=dp(6))
        head.add_widget(make_label("03", size=8, color=t.RED_BRIGHT, bold=True, width=dp(18), size_hint_x=None))
        head.add_widget(make_label("SZETTEK // SAJÁT ÉS ELŐRE BEÁLLÍTOTT", size=8.2, color=t.MUTED, bold=True, size_hint_x=1, shorten=True))
        head.add_widget(make_label("A SAJÁT SZETTEK ELSŐBBSÉGET ÉLVEZNEK", size=6.3, color=t.GOLD, bold=True, halign="right", width=dp(216), size_hint_x=None, shorten=True))
        panel.add_widget(head)

        save_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(28), spacing=dp(5))
        save_row.add_widget(make_label("SZETT NEVE", size=6.8, color=t.FAINT, bold=True, width=dp(66), size_hint_x=None))
        self.set_name = TextInput(
            text="",
            hint_text="pl. Kedvenc relic szett",
            multiline=False,
            write_tab=False,
            background_normal="",
            background_active="",
            background_color=t.hexc(t.BG_DEEP, 0.92),
            foreground_color=t.hexc(t.INK),
            hint_text_color=t.hexc(t.FAINT),
            cursor_color=t.hexc(t.RED_BRIGHT),
            cursor_width=dp(1.4),
            selection_color=t.hexc(t.RED, 0.3),
            padding=(dp(8), dp(6)),
            font_size=sp(10.2),
            font_name=t.FONT_MONO,
            size_hint_x=1,
            size_hint_y=None,
            height=dp(28),
        )
        self.set_name.bind(on_text_validate=lambda *_args: self.save_custom_set())
        save_row.add_widget(self.set_name)
        save_btn = TechButton(text="SZETT MENTÉSE", variant="primary", width=dp(124), height=dp(28))
        save_btn.bind(on_release=lambda _b: self.save_custom_set())
        save_row.add_widget(save_btn)
        clear_btn = TechButton(text="INVENTORY KIÜRÍTÉSE", variant="quiet", width=dp(146), height=dp(28))
        clear_btn.bind(on_release=lambda _b: self.clear_inventory())
        save_row.add_widget(clear_btn)
        panel.add_widget(save_row)

        sets_scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=True,
            do_scroll_y=False,
            bar_width=dp(3),
            bar_color=t.hexc(t.GOLD, 0.55),
            bar_inactive_color=t.hexc(t.LINE),
            scroll_type=["bars", "content"],
        )
        self.sets_box = BoxLayout(orientation="horizontal", size_hint=(None, 1), spacing=dp(6))
        self.sets_box.bind(minimum_width=self.sets_box.setter("width"))
        sets_scroll.add_widget(self.sets_box)
        sets_scroll.bind(
            scroll_x=lambda *_args: refresh_hover_tree(self.sets_box),
            scroll_y=lambda *_args: refresh_hover_tree(self.sets_box),
        )
        panel.add_widget(sets_scroll)
        return panel

    # ------------------------------------------------------------------ #
    # Betöltés, perzisztencia
    # ------------------------------------------------------------------ #

    def on_open(self) -> None:
        self.ensure_loaded()

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        app = App.get_running_app()
        if app is None:
            return
        self._store = InventoryStore()
        self._loaded = True
        self.items = []
        for ref in self._store.inventory:
            entry = self._resolve_ref(ref)
            if entry is not None:
                self._append_loaded(entry, int(ref.get("count", 1)))
        self.custom_sets = {
            name: value for name, value in self._store.sets.items()
            if isinstance(value, dict)
        }
        self._load_catalog(self._current_section_key)
        self._refresh_inventory()
        self._rebuild_sets()
        if self._store.error:
            self._toast("A MENTETT INVENTORY RÉSZBEN NEM OLVASHATÓ", "warn")

    def _append_loaded(self, entry: Entry, count: int) -> None:
        total = self.total_count()
        if total >= self.CAPACITY:
            return
        add = min(int(count), self.CAPACITY - total)
        for item in self.items:
            if item["entry"].uid == entry.uid:
                item["count"] += add
                return
        self.items.append({"entry": entry, "count": add})

    def _resolve_ref(self, ref: dict[str, Any]) -> Entry | None:
        section_key = str(ref.get("section", "")).strip().upper()
        code = str(ref.get("code", "")).strip().upper()
        if section_key not in SECTION_BY_KEY or not code:
            return None
        app = App.get_running_app()
        if app is None:
            return None
        lookup = self._entry_maps.get(section_key)
        if lookup is None:
            entries = app.store.load(section_key)
            lookup = {entry.code.upper(): entry for entry in entries}
            self._entry_maps[section_key] = lookup
        return lookup.get(code)

    def _serialize_items(self) -> list[dict[str, Any]]:
        return [
            {
                "section": item["entry"].section_key,
                "code": item["entry"].code,
                "count": int(item["count"]),
            }
            for item in self.items
        ]

    def _persist_inventory(self) -> None:
        if self._store is None:
            return
        self._store.inventory = self._serialize_items()
        if not self._store.save():
            self._toast("AZ INVENTORY MENTÉSE NEM SIKERÜLT", "crit")

    def _toast(self, text: str, tone: str = "info") -> None:
        app = App.get_running_app()
        if app is not None:
            app.toast(text, tone)

    def _log(self, message: str, tone: str = "info") -> None:
        app = App.get_running_app()
        if app is not None:
            app.log(message, tone)

    # ------------------------------------------------------------------ #
    # Katalógus
    # ------------------------------------------------------------------ #

    def select_section(self, key: str) -> None:
        if key not in SECTION_BY_KEY:
            return
        self._load_catalog(key)

    def _load_catalog(self, key: str) -> None:
        app = App.get_running_app()
        if app is None or key not in SECTION_BY_KEY:
            return
        self._current_section_key = key
        entries = app.store.load(key)
        self._catalog_entries = entries
        self._catalog_by_uid = {entry.uid: entry for entry in entries}
        self._entry_maps[key] = {entry.code.upper(): entry for entry in entries}
        for section_key, button in self._section_chips.items():
            button.active = section_key == key
        section = SECTION_BY_KEY[key]
        self.catalog_meta.text = f"{section.code} · {len(entries)}"
        self._apply_catalog_filter()

    def _on_catalog_query(self, *_args) -> None:
        if self._search_event:
            self._search_event.cancel()
        self._search_event = Clock.schedule_once(self._apply_catalog_filter, 0.14)

    def _clear_catalog_search(self) -> None:
        self.search.text_input.text = ""
        self._apply_catalog_filter()
        self.search.text_input.focus = True

    def _apply_catalog_filter(self, *_args) -> None:
        self._search_event = None
        if not hasattr(self, "catalog_list"):
            return
        query = self.search.text.strip().lower()
        tokens = [token for token in query.split() if token]
        section = SECTION_BY_KEY.get(self._current_section_key)
        section_code = section.code if section else ""
        rows: list[dict[str, Any]] = []
        for entry in self._catalog_entries:
            if tokens and not all(token in entry.search_text for token in tokens):
                continue
            rows.append(
                {
                    "entry_uid": entry.uid,
                    "code": entry.code,
                    "title": entry.title,
                    "class_label": entry.object_class or "—",
                    "class_color": t.class_color(entry.object_class),
                    "section_code": section_code,
                }
            )
        self._filtered_rows = rows
        self._visible_limit = 100
        self._render_catalog(scroll_to="top")

    def _render_catalog(self, scroll_to: str = "top") -> None:
        self.catalog_list.clear_widgets()
        rows = getattr(self, "_filtered_rows", [])
        visible = rows[: self._visible_limit]
        if not rows:
            empty = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(112), padding=(dp(8), dp(24)), spacing=dp(4))
            empty.add_widget(make_label("NINCS TALÁLAT", size=9.2, color=t.MUTED, bold=True, halign="center", height=dp(20)))
            empty.add_widget(make_label("Próbálj másik nevet vagy szakaszt.", size=7.4, color=t.FAINT, halign="center", height=dp(18)))
            self.catalog_list.add_widget(empty)
        else:
            for index, row_data in enumerate(visible):
                row = InventoryCatalogRow()
                row.set_data(index, row_data)
                self.catalog_list.add_widget(row)
            remaining = len(rows) - len(visible)
            if remaining > 0:
                more_wrap = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), padding=(dp(6), dp(4)), spacing=dp(6))
                more_btn = TechButton(
                    text=f"MUTASS MÉG {min(100, remaining)} TALÁLATOT",
                    variant="outline",
                    width=dp(214),
                    height=dp(26),
                )
                more_btn.bind(on_release=lambda _b: self._show_more_catalog())
                more_wrap.add_widget(Widget(size_hint_x=1))
                more_wrap.add_widget(more_btn)
                more_wrap.add_widget(Widget(size_hint_x=1))
                self.catalog_list.add_widget(more_wrap)
        self.catalog_count_label.text = f"TALÁLAT: {len(rows)} / {len(self._catalog_entries)}"
        def _apply_scroll(_dt):
            self.catalog_scroll.scroll_y = 1.0 if scroll_to == "top" else 0.0
        Clock.schedule_once(_apply_scroll, 0)

    def _show_more_catalog(self) -> None:
        self._visible_limit += 100
        self._render_catalog(scroll_to="bottom")

    def add_by_uid(self, uid: str) -> None:
        entry = self._catalog_by_uid.get(uid)
        if entry is not None:
            self.add_entry(entry)

    # ------------------------------------------------------------------ #
    # Inventory műveletek
    # ------------------------------------------------------------------ #

    def total_count(self) -> int:
        return sum(int(item.get("count", 0)) for item in self.items)

    def add_entry(self, entry: Entry, count: int = 1, announce: bool = True, persist: bool = True) -> bool:
        self.ensure_loaded()
        if entry is None:
            return False
        total = self.total_count()
        if total >= self.CAPACITY:
            self._toast("AZ INVENTORY MEGTELT (256 HELY)", "warn")
            return False
        add = max(1, min(int(count), self.CAPACITY - total))
        for item in self.items:
            if item["entry"].uid == entry.uid:
                item["count"] += add
                break
        else:
            self.items.append({"entry": entry, "count": add})
        self.active_set_name = ""
        if persist:
            self._persist_inventory()
        self._refresh_inventory()
        if announce:
            self._toast(f"+{add} {entry.code} AZ INVENTORYBA", "ok")
            self._log(f"Inventory: +{add} {entry.code} ({entry.title})", "ok")
        return True

    def change_count(self, entry: Entry, delta: int) -> None:
        for index, item in enumerate(self.items):
            if item["entry"].uid != entry.uid:
                continue
            if delta > 0:
                if self.total_count() >= self.CAPACITY:
                    self._toast("AZ INVENTORY MEGTELT (256 HELY)", "warn")
                    return
                item["count"] += delta
            else:
                item["count"] += delta
                if item["count"] <= 0:
                    self.items.pop(index)
            break
        self.active_set_name = ""
        self._persist_inventory()
        self._refresh_inventory()

    def remove_entry(self, entry: Entry) -> None:
        self.items = [item for item in self.items if item["entry"].uid != entry.uid]
        self.active_set_name = ""
        self._persist_inventory()
        self._refresh_inventory()
        self._toast(f"− {entry.code} ELTÁVOLÍTVA", "info")

    def clear_inventory(self) -> None:
        if not self.items:
            return
        self.items = []
        self.active_set_name = ""
        self._persist_inventory()
        self._refresh_inventory()
        self._toast("INVENTORY KIÜRÍTVE", "info")
        self._log("Inventory kiürítve", "info")

    def _build_inventory_row(self, item: dict[str, Any]) -> BoxLayout:
        entry: Entry = item["entry"]
        count: int = int(item["count"])
        section = SECTION_BY_KEY.get(entry.section_key)
        section_code = section.code if section else entry.section_key
        row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(40),
            spacing=dp(4),
            padding=(dp(3), 0, dp(3), 0),
        )
        sec_label = make_label(section_code, size=6.1, color=t.MUTED, bold=True, width=dp(42), size_hint_x=None, shorten=True)
        code_label = make_label(entry.code, size=7.8, color=t.INK, bold=True, width=dp(90), size_hint_x=None, shorten=True)
        title_label = make_label(entry.title, size=9.4, color=t.INK_SOFT, font=t.FONT_SANS, size_hint_x=1, shorten=True)
        count_label = make_label(f"×{count}", size=8.6, color=t.GOLD, bold=True, width=dp(30), size_hint_x=None, halign="center")
        minus_btn = TechButton(text="−", variant="quiet", width=dp(24), height=dp(25))
        plus_btn = TechButton(text="+", variant="outline", width=dp(24), height=dp(25))
        del_btn = TechButton(text="×", variant="danger", width=dp(24), height=dp(25))
        minus_btn.bind(on_release=lambda _b, e=entry: self.change_count(e, -1))
        plus_btn.bind(on_release=lambda _b, e=entry: self.change_count(e, 1))
        del_btn.bind(on_release=lambda _b, e=entry: self.remove_entry(e))
        for child in (sec_label, code_label, title_label, count_label, minus_btn, plus_btn, del_btn):
            child.pos_hint = {"center_y": 0.5}
            if hasattr(child, "size_hint_x") and child.size_hint_x is None:
                child.size_hint_x = None
            row.add_widget(child)
        return row

    def _refresh_inventory(self) -> None:
        total = self.total_count()
        self.inv_count_label.text = f"{total} / {self.CAPACITY}"
        self.header_count.text = f"{total} / {self.CAPACITY} HELY"
        self.inv_gauge.value = (total / self.CAPACITY) if self.CAPACITY else 0.0
        active = self.active_set_name.upper() if self.active_set_name else "—"
        self.inv_footer_label.text = f"AKTÍV SZETT: {active} · {len(self.items)} TÍPUS · {total} DB"
        self.inv_list.clear_widgets()
        if not self.items:
            empty = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(112), padding=(dp(8), dp(22)), spacing=dp(5))
            empty.add_widget(make_label("AZ INVENTORY MÉG ÜRES", size=9.0, color=t.MUTED, bold=True, halign="center", height=dp(20)))
            empty.add_widget(
                make_label(
                    "Válassz szakaszt a katalógusban, keress, majd kattints egy sorra.\nBármelyik szekció bármelyik bejegyzése betehető.",
                    size=7.0,
                    color=t.FAINT,
                    halign="center",
                    height=dp(34),
                )
            )
            self.inv_list.add_widget(empty)
            return
        for item in self.items:
            self.inv_list.add_widget(self._build_inventory_row(item))

    # ------------------------------------------------------------------ #
    # Szettek
    # ------------------------------------------------------------------ #

    def _set_card(self, name: str, description: str, count: int, *, custom: bool, updated: str = "") -> TechPanel:
        accent = t.GREEN if custom else t.GOLD
        card = TechPanel(
            size_hint=(None, None),
            size=(dp(238), dp(128)),
            padding=(dp(8), dp(6)),
            spacing=dp(2),
            accent_color=t.hexc(accent),
        )
        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(14), spacing=dp(4))
        top.add_widget(make_label("SAJÁT SZETT" if custom else "ELŐRE BEÁLLÍTOTT", size=6.1, color=accent, bold=True, size_hint_x=1, shorten=True))
        top.add_widget(make_label(f"{count} DB", size=6.2, color=t.INK_SOFT, bold=True, halign="right", width=dp(44), size_hint_x=None))
        card.add_widget(top)
        card.add_widget(make_label(name, size=9.0, color=t.INK, bold=True, height=dp(20), shorten=True))
        meta_text = f"Frissítve: {updated or '—'}" if custom else description
        card.add_widget(make_label(meta_text, size=6.4, color=t.FAINT, height=dp(24), shorten=True))
        card.add_widget(Widget(size_hint_y=1))
        btn_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(25), spacing=dp(4))
        load_btn = TechButton(
            text="BETÖLTÉS",
            variant="primary" if custom else "outline",
            width=dp(116) if custom else dp(176),
            height=dp(25),
        )
        load_btn.bind(on_release=lambda _b, n=name, c=custom: self.load_set(n, is_custom=c))
        btn_row.add_widget(load_btn)
        if custom:
            del_btn = TechButton(text="TÖRLÉS", variant="danger", width=dp(62), height=dp(25))
            del_btn.bind(on_release=lambda _b, n=name: self.delete_custom_set(n))
            btn_row.add_widget(del_btn)
        card.add_widget(btn_row)
        return card

    def _rebuild_sets(self) -> None:
        self.sets_box.clear_widgets()
        custom_names = sorted(
            self.custom_sets,
            key=lambda name: str(self.custom_sets[name].get("updated", "")),
            reverse=True,
        )
        if not custom_names:
            placeholder = TechPanel(
                size_hint=(None, None),
                size=(dp(238), dp(128)),
                padding=(dp(8), dp(6)),
                spacing=dp(3),
                accent_color=t.hexc(t.GOLD),
            )
            placeholder.add_widget(make_label("SAJÁT SZETT", size=6.1, color=t.GOLD, bold=True))
            placeholder.add_widget(make_label("MÉG NINCS SAJÁT SZETT", size=8.8, color=t.INK, bold=True, height=dp(20), shorten=True))
            placeholder.add_widget(
                make_label(
                    "Állítsd össze az inventoryt, adj nevet neki,\nmajd mentsd el. A saját szettek elsőbbséget élveznek.",
                    size=6.7,
                    color=t.FAINT,
                    height=dp(38),
                )
            )
            self.sets_box.add_widget(placeholder)
        for name in custom_names:
            data = self.custom_sets[name]
            count = sum(int(item.get("count", 1)) for item in data.get("items", []) if isinstance(item, dict))
            self.sets_box.add_widget(
                self._set_card(
                    name,
                    "",
                    count,
                    custom=True,
                    updated=str(data.get("updated", "")),
                )
            )
        for preset in PRESET_SETS:
            count = sum(int(item.get("count", 1)) for item in preset["items"])
            self.sets_box.add_widget(
                self._set_card(
                    preset["name"],
                    preset["description"],
                    count,
                    custom=False,
                )
            )

    def save_custom_set(self) -> None:
        self.ensure_loaded()
        name = " ".join(self.set_name.text.split()).strip()
        if not name:
            self._toast("ELŐBB ADJ NEVET A SZETTNEK", "warn")
            return
        if len(name) > 36:
            name = name[:36].rstrip()
        if not self.items:
            self._toast("AZ INVENTORY ÜRES — NEM MENTHETŐ SZETT", "warn")
            return
        existed = name in self.custom_sets
        self.custom_sets[name] = {
            "items": self._serialize_items(),
            "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        if self._store is not None:
            self._store.inventory = self._serialize_items()
            self._store.sets = self.custom_sets
            if not self._store.save():
                self._toast("A SZETT MENTÉSE NEM SIKERÜLT", "crit")
                return
        self.active_set_name = name
        self.set_name.text = ""
        self._rebuild_sets()
        self._refresh_inventory()
        self._toast(("SZETT FRISSÍTVE: " if existed else "SZETT MENTVE: ") + name.upper(), "ok")
        self._log(f"Inventory szett mentve: {name} ({self.total_count()} db)", "ok")

    def load_set(self, name: str, *, is_custom: bool) -> None:
        self.ensure_loaded()
        data: dict[str, Any] | None = None
        if is_custom:
            data = self.custom_sets.get(name)
        else:
            for preset in PRESET_SETS:
                if preset["name"] == name:
                    data = preset
                    break
        if data is None:
            self._toast("A SZETT NEM TALÁLHATÓ", "warn")
            return
        resolved: list[dict[str, Any]] = []
        total = 0
        for ref in data.get("items", []):
            if not isinstance(ref, dict):
                continue
            entry = self._resolve_ref(ref)
            if entry is None:
                continue
            try:
                count = int(ref.get("count", 1))
            except (TypeError, ValueError):
                count = 1
            if count <= 0:
                continue
            remaining = self.CAPACITY - total
            if remaining <= 0:
                break
            count = min(count, remaining)
            for item in resolved:
                if item["entry"].uid == entry.uid:
                    item["count"] += count
                    break
            else:
                resolved.append({"entry": entry, "count": count})
            total += count
        if not resolved:
            self._toast("A SZETT ÜRES VAGY NEM TALÁLHATÓ", "warn")
            return
        self.items = resolved
        self.active_set_name = name
        self._persist_inventory()
        self._refresh_inventory()
        self._toast(f"SZETT BETÖLTVE: {name.upper()}", "ok")
        self._log(f"Inventory szett betöltve: {name} ({total} db)", "ok")

    def delete_custom_set(self, name: str) -> None:
        self.ensure_loaded()
        if name not in self.custom_sets:
            return
        self.custom_sets.pop(name, None)
        if self._store is not None:
            self._store.sets = self.custom_sets
            self._store.save()
        if self.active_set_name == name:
            self.active_set_name = ""
        self._rebuild_sets()
        self._refresh_inventory()
        self._toast(f"SZETT TÖRÖLVE: {name.upper()}", "ok")
        self._log(f"Inventory szett törölve: {name}", "info")
