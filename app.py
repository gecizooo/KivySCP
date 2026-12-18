"""SCP // ENTITY ARCHIVE — Kivy desktop terminal.

Run:
    python3 app.py

The program reads JSON data from ../scp-entitas-archivum/data.
If the archive is missing, it starts with a few built-in samples.
"""

from __future__ import annotations

import os
import random
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# A saját --screenshot / --screen kapcsolókat ne egye meg a Kivy parser.
os.environ.setdefault("KIVY_NO_ARGS", "1")

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import SlideTransition
from kivy.uix.widget import Widget

import theme as t
from data import SECTIONS, SECTION_BY_KEY, ArchiveStore, Entry
from screens import (
    ArchiveScreen,
    DossierScreen,
    LeftRail,
    RightRail,
    SystemScreen,
)
from inventory import InventoryScreen
from widgets import (
    Divider,
    GridBackdrop,
    HazardBar,
    ScpLogo,
    SegmentGauge,
    StatusDot,
    TechButton,
    TechPanel,
    TickerBar,
    make_label,
)


CLI_ARGS = sys.argv[1:]


def _arg_value(flag: str, default: str | None = None) -> str | None:
    try:
        index = CLI_ARGS.index(flag)
        return CLI_ARGS[index + 1]
    except (ValueError, IndexError):
        return default


SCREENSHOT_PATH = _arg_value("--screenshot")
START_SCREEN = _arg_value("--screen", "archive") or "archive"
START_CODE = _arg_value("--detail")
SECTION_KEY = _arg_value("--section", "SCP") or "SCP"
NO_ACCESS_OVERLAY = "--no-access" in CLI_ARGS
START_LANGUAGE = "HU" if "--hungarian" in CLI_ARGS else "EN"
START_REDACTION = "--redact" in CLI_ARGS
SHOT_DELAY = float(_arg_value("--shot-delay", "4.0") or "4.0")
SCROLL_BOTTOM = "--bottom" in CLI_ARGS
START_QUERY = _arg_value("--query")


