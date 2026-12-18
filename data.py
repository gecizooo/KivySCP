"""Adatbetöltő és normalizáló réteg az SCP Entitásarchívumhoz.

A Kivy-terminál a szomszédos `scp-entitas-archivum/data` JSON-fájljait
olvassa. Minden szekció lustán töltődik, így a 25 000+ bejegyzésből
indításkor csak a főarchívum kerül memóriába.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from theme import class_rank

# --------------------------------------------------------------------------- #
# Szekciók
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Section:
    key: str
    code: str
    name: str
    file: str
    collection: str
    count: int
    group: str = "EXTENSIONS"
    kind: str = "entity"


SECTIONS: tuple[Section, ...] = (
    Section("SCP", "SCP", "Main Archive", "scps.json", "scps", 3000, "CORE", "scp"),
    Section("SCP7K", "SCP-7K", "Catalog", "simple_scps.json", "scps", 4000, "CORE", "simple"),
    Section("DIM", "DIM", "Interdim. SCP", "interdimensional.json", "scps", 100, "CORE", "dimension_scp"),
    Section("MTF", "MTF", "MTF Units", "mtf.json", "mtfs", 200, "EXTENSIONS", "mtf"),
    Section("DEVIL", "DEVIL", "SCP-DEVIL", "devils.json", "devils", 5300, "EXTENSIONS", "entity"),
    Section("PC", "PC", "SCP-PC", "pcs.json", "pcs", 500, "EXTENSIONS", "entity"),
    Section("ITEM", "ITEM", "SCP-ITEM", "items.json", "items", 10000, "EXTENSIONS", "entity"),
    Section("GATES", "GATES", "Gates", "gates.json", "gates", 100, "EXTENSIONS", "entity"),
    Section("ANOMALY", "ANOMALY", "Anomalies", "anomalies.json", "anomalies", 100, "EXTENSIONS", "entity"),
    Section("GU", "GU", "SCP-GU", "gu.json", "gus", 1165, "EXTENSIONS", "entity"),
    Section("JJK", "JJK", "Jujutsu Kaisen", "jjk.json", "jjk", 1500, "EXTENSIONS", "jjk"),
    Section("RELIC", "RELIC", "Relics", "relics.json", "relics", 100, "EXTENSIONS", "entity"),
    Section("JP", "SCP-JP", "Japan Branch", "jp.json", "jps", 100, "EXTENSIONS", "entity"),
    Section("BEYOND", "SCP-BEYOND", "Beyond Keter Anomalies", "beyond.json", "anomalies", 1400, "EXTENSIONS", "entity"),
    Section("FIKA", "SCP-FIKA", "SCP-FIKA (fikaAIDS / FIKAaids)", "fika.json", "items", 200, "EXTENSIONS", "entity"),
    Section("SITES", "SCP-SITES", "SCP-Sites 0–800", "sites.json", "sites", 801, "EXTENSIONS", "entity"),
    Section("JJKTECH", "JJK-T", "Cursed Techniques", "jjk.json", "techniques", 100, "EXTENSIONS", "technique"),
    Section("GHOUL", "GHOUL", "SCP-GHOUL", "ghouls.json", "ghouls", 100, "EXTENSIONS", "entity"),
    Section("SINS", "SINS", "SCP-SINS", "sins.json", "sins", 100, "EXTENSIONS", "entity"),
    Section("SHADOW", "SHADOW", "SCP-SHADOW", "shadow.json", "shadow", 2500, "EXTENSIONS", "entity"),
    Section("LIBRARY", "LIB", "Illuminatus", "illuminatus.json", "books", 1472, "EXTENSIONS", "book"),
    Section("LEVELS", "LEVEL", "Beyond Keter", "levels.json", "levels", 6, "EXTENSIONS", "level"),
    Section("COUNCIL", "O5", "Councils", "councils.json", "councils", 5, "EXTENSIONS", "council"),
    Section("INTERDIMIDRI", "INTER", "Interdimidri", "interdimidri.json", "interdimidri", 200, "EXTENSIONS", "entity"),
)

SECTION_BY_KEY = {section.key: section for section in SECTIONS}
TOTAL_RECORDS = sum(section.count for section in SECTIONS)


def archive_data_dir() -> Path:
    env = os.environ.get("SCP_ARCHIVE_DATA")
    if env:
        return Path(env).expanduser()
    here = Path(__file__).resolve().parent
    candidates = (
        here.parent / "scp-entitas-archivum" / "data",
        here.parent.parent / "scp-entitas-archivum" / "data",
        Path("/home/mart/scp-entitas-archivum/data"),
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


# --------------------------------------------------------------------------- #
# Adatmodellek
# --------------------------------------------------------------------------- #


@dataclass
class RawSection:
    label_hu: str
    label_en: str
    hu: str = ""
    en: str = ""
    paragraphs_hu: list[str] = field(default_factory=list)
    paragraphs_en: list[str] = field(default_factory=list)
    bullets: bool = False


@dataclass
class Entry:
    uid: str
    section_key: str
    code: str
    title: str
    subtitle: str
    object_class: str
    status: str
    series: str
    summary: str
    intro_hu: str
    intro_en: str
    quote: str
    raw_sections: list[RawSection]
    related: list[str]
    meta: list[tuple[str, str]]
    danger: int
    clearance: int
    site: str
    checksum: str
    barcode_seed: int
    signature: list[float]
    stamp: str
    kind: str
    category: str
    search_text: str
    raw: dict[str, Any] = field(repr=False, default_factory=dict)

    def label(self, lang: str) -> str:
        if lang == "EN" and self.subtitle:
            return self.subtitle
        return self.title

    def intro(self, lang: str) -> str:
        if lang == "EN":
            return self.intro_en or self.intro_hu
        return self.intro_hu

    def sections(self, lang: str) -> list[RawSection]:
        return self.raw_sections


# --------------------------------------------------------------------------- #
# Normalizálás
# --------------------------------------------------------------------------- #

OBJECT_CLASS_RE = re.compile(r"Object Class:\s*([^\n|]+)", re.I)
SCP_REF_RE = re.compile(r"\bSCP-(?:[A-Z]+-)?\d{1,5}\b")
CLASS_KEYS = ("object_class", "danger_class", "dimension_class", "tier", "class")


def _clean(text: Any) -> str:
    if text is None:
        return ""
    if isinstance(text, (list, tuple)):
        return "\n".join(_clean(item) for item in text if item)
    if isinstance(text, dict):
        return " ".join(_clean(value) for value in text.values() if value)
    return str(text).strip()


def _sentences(text: str, limit: int = 260) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in (". ", "! ", "? "):
        pos = cut.rfind(mark)
        if pos > 90:
            return cut[: pos + 1].strip()
    return cut.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _hash_int(seed: str) -> int:
    return int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12], 16)


def _checksum(seed: str) -> str:
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest().upper()
    return " ".join(digest[i : i + 4] for i in range(0, 16, 4))


def _series_for_scp(raw_id: str) -> str:
    try:
        number = int(re.sub(r"\D", "", raw_id)[:4] or 0)
    except ValueError:
        return "ISMERETLEN"
    if number < 1000:
        return "SERIES I"
    if number < 2000:
        return "SERIES II"
    if number < 3000:
        return "SERIES III"
    if number < 4000:
        return "SERIES IV"
    if number < 5000:
        return "SERIES V"
    if number < 6000:
        return "SERIES VI"
    if number < 7000:
        return "SERIES VII"
    return "SERIES VIII"


def _site_for(section: Section, seed: int) -> str:
    if section.key in {"LEVELS", "COUNCIL"}:
        return "O5 COUNCIL"
    if section.key == "LIBRARY":
        return "ILLUMINATUS LIBRARY"
    if section.key == "DIM":
        return "DIMENSION-07"
    if section.key == "INTERDIMIDRI":
        return "SUPERIOR-01"
    if section.key == "MTF":
        return "MOBILE COMMAND"
    return f"SITE-{seed % 19 + 1:02d}"


def _object_class(section: Section, item: dict[str, Any]) -> str:
    if section.kind == "mtf":
        return "MTF"
    if section.kind == "book":
        return "BOOK"
    if section.kind == "council":
        return "COUNCIL"
    if section.kind == "level":
        return _clean(item.get("tier") or "LEVEL").upper()
    for key in CLASS_KEYS:
        value = _clean(item.get(key))
        if value:
            return value.upper()
    if section.kind in {"scp", "simple", "dimension_scp"}:
        for bullet in item.get("bullets", []):
            match = OBJECT_CLASS_RE.search(bullet)
            if match:
                return match.group(1).strip().upper()
    return "UNCLASSIFIED"


def _code_for(section: Section, item: dict[str, Any]) -> str:
    raw = _clean(item.get("code") or item.get("catalog") or item.get("id") or "")
    if section.kind in {"scp", "simple", "dimension_scp"}:
        raw = re.sub(r"^SCP-", "", raw, flags=re.I)
        return f"SCP-{raw}"
    return raw or "UNKNOWN"


def _title_for(section: Section, item: dict[str, Any]) -> str:
    title = _clean(item.get("title") or item.get("name"))
    if title:
        return title
    return _code_for(section, item)


STATUS_EN = {
    "AKTÍV": "ACTIVE",
    "ARCHIVÁLT": "ARCHIVED",
    "CSENDES": "SILENT",
    "DIGITÁLIS MÁSOLAT": "DIGITAL COPY",
    "DOKUMENTÁLT": "DOCUMENTED",
    "ELSZÖKÖTT": "ESCAPED",
    "FELTÖLTÉS ALATT": "RECHARGING",
    "FÖLÉRENDELT": "SUPERIOR",
    "HASZNÁLATBAN": "IN USE",
    "ISMERETLEN": "UNKNOWN",
    "JELÖLT": "MARKED",
    "KARANTÉNBAN": "QUARANTINED",
    "KARBANTARTVA": "MAINTAINED",
    "KIADTÁK": "RELEASED",
    "KUTATOTT": "RESEARCHED",
    "KÖLCSÖNZÖTT": "LOANED",
    "KÖLCSÖNÖZHETŐ": "AVAILABLE",
    "LEZÁRVA": "SEALED",
    "MEGFIGYELT": "OBSERVED",
    "MINŐSÍTETT": "CLASSIFIED",
    "NYITVA": "OPEN",
    "OFFLINE": "OFFLINE",
    "OLVASHATÓ": "READABLE",
    "RAKTÁRBAN": "STORED",
    "REGISZTRÁLT": "REGISTERED",
    "RESTAURÁLÁS ALATT": "UNDER RESTORATION",
    "RÖGZÍTETT": "RECORDED",
    "SEMLEGESÍTVE": "NEUTRALIZED",
    "STABIL": "STABLE",
    "SZERZŐDÉS ALATT": "UNDER CONTRACT",
    "TÁROLT": "CONTAINED",
    "VIZSGÁLT": "EXAMINED",
    "ZÁRT GYŰJTEMÉNY": "CLOSED COLLECTION",
    "ZÁRVA": "CLOSED",
    "ÁTSZERVEZÉS ALATT": "REORGANIZING",
}


def _status_for(item: dict[str, Any], section: Section) -> str:
    status = _clean(item.get("status"))
    if status:
        upper = status.upper()
        return STATUS_EN.get(upper, upper)
    if section.kind == "scp":
        return "ARCHIVED"
    if section.kind == "simple":
        return "CATALOG"
    if section.kind == "book":
        return "READABLE"
    return "REGISTERED"


def _split_bullet(text: str) -> tuple[str, str, str, str] | None:
    """Visszaadja: (hu_cím, en_cím, hu_szöveg, en_szöveg)."""
    raw = text.strip()
    if not raw:
        return None

    head = raw
    body = raw
    if " — HU:" in raw:
        head, body = raw.split(" — HU:", 1)
    elif " – HU:" in raw:
        head, body = raw.split(" – HU:", 1)
    elif ": " in raw:
        head, body = raw.split(": ", 1)

    hu_text = body.strip()
    en_text = hu_text
    if " | EN:" in hu_text:
        hu_text, en_text = hu_text.split(" | EN:", 1)
    elif " — EN:" in hu_text:
        hu_text, en_text = hu_text.split(" — EN:", 1)

    hu_title = head.strip()
    en_title = hu_title
    if " / " in head:
        hu_title, en_title = head.split(" / ", 1)
    hu_title = hu_title.replace(" — HU", "").strip(" -–—")
    en_title = en_title.replace(" (EN)", "").replace(" — HU", "").strip(" -–—")
    return hu_title, en_title, hu_text.strip(), en_text.strip()


def _main_sections(item: dict[str, Any]) -> tuple[str, str, str, list[RawSection], list[str]]:
    intro_hu = _clean(item.get("description"))
    intro_en = intro_hu
    quote = ""
    sections: list[RawSection] = []
    related: list[str] = []

    for bullet in item.get("bullets", []):
        parsed = _split_bullet(_clean(bullet))
        if not parsed:
            continue
        hu_title, en_title, hu_text, en_text = parsed
        key = hu_title.lower()
        if key.startswith("objektumosztály") or key.startswith("object class"):
            continue
        if key.startswith("leírás") or key.startswith("description"):
            intro_en = en_text or hu_text or intro_en
            continue
        if key.startswith("kapcsolódó") or key.startswith("related"):
            related.extend(SCP_REF_RE.findall(hu_text))
            continue
        if not hu_text and not en_text:
            continue
        sections.append(
            RawSection(
                label_hu=hu_title,
                label_en=en_title or hu_title,
                hu=hu_text,
                en=en_text,
            )
        )
    return intro_hu, intro_en, quote, sections, related


FIELD_SECTIONS = (
    ("role", "Role"),
    ("concept", "Concept"),
    ("mandate", "Mandate"),
    ("domain", "Domain"),
    ("effect", "Effect"),
    ("usage", "Usage"),
    ("containment", "Containment"),
    ("origin", "Origin"),
    ("summary", "Summary"),
    ("warning", "Warning"),
)

LIST_FIELDS = (
    ("abilities", "Abilities"),
    ("equipment", "Equipment"),
    ("benefits", "Benefits"),
    ("instructions", "Protocol"),
    ("contracts", "Contracts"),
    ("responsibilities", "Responsibilities"),
    ("related", "Related Documents"),
    ("explanation", "Explanation"),
)

META_KEYS = {
    "category": "Category",
    "danger_class": "Danger Class",
    "object_class": "Object Class",
    "dimension_class": "Dimension Class",
    "tier": "Tier",
    "rank": "Rank",
    "founded": "Founded",
    "strength": "Strength",
    "losses": "Losses",
    "clearance": "Clearance",
    "year": "Year",
    "author": "Author",
    "rarity": "Rarity",
    "shelf": "Shelf",
    "status": "Status",
}


def _generic_sections(item: dict[str, Any], section: Section) -> tuple[str, str, str, list[RawSection], list[str], str]:
    description = item.get("description")
    if not description and section.kind == "book":
        description = item.get("blurb")
    if isinstance(description, list):
        paragraphs = [_clean(paragraph) for paragraph in description if _clean(paragraph)]
    else:
        paragraphs = [_clean(description)] if _clean(description) else []

    intro_hu = paragraphs[0] if paragraphs else ""
    intro_en = intro_hu
    quote = _clean(item.get("quote")) or _clean(item.get("motto"))
    sections: list[RawSection] = []
    related: list[str] = list(item.get("related") or [])

    if len(paragraphs) > 1:
        sections.append(
            RawSection(
                label_hu="Documentation",
                label_en="Documentation",
                paragraphs_hu=paragraphs[1:],
                paragraphs_en=paragraphs[1:],
            )
        )

    for field_name, label in FIELD_SECTIONS:
        value = item.get(field_name)
        if not value:
            continue
        value_text = _clean(value)
        if not value_text or value_text == intro_hu:
            continue
        sections.append(
            RawSection(
                label_hu=label,
                label_en=label,
                hu=value_text,
                en=value_text,
            )
        )

    for field_name, label in LIST_FIELDS:
        values = item.get(field_name)
        if not values:
            continue
        if field_name == "operations":
            continue
        if isinstance(values, dict):
            rendered = [f"{key}: {_clean(val)}" for key, val in values.items()]
        elif isinstance(values, (list, tuple)):
            rendered = [_clean(value) for value in values if _clean(value)]
        else:
            rendered = [_clean(values)]
        if not rendered:
            continue
        if field_name == "related":
            related.extend(rendered)
            continue
        sections.append(
            RawSection(
                label_hu=label,
                label_en=label,
                paragraphs_hu=rendered,
                paragraphs_en=rendered,
                bullets=True,
            )
        )

    operations = item.get("operations")
    if operations:
        rendered_hu: list[str] = []
        for operation in operations:
            if isinstance(operation, dict):
                title = _clean(operation.get("title"))
                text = _clean(operation.get("text"))
                rendered_hu.append(f"{title} — {text}" if title else text)
            else:
                rendered_hu.append(_clean(operation))
        rendered_hu = [entry for entry in rendered_hu if entry]
        if rendered_hu:
            sections.append(
                RawSection(
                    label_hu="Operations",
                    label_en="Operations",
                    paragraphs_hu=rendered_hu,
                    paragraphs_en=rendered_hu,
                    bullets=True,
                )
            )

    if section.kind == "entity" and not sections:
        for field_name, label in (
            ("effect", "Effect"),
            ("usage", "Usage"),
            ("containment", "Containment"),
        ):
            value = _clean(item.get(field_name))
            if value:
                sections.append(RawSection(label, label, hu=value, en=value))

    if not intro_hu:
        for fallback in ("summary", "effect", "concept", "role", "explanation"):
            value = _clean(item.get(fallback))
            if value:
                intro_hu = intro_en = _sentences(value)
                break

    category = _clean(item.get("category") or item.get("dimension_class") or "")
    return intro_hu, intro_en, quote, sections, related, category


def _meta_for(section: Section, item: dict[str, Any], entry: Entry) -> list[tuple[str, str]]:
    meta: list[tuple[str, str]] = [
        ("ID", entry.code),
        ("Section", section.code),
        ("Class", entry.object_class),
        ("Series", entry.series),
        ("Status", entry.status),
        ("Site", entry.site),
        ("Clearance", f"{entry.clearance}. level"),
        ("Risk", "●" * entry.danger + "○" * (5 - entry.danger)),
        ("Checksum", entry.checksum),
        ("Updated", entry.stamp),
    ]
    for key, label in META_KEYS.items():
        value = _clean(item.get(key))
        if not value:
            continue
        if key in {"object_class", "danger_class"} and value.upper() == entry.object_class.upper():
            continue
        if any(label.lower() == existing[0].lower() for existing in meta):
            continue
        meta.append((label, value))
    return meta


def normalize(section: Section, item: dict[str, Any]) -> Entry:
    code = _code_for(section, item)
    title = _title_for(section, item)
    subtitle = _clean(item.get("alias"))
    if section.kind == "book":
        book_bits = [_clean(item.get("author")), _clean(item.get("year"))]
        subtitle = " · ".join(bit for bit in book_bits if bit)
    object_class = _object_class(section, item)
    status = _status_for(item, section)
    raw_id = _clean(item.get("id") or item.get("code") or item.get("catalog"))
    if section.kind in {"scp", "simple", "dimension_scp"}:
        series = _series_for_scp(raw_id)
    elif section.kind == "book":
        series = "ILLUMINATUS"
    else:
        series = section.code

    if section.kind in {"scp", "dimension_scp"}:
        intro_hu, intro_en, quote, raw_sections, related = _main_sections(item)
        category = ""
    else:
        intro_hu, intro_en, quote, raw_sections, related, category = _generic_sections(item, section)

    summary = _sentences(intro_hu or _clean(item.get("summary")) or _clean(item.get("effect")))
    if not summary:
        summary = f"{code} – {title}"

    danger = class_rank(object_class)
    if section.kind == "level":
        danger = 5
    clearance = min(5, max(1, danger if danger else 2))
    seed = _hash_int(f"{section.key}:{code}:{title}")
    site = _site_for(section, seed)
    checksum = _checksum(f"{section.key}:{code}:{title}")
    stamp = date(2026, (seed % 12) + 1, (seed % 27) + 1).isoformat()
    barcode_seed = seed
    signature = [0.5 + 0.34 * math.sin((seed % 997) / 41.0 + i * 0.55) + ((seed >> (i % 17)) % 100) / 900.0 for i in range(44)]
    related = _dedupe([ref for ref in related if ref and ref != code])
    quote = quote or ""

    entry = Entry(
        uid=f"{section.key}:{code}",
        section_key=section.key,
        code=code,
        title=title,
        subtitle=subtitle,
        object_class=object_class,
        status=status,
        series=series,
        summary=summary,
        intro_hu=intro_hu,
        intro_en=intro_en,
        quote=quote,
        raw_sections=raw_sections,
        related=related,
        meta=[],
        danger=danger,
        clearance=clearance,
        site=site,
        checksum=checksum,
        barcode_seed=barcode_seed,
        signature=signature,
        stamp=stamp,
        kind=section.kind,
        category=category,
        search_text="",
        raw=item,
    )
    entry.meta = _meta_for(section, item, entry)
    chunks = [
        entry.code,
        entry.title,
        entry.subtitle,
        entry.object_class,
        entry.status,
        entry.series,
        entry.site,
        entry.category,
        entry.summary,
        entry.intro_hu,
        entry.intro_en,
        " ".join(entry.related),
    ]
    for raw_section in entry.raw_sections:
        chunks.extend(
            [
                raw_section.label_hu,
                raw_section.label_en,
                raw_section.hu,
                raw_section.en,
                " ".join(raw_section.paragraphs_hu),
                " ".join(raw_section.paragraphs_en),
            ]
        )
    entry.search_text = " ".join(chunk for chunk in chunks if chunk).lower()
    return entry


def _dedupe(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            output.append(value)
    return output


# --------------------------------------------------------------------------- #
# Betöltő
# --------------------------------------------------------------------------- #


class ArchiveStore:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or archive_data_dir()
        self._cache: dict[str, list[Entry]] = {}
        self.loaded_at: dict[str, str] = {}
        self.error: str | None = None

    def load(self, key: str) -> list[Entry]:
        section = SECTION_BY_KEY[key]
        if key in self._cache:
            return self._cache[key]
        path = self.data_dir / section.file
        if not path.exists():
            self.error = f"Missing data file: {path}"
            entries = _fallback_entries(section)
        else:
            try:
                with path.open("r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                items = payload.get(section.collection, [])
                entries = [normalize(section, item) for item in items]
                self.error = None
            except Exception as exc:  # az archívum legyen használható hiba esetén is
                self.error = f"{path.name}: {exc}"
                entries = _fallback_entries(section)
        self._cache[key] = entries
        self.loaded_at[key] = date.today().isoformat()
        return entries

    def peek(self, key: str) -> list[Entry] | None:
        return self._cache.get(key)

    def invalidate(self, key: str | None = None) -> None:
        if key is None:
            self._cache.clear()
        else:
            self._cache.pop(key, None)

    def find(self, code: str, preferred_section: str | None = None) -> Entry | None:
        code_upper = code.upper().strip()
        if preferred_section:
            for entry in self._cache.get(preferred_section, []):
                if entry.code.upper() == code_upper:
                    return entry
        for section in SECTIONS:
            for entry in self._cache.get(section.key, []):
                if entry.code.upper() == code_upper:
                    return entry
        return None


def _fallback_entries(section: Section) -> list[Entry]:
    samples = {
        "SCP": [
            {
                "id": "001",
                "title": "A Különleges Entitet",
                "description": "Az SCP-001 a 12-es telephely elkülönített entitástárában őrzött jelenség. A dosszié szellemhivatkozásokat hagy maga után.",
                "bullets": [
                    "Objektumosztály / Object Class: Euclid",
                    "Tárolási eljárás / Special Containment Procedures — HU: Az SCP-001-et elkülönített entitástárban kell tartani. | EN: SCP-001 is kept in an isolated entity vault.",
                    "Viselkedés / Behavior — HU: A lánc tagjai egymásra mutatnak. | EN: The chain members point at each other.",
                ],
            },
            {
                "id": "002",
                "title": "A Vörös Szoba",
                "description": "Az SCP-002 egy vörös fényű szoba, amelynek falai lassan emlékeznek.",
                "bullets": ["Objektumosztály / Object Class: Keter"],
            },
        ]
    }
    items = samples.get(section.key, [])
    if not items:
        items = [
            {
                "code": f"{section.code}-001",
                "name": "Offline minta",
                "description": ["Az archívum adatfájlja nem érhető el. Ez egy helyi demonstrációs bejegyzés."],
                "danger_class": "Safe",
                "status": "Offline",
            }
        ]
    return [normalize(section, item) for item in items]