class TerminalHeader(BoxLayout):
    def __init__(self, app: "ScpTerminalApp", **kwargs):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(t.HEADER_H))
        kwargs.setdefault("padding", (dp(14), 0, dp(14), 0))
        kwargs.setdefault("spacing", dp(12))
        super().__init__(**kwargs)
        self._app = app

        brand = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(338), dp(40)),
            spacing=dp(10),
            pos_hint={"center_y": 0.5},
        )
        logo = ScpLogo(size=(dp(34), dp(34)))
        logo.pos_hint = {"center_y": 0.5}
        brand.add_widget(logo)
        brand_text = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(34), spacing=dp(0), pos_hint={"center_y": 0.5})
        brand_text.add_widget(
            Label(
                text="SCP",
                font_name=t.FONT_MONO_BOLD,
                font_size=sp(21),
                color=t.hexc(t.INK),
                halign="left",
                valign="middle",
                size_hint_y=None,
                height=dp(23),
            )
        )
        brand_text.add_widget(
            make_label("FOUNDATION // ENTITY ARCHIVE", size=6.3, color=t.RED_BRIGHT, bold=True, height=dp(11))
        )
        brand.add_widget(brand_text)
        self.add_widget(brand)

        divider = Divider(vertical=True, color=t.hexc(t.LINE_STRONG))
        divider.size_hint_y = 1
        self.add_widget(divider)

        nav = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(396), dp(34)),
            spacing=dp(4),
            pos_hint={"center_y": 0.5},
        )
        self.nav_buttons: dict[str, TechButton] = {}
        for key, label in (("archive", "ARCHIVE"), ("dossier", "DOSSIER"), ("inventory", "INVENTORY"), ("system", "SYSTEM")):
            button = TechButton(text=label, variant="nav", width=dp(96), height=dp(34))
            button.bind(on_release=lambda _b, screen=key: app.navigate(screen))
            nav.add_widget(button)
            self.nav_buttons[key] = button
        self.add_widget(nav)
        self.add_widget(Widget(size_hint_x=1))

        right = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(424), dp(40)),
            spacing=dp(10),
            pos_hint={"center_y": 0.5},
        )
        clearance = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(160), dp(34)),
            spacing=dp(7),
            pos_hint={"center_y": 0.5},
        )
        level = Label(
            text="04",
            font_name=t.FONT_MONO_BOLD,
            font_size=sp(25),
            color=t.hexc(t.RED_BRIGHT),
            halign="center",
            valign="middle",
            size_hint=(None, None),
            size=(dp(34), dp(34)),
        )
        clearance.add_widget(level)
        clearance_text = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(30), spacing=0, pos_hint={"center_y": 0.5})
        clearance_text.add_widget(make_label("CLEARANCE", size=6.2, color=t.FAINT, bold=True, height=dp(12)))
        clearance_text.add_widget(make_label("O5-LINK / O-7741", size=7.2, color=t.INK_SOFT, bold=True, height=dp(14)))
        clearance.add_widget(clearance_text)
        right.add_widget(clearance)

        online = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(82), dp(18)),
            spacing=dp(5),
            pos_hint={"center_y": 0.5},
        )
        online.add_widget(StatusDot(size=(dp(8), dp(8))))
        online.add_widget(make_label("ONLINE", size=7, color=t.GREEN, bold=True))
        right.add_widget(online)

        self.clock = Label(
            text="--:--:--",
            font_name=t.FONT_MONO_BOLD,
            font_size=sp(13),
            color=t.hexc(t.INK),
            halign="right",
            valign="middle",
            size_hint=(None, None),
            size=(dp(84), dp(18)),
            pos_hint={"center_y": 0.68},
        )
        right.add_widget(self.clock)
        self.date_label = make_label("----.--.--", size=6.5, color=t.FAINT, halign="right", width=dp(84), size_hint_x=None, pos_hint={"center_y": 0.28})
        right.add_widget(self.date_label)
        self.add_widget(right)


class TerminalFooter(BoxLayout):
    def __init__(self, app: "ScpTerminalApp", **kwargs):
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(t.FOOTER_H))
        kwargs.setdefault("padding", (dp(10), 0))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(**kwargs)
        left = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(306), dp(18)),
            spacing=dp(6),
            pos_hint={"center_y": 0.5},
        )
        left.add_widget(StatusDot(size=(dp(7), dp(7))))
        left.add_widget(make_label("KAPCSOLAT STABIL", size=6.8, color=t.GREEN, bold=True))
        left.add_widget(make_label("· 41.4036°N 2.1744°E · AES-256", size=6.6, color=t.FAINT))
        self.add_widget(left)

        self.ticker = TickerBar(
            messages=[
                "ALL STORAGE UNITS SEALED",
                "LEVEL 4 ACCESS GRANTED",
                "MEMETIC FILTER: ACTIVE",
                "NEW ENTRY ARRIVED ON CHANNEL 07",
                "DO NOT SHARE DOSSIER CONTENTS",
            ],
            size_hint_x=1,
        )
        self.add_widget(self.ticker)

        right = BoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(382), dp(18)),
            spacing=dp(11),
            pos_hint={"center_y": 0.5},
        )
        self.fps_label = make_label("FPS 60", size=6.4, color=t.FAINT, halign="right", width=dp(50), size_hint_x=None)
        self.latency_label = make_label("LAT -- ms", size=6.4, color=t.FAINT, halign="right", width=dp(66), size_hint_x=None)
        self.session_label = make_label("UPTIME 00:00", size=6.4, color=t.FAINT, halign="right", width=dp(80), size_hint_x=None)
        self.clock = make_label("--:--:--", size=7.2, color=t.INK_SOFT, bold=True, halign="right", width=dp(58), size_hint_x=None)
        self.version = make_label("v4.1 // BLD 1210", size=6.2, color=t.RED_BRIGHT, halign="right", width=dp(88), size_hint_x=None)
        for widget in (self.fps_label, self.latency_label, self.session_label, self.clock, self.version):
            right.add_widget(widget)
        self.add_widget(right)


class ScpTerminalApp(App):
    title = "SCP // ENTITY ARCHIVE — Kivy Terminal"
    icon = str(BASE_DIR / "assets" / "icon.png")

    def build(self):
        t.register_fonts()
        Window.clearcolor = t.hexc(t.BG)
        Window.size = (1500, 950)
        Window.minimum_height = 840
        Window.minimum_width = 1260
        self.started_at = time.time()
        self.language = START_LANGUAGE
        self.redaction = START_REDACTION
        self.current_section_key = "SCP"
        self.current_entry: Entry | None = None
        self._toast_widget = None
        self._toast_event = None
        self._access_overlay = None
        self._tick_count = 0

        self.store = ArchiveStore()
        initial_key = SECTION_KEY if SECTION_KEY in SECTION_BY_KEY else "SCP"
        self.entries = self.store.load(initial_key)
        self.current_section_key = initial_key

        self.root = FloatLayout()
        self.root.add_widget(GridBackdrop(size_hint=(1, 1), step=dp(46)))
        shell = BoxLayout(orientation="vertical", spacing=0)
        self.shell = shell
        self.root.add_widget(shell)

        self.header = TerminalHeader(self)
        shell.add_widget(self.header)
        shell.add_widget(HazardBar())

        body = BoxLayout(orientation="horizontal", padding=(dp(12), dp(10), dp(12), dp(8)), spacing=dp(t.GAP))
        self.left_rail = LeftRail()
        body.add_widget(self.left_rail)

        self.archive = ArchiveScreen()
        self.dossier = DossierScreen()
        self.system = SystemScreen()
        self.inventory = InventoryScreen()
        self.sm = self._build_screen_manager()
        body.add_widget(self.sm)
        self.right_rail = RightRail()
        body.add_widget(self.right_rail)
        shell.add_widget(body)

        shell.add_widget(Divider(color=t.hexc(t.LINE_STRONG), height=dp(1)))
        self.footer = TerminalFooter(self)
        shell.add_widget(self.footer)

        self.toast_layer = FloatLayout(size_hint=(1, 1))
        self.root.add_widget(self.toast_layer)

        self.archive.set_section(SECTION_BY_KEY[initial_key], self.entries)
        self.dossier.refresh_state()
        self.left_rail.set_active(initial_key)
        self._set_nav("archive")
        self._initial_logs()
        self._update_clock()

        if START_QUERY:
            Clock.schedule_once(lambda _dt: self.archive.apply_query(START_QUERY), 0.35)
        if START_CODE:
            Clock.schedule_once(lambda _dt: self.open_code(START_CODE), 0.35)
        elif START_SCREEN == "system":
            Clock.schedule_once(lambda _dt: self.navigate("system"), 0.35)
        elif START_SCREEN == "dossier":
            Clock.schedule_once(lambda _dt: self.open_code("SCP-001"), 0.35)
        elif START_SCREEN == "inventory":
            Clock.schedule_once(lambda _dt: self.navigate("inventory"), 0.35)

        if SCREENSHOT_PATH:
            Clock.schedule_once(lambda _dt: self._save_screenshot(SCREENSHOT_PATH), SHOT_DELAY)

        Clock.schedule_interval(self._tick, 0.25)
        Window.bind(on_key_down=self._on_key_down)
        Window.bind(on_resize=self._on_resize)
        return self.root

    def _build_screen_manager(self):
        from kivy.uix.screenmanager import ScreenManager

        sm = ScreenManager(transition=SlideTransition(duration=0.16))
        sm.add_widget(self.archive)
        sm.add_widget(self.dossier)
        sm.add_widget(self.system)
        sm.add_widget(self.inventory)
        sm.current = "archive"
        return sm

    # ------------------------------------------------------------------ #
    # Navigáció
    # ------------------------------------------------------------------ #

    def _set_nav(self, active: str) -> None:
        for key, button in self.header.nav_buttons.items():
            button.active = key == active

    def navigate(self, screen: str) -> None:
        if screen == "archive":
            self.go_archive()
        elif screen == "dossier":
            if self.current_entry:
                self.show_dossier()
            else:
                self.toast("NO DOSSIER OPEN", "warn")
        elif screen == "inventory":
            self.go_inventory()
        elif screen == "system":
            self.go_system()

    def go_archive(self) -> None:
        if self.sm.current != "archive":
            self.sm.transition.direction = "right"
            self.sm.current = "archive"
        self._set_nav("archive")

    def show_dossier(self) -> None:
        if not self.current_entry:
            return
        self.sm.transition.direction = "left"
        self.sm.current = "dossier"
        self._set_nav("dossier")

    def go_system(self) -> None:
        self.sm.transition.direction = "left"
        self.sm.current = "system"
        self._set_nav("system")

    def go_inventory(self) -> None:
        if self.sm.current != "inventory":
            self.sm.transition.direction = "left"
            self.sm.current = "inventory"
        self._set_nav("inventory")
        self.inventory.on_open()

    def add_current_to_inventory(self) -> None:
        if not self.current_entry:
            self.toast("NO DOSSIER OPEN", "warn")
            return
        self.inventory.add_entry(self.current_entry, 1, announce=True, persist=True)

    def select_section(self, key: str) -> None:
        if key not in SECTION_BY_KEY:
            return
        section = SECTION_BY_KEY[key]
        cached = self.store.peek(key)
        self.left_rail.set_active(key)
        self.go_archive()
        if cached is not None:
            self._apply_section(section, cached)
            return
        self.archive.empty.text = f"{section.code} LOADING…\n\nReading database index."
        self.archive.empty.opacity = 1
        self.archive.result_label.text = "LOADING…"
        Clock.schedule_once(lambda _dt: self._load_section_async(key), 0.04)

    def _load_section_async(self, key: str) -> None:
        section = SECTION_BY_KEY[key]
        entries = self.store.load(key)
        self._apply_section(section, entries)
        if self.store.error:
            self.toast(self.store.error[:90], "crit")
            self.log("Database error: " + self.store.error[:70], "crit")

    def _apply_section(self, section, entries) -> None:
        self.entries = entries
        self.current_section_key = section.key
        self.archive.set_section(section, entries)
        self.left_rail.set_active(section.key)
        self.log(f"{section.code}: {len(entries)} entries loaded", "ok")

    def refresh_current(self) -> None:
        self.store.invalidate(self.current_section_key)
        section = SECTION_BY_KEY[self.current_section_key]
        self.toast("DATABASE RELOADED", "ok")
        self.archive.empty.text = "RELOADING…"
        self.archive.empty.opacity = 1
        Clock.schedule_once(lambda _dt: self._load_section_async(section.key), 0.04)

    # ------------------------------------------------------------------ #
    # Dosszié megnyitás
    # ------------------------------------------------------------------ #

    def _find_entry(self, code: str) -> Entry | None:
        wanted = code.strip().upper()
        for entry in self.entries:
            if entry.code.upper() == wanted:
                return entry
        for section in SECTIONS:
            cached = self.store.peek(section.key)
            if not cached:
                continue
            for entry in cached:
                if entry.code.upper() == wanted:
                    return entry
        section_key = self._section_for_code(wanted)
        if not section_key:
            return None
        entries = self.store.load(section_key)
        for entry in entries:
            if entry.code.upper() == wanted:
                return entry
        return None

    @staticmethod
    def _section_for_code(code: str) -> str | None:
        upper = code.upper()
        prefix_map = {
            "SCP-JJK-T-": "JJKTECH",
            "SCP-JJK-": "JJK",
            "SCP-RELIC-": "RELIC",
            "SCP-JP-": "JP",
            "SCP-BEYOND-": "BEYOND",
            "SCP-FIKA-": "FIKA",
            "SITE-": "SITES",
            "SCP-DEVIL-": "DEVIL",
            "SCP-PC-": "PC",
            "SCP-ITEM-": "ITEM",
            "SCP-GATES-": "GATES",
            "SCP-ANOMALY-": "ANOMALY",
            "SCP-GU-": "GU",
            "SCP-GHOUL-": "GHOUL",
            "SCP-SINS-": "SINS",
            "SCP-SHADOW-": "SHADOW",
            "SCP-INTERDIMIDRI-": "INTERDIMIDRI",
        }
        for prefix, section in prefix_map.items():
            if upper.startswith(prefix):
                return section
        if upper.startswith("SCP-"):
            digits = "".join(ch for ch in upper[4:] if ch.isdigit())
            if digits:
                number = int(digits)
                if number <= 3010:
                    return "SCP"
                if 3011 <= number <= 3100:
                    return "DIM"
                if 3101 <= number <= 7100:
                    return "SCP7K"
            return "SCP"
        return None

    def open_entry_uid(self, uid: str) -> None:
        for entry in self.entries:
            if entry.uid == uid:
                self.open_entry(entry)
                return
        cached = self.store.find(uid.split(":", 1)[-1], self.current_section_key)
        if cached:
            self.open_entry(cached)

    def open_code(self, code: str) -> None:
        entry = self._find_entry(code)
        if not entry:
            self.toast(f"{code} — NOT FOUND IN LOCAL ARCHIVE", "warn")
            self.log(f"Lookup failed: {code}", "warn")
            return
        self.open_entry(entry)

    def open_entry(self, entry: Entry) -> None:
        if entry.section_key != self.current_section_key:
            section = SECTION_BY_KEY[entry.section_key]
            entries = self.store.load(section.key)
            self.entries = entries
            self.current_section_key = section.key
            self.archive.set_section(section, entries)
            self.left_rail.set_active(section.key)
        self.current_entry = entry
        self.dossier.load(entry)
        self.right_rail.set_entry(entry)
        if not NO_ACCESS_OVERLAY:
            self._show_access_overlay(entry)
        self.show_dossier()
        self.log(f"Dossier opened: {entry.code}", "info")

    def random_entry(self) -> None:
        if not self.entries:
            return
        entry = random.choice(self.entries)
        self.open_entry(entry)

    def next_entry(self) -> None:
        if not self.entries:
            return
        if not self.current_entry:
            self.open_entry(self.entries[0])
            return
        try:
            index = next(i for i, item in enumerate(self.entries) if item.uid == self.current_entry.uid)
        except StopIteration:
            index = -1
        self.open_entry(self.entries[(index + 1) % len(self.entries)])

    def copy_current(self) -> None:
        if not self.current_entry:
            self.toast("NO DOSSIER OPEN", "warn")
            return
        text = f"{self.current_entry.code} — {self.current_entry.title}  //  SCP ENTITY ARCHIVE"
        Clipboard.copy(text)
        self.toast("DOSSIER ID COPIED TO CLIPBOARD", "ok")
        self.log(f"Copied to clipboard: {self.current_entry.code}", "ok")

    def open_html_current(self) -> None:
        if not self.current_entry:
            self.toast("NO DOSSIER OPEN", "warn")
            return
        path = self._html_path(self.current_entry)
        if path and path.exists():
            webbrowser.open(path.as_uri())
            self.log(f"HTML opened: {path.name}", "info")
            self.toast("HTML DOSSIER OPENED IN BROWSER", "ok")
        else:
            self.toast("HTML VERSION NOT FOUND", "warn")

    @staticmethod
    def _html_path(entry: Entry) -> Path | None:
        root = BASE_DIR.parent / "scp-entitas-archivum"
        code = entry.code.lower()
        mapping = {
            "SCP": root / "scp" / f"{code}.html",
            "SCP7K": root / "scp-7k" / "index.html",
            "DIM": root / "dimension" / f"{code}.html",
            "MTF": root / "mtf" / f"{entry.raw.get('slug', code)}.html",
            "DEVIL": root / "devil" / f"{code}.html",
            "PC": root / "pc" / f"{code}.html",
            "ITEM": root / "item" / f"{code}.html",
            "GATES": root / "gates" / f"{code}.html",
            "ANOMALY": root / "anomaly" / f"{code}.html",
            "GU": root / "gu" / f"{code}.html",
            "GHOUL": root / "ghoul" / f"{code}.html",
            "SINS": root / "sins" / f"{code}.html",
            "SHADOW": root / "shadow" / f"{code}.html",
            "LIBRARY": root / "library" / "index.html",
            "LEVELS": root / "levels" / "index.html",
            "BEYOND": root / "beyond" / f"{code}.html",
            "FIKA": root / "fika" / f"{code}.html",
            "SITES": root / "sites" / f"{code}.html",
            "COUNCIL": root / "council" / f"{entry.raw.get('slug', code)}.html",
            "INTERDIMIDRI": root / "interdimidri" / f"{code}.html",
        }
        return mapping.get(entry.section_key)

    # ------------------------------------------------------------------ #
    # Beállítások
    # ------------------------------------------------------------------ #

    def toggle_language(self) -> None:
        self.language = "EN" if self.language == "HU" else "HU"
        self.dossier.refresh_state()
        self.toast(f"DOCUMENT LANGUAGE: {self.language}", "ok")
        self.log(f"Language toggle: {self.language}", "info")

    def toggle_redaction(self) -> None:
        self.redaction = not self.redaction
        self.dossier.refresh_state()
        self.toast("REDACTION ENABLED" if self.redaction else "REDACTION DISABLED", "warn" if self.redaction else "ok")
        self.log("Redaction layer " + ("enabled" if self.redaction else "disabled"), "warn" if self.redaction else "info")

    # ------------------------------------------------------------------ #
    # Overlay-ek
    # ------------------------------------------------------------------ #

    def _show_access_overlay(self, entry: Entry) -> None:
        from kivy.animation import Animation

        self._hide_access_overlay(immediate=True)
        overlay = FloatLayout(size_hint=(1, 1))
        scrim = Button(size_hint=(1, 1), background_normal="", background_color=(0, 0, 0, 0))
        with scrim.canvas.before:
            self._scrim_color = Color(0, 0, 0, 0.82)
            self._scrim_rect = Rectangle(pos=scrim.pos, size=scrim.size)
        scrim.bind(
            pos=lambda inst, _: setattr(self._scrim_rect, "pos", inst.pos),
            size=lambda inst, _: setattr(self._scrim_rect, "size", inst.size),
        )
        overlay.add_widget(scrim)
        panel = TechPanel(
            size_hint=(None, None),
            size=(dp(486), dp(184)),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
            padding=(dp(18), dp(13)),
            spacing=dp(6),
            accent_color=t.hexc(t.RED),
        )
        panel.add_widget(HazardBar(height=dp(4)))
        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(18), spacing=dp(6))
        header.add_widget(make_label("ACCESS VERIFICATION", size=7.2, color=t.RED_BRIGHT, bold=True, size_hint_x=1))
        header.add_widget(make_label("LEVEL 4", size=7.0, color=t.GOLD, bold=True, size_hint_x=None, width=dp(54), halign="right"))
        panel.add_widget(header)
        panel.add_widget(make_label(entry.code, size=22, color=t.INK, bold=True, height=dp(30)))
        panel.add_widget(make_label(f"{entry.title}  //  {entry.object_class}", size=8.4, color=t.MUTED, shorten=True))
        gauge = SegmentGauge(value=0.0, segments=36, height=dp(6), color=t.hexc(t.GREEN))
        panel.add_widget(gauge)
        panel.add_widget(make_label("DECRYPTING CLEARANCE  ·  TRACE: O-7741", size=6.6, color=t.FAINT))
        overlay.add_widget(panel)
        self._access_overlay = overlay
        overlay.opacity = 0
        self.root.add_widget(overlay)
        Animation(opacity=1, duration=0.16).start(overlay)
        Animation(value=1.0, duration=0.52).start(gauge)
        Clock.schedule_once(lambda _dt: self._hide_access_overlay(), 0.95)

    def _hide_access_overlay(self, immediate: bool = False) -> None:
        from kivy.animation import Animation

        overlay = getattr(self, "_access_overlay", None)
        if overlay is None:
            return
        self._access_overlay = None
        if immediate:
            try:
                self.root.remove_widget(overlay)
            except Exception:
                pass
            return
        anim = Animation(opacity=0, duration=0.18)
        anim.bind(on_complete=lambda *_args: self._remove_overlay_widget(overlay))
        anim.start(overlay)

    def _remove_overlay_widget(self, overlay) -> None:
        try:
            self.root.remove_widget(overlay)
        except Exception:
            pass

    def toast(self, text: str, tone: str = "info") -> None:
        if self._toast_event:
            self._toast_event.cancel()
        if self._toast_widget is not None:
            try:
                self.toast_layer.remove_widget(self._toast_widget)
            except Exception:
                pass
            self._toast_widget = None
        color = {"info": t.INK, "ok": t.GREEN, "warn": t.AMBER, "crit": t.RED_BRIGHT}.get(tone, t.INK)
        width = min(dp(720), max(dp(180), dp(30) + len(text) * dp(6.1)))
        box = TechPanel(
            orientation="horizontal",
            size_hint=(None, None),
            size=(width, dp(32)),
            padding=(dp(10), 0),
            accent_color=t.hexc(t.RED),
        )
        box.show_corners = False
        box.add_widget(Widget(size_hint=(None, 1), width=dp(5)))
        box.add_widget(make_label(text, size=8.2, color=color, bold=True, size_hint_x=1))
        box.pos_hint = {"center_x": 0.5}
        box.y = dp(48)
        box.opacity = 0
        self.toast_layer.add_widget(box)
        self._toast_widget = box
        from kivy.animation import Animation

        Animation(opacity=1, duration=0.12).start(box)
        self._toast_event = Clock.schedule_once(lambda _dt: self._hide_toast(box), 2.6)

    def _hide_toast(self, box) -> None:
        from kivy.animation import Animation

        anim = Animation(opacity=0, duration=0.2)
        anim.bind(on_complete=lambda *_args: self._remove_toast(box))
        anim.start(box)

    def _remove_toast(self, box) -> None:
        if box is self._toast_widget:
            try:
                self.toast_layer.remove_widget(box)
            except Exception:
                pass
            self._toast_widget = None

    def _help_modal(self) -> None:
        modal = ModalView(
            size_hint=(None, None),
            size=(dp(520), dp(330)),
            background="",
            background_color=(0, 0, 0, 0),
            overlay_color=(0, 0, 0, 0.82),
            auto_dismiss=True,
        )
        panel = TechPanel(padding=(dp(18), dp(15)), spacing=dp(7), accent_color=t.hexc(t.RED))
        panel.add_widget(make_label("TERMINAL HELP / SHORTCUTS", size=9, color=t.RED_BRIGHT, bold=True, height=dp(22)))
        for key, desc in (
            ("CTRL+F", "Focus search field"),
            ("CTRL+R", "Open random dossier"),
            ("CTRL+L", "Document language HU / EN"),
            ("CTRL+D", "Toggle redaction layer"),
            ("CTRL+I", "Open inventory"),
            ("ESC", "Back to archive"),
            ("F1", "This help"),
            ("/", "Search (when not in a text field)"),
            ("ENTER", "Run search immediately"),
        ):
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(22), spacing=dp(12))
            row.add_widget(make_label(key, size=8.2, color=t.GOLD, bold=True, width=dp(90), size_hint_x=None))
            row.add_widget(make_label(desc, size=8.4, color=t.INK_SOFT, size_hint_x=1))
            panel.add_widget(row)
        panel.add_widget(make_label("Fan-made archive terminal. Unofficial SCP Foundation publication.", size=6.6, color=t.FAINT))
        modal.add_widget(panel)
        modal.open()

    # ------------------------------------------------------------------ #
    # Élő állapot
    # ------------------------------------------------------------------ #

    def log(self, message: str, tone: str = "info") -> None:
        if hasattr(self, "right_rail") and self.right_rail is not None:
            self.right_rail.log(message, tone)

    def _initial_logs(self) -> None:
        for message, tone in (
            ("Operator connected: O-7741 / level 4", "ok"),
            ("SCP // ENTITY ARCHIVE terminal initialized", "info"),
            (f"Main archive loaded: {len(self.entries)} dossiers", "ok"),
            ("Memetic filter and quarantine: ACTIVE", "info"),
        ):
            self.log(message, tone)

    def _tick(self, dt: float) -> None:
        self._tick_count += 1
        if self._tick_count % 2 == 0:
            self._update_clock()
        if self._tick_count % 56 == 0:
            self.log(random.choice((
                "Routine integrity check: 99.982%",
                "SECTOR-04: all locks stable",
                "Anomaly signature recalculated",
                "O5-link ping: 12 ms",
                "Memetic filter load 41%",
            )), "info")

    def _update_clock(self) -> None:
        now = datetime.now()
        clock_text = now.strftime("%H:%M:%S")
        self.header.clock.text = clock_text
        self.header.date_label.text = now.strftime("%Y.%m.%d")
        self.footer.clock.text = clock_text
        fps = Clock.get_fps()
        self.footer.fps_label.text = f"FPS {fps:.0f}" if fps > 0.5 else "FPS --"
        latency = 11 + (int(time.time() * 2) % 6)
        self.footer.latency_label.text = f"LAT {latency} ms"
        elapsed = int(time.time() - self.started_at)
        self.footer.session_label.text = f"UPTIME {elapsed // 60:02d}:{elapsed % 60:02d}"

    def _on_resize(self, _window, _width, _height) -> None:
        pass

    def _on_key_down(self, _window, key, _scancode, codepoint, modifiers) -> bool:
        ctrl = "ctrl" in modifiers
        char = (codepoint or "").lower()
        if ctrl and char == "f":
            if self.sm.current != "archive":
                self.go_archive()
            self.archive.focus_search()
            return True
        if ctrl and char == "r":
            self.random_entry()
            return True
        if ctrl and char == "l":
            self.toggle_language()
            return True
        if ctrl and char == "d":
            self.toggle_redaction()
            return True
        if ctrl and char == "i":
            self.go_inventory()
            return True
        if key == 27:
            if self.sm.current != "archive":
                self.go_archive()
                return True
        if key == 282 or key == 1073741882:
            self._help_modal()
            return True
        if char == "/" and self.sm.current == "archive":
            self.archive.focus_search()
            return True
        return False

    # ------------------------------------------------------------------ #
    # Képernyőkép (fejlesztéshez)
    # ------------------------------------------------------------------ #

    def _save_screenshot(self, path: str) -> None:
        target = Path(path).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            target.unlink()
        if SCROLL_BOTTOM:
            if self.sm.current == "dossier":
                self.dossier.scroll.scroll_y = 0.0
            elif self.sm.current == "archive":
                self.archive.rv.scroll_y = 0.0
            Clock.schedule_once(lambda _dt: self._take_screenshot(target), 0.35)
            return
        self._take_screenshot(target)

    def _take_screenshot(self, target: Path) -> None:
        saved = Window.screenshot(name=str(target))
        if saved:
            saved_path = Path(saved)
            if saved_path != target:
                try:
                    os.replace(saved_path, target)
                except OSError:
                    pass
        Clock.schedule_once(lambda _dt: self.stop(), 0.4)


if __name__ == "__main__":
    ScpTerminalApp().run()
