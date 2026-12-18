# SCP // ENTITY ARCHIVE — Kivy Terminal

Overdesigned "containment terminal" Kivy desktop application for the
`../scp-entitas-archivum` archive. The interface is deliberately dense:
monospace labels, classification strips, corner markers, radar, barcode,
technical grid lines, live system log — **33,049 records**, English UI.

## Features

- **Main archive and every section** – SCP (3,000), SCP-7K (4,000),
  SCP-DEVIL (5,300), SCP-ITEM (10,000), SCP-SHADOW (2,500, including 1,600
  Nightmares), SCP-GU (1,165), SCP-JJK (1,500 entities + 100 techniques),
  SCP-RELIC (100), SCP-JP (100), SCP-BEYOND (1,400 Beyond Keter anomalies),
  SCP-FIKA (200: 100 fikaAIDS + 100 FIKAaids), SCP-SITES (801: Site-0–Site-800),
  SCP-PC (500), MTF (200), GATES (100),
  ANOMALY (100), GHOUL (100), SINS (100), Illuminatus (1,472),
  Beyond Keter levels, Councils and Interdimensional SCPs.
- **Search and filtering** – instant text search, class chips and query tokens
  such as `class:keter`, `series:II` and `id:001`.
- **Dossier view** – document language EN/HU toggle, metadata grid, sectioned
  content, related documents, barcode, checksum and reading time. English is
  the default UI and document language; `Ctrl+L` switches document content.
- **Redaction mode** – masks site, clearance, checksum, date and risk values.
- **Large Inventory and sets** – dedicated **INVENTORY** screen with 256 slots.
  Any entry from any archive section can be added from the catalog (search and
  paging), or from a dossier via `INVENTORY+`. Custom sets can be saved by
  name, loaded and deleted; a few preset sets are also available. Inventory
  and custom sets are saved automatically to `inventory_sets.json`.
- **Live dashboard** – sector radar, oscilloscope, system log, random dossier,
  previous/next, open HTML version in browser.
- **System diagnostics** – section utilization, status cards, large radar, log.

## Running

The easiest way:

```bash
cd /home/mart/sdc1/scp-kivy
./run.sh
```

`run.sh` creates the `.venv` virtual environment if needed and installs Kivy
from `requirements.txt` if it is missing. The existing `.venv` was created with
`--system-site-packages`, so it uses the system Kivy 2.3.1. For a fully
isolated venv (if you have enough free space):

```bash
rm -rf .venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The `KivySCP.desktop` file in the project directory can also be used as a
desktop launcher (its `Exec` points to `/home/mart/sdc1/scp-kivy/run.sh`).

## Data

By default the app reads the neighbouring archive:

```text
../scp-entitas-archivum/data/*.json
```

The app also checks the parent directory and `/home/mart/scp-entitas-archivum/data`,
so it keeps working if the Kivy folder is moved.

Different data directory:

```bash
SCP_ARCHIVE_DATA=/path/to/data ./run.sh
```

If the data files are missing, the app still starts with a few built-in
samples.

Inventory and custom set storage defaults to:

```text
inventory_sets.json
```

Different storage file:

```bash
SCP_INVENTORY_FILE=/path/to/inventory_sets.json ./run.sh
```

## Keyboard Shortcuts

| Key | Action |
| --- | --- |
| `Ctrl+F` | Focus search field |
| `Ctrl+R` | Open a random dossier |
| `Ctrl+L` | Toggle document content EN/HU |
| `Ctrl+D` | Toggle redaction layer |
| `Ctrl+I` | Open the Inventory screen |
| `Esc` | Back to archive |
| `F1` | Help |
| `/` | Search (in archive) |
| `Enter` | Run search immediately |

## Developer Options

For screenshots and quick navigation:

```bash
.venv/bin/python app.py --section ITEM --screenshot /tmp/scp.png
.venv/bin/python app.py --detail SCP-001 --no-access --shot-delay 4.5 --screenshot /tmp/scp_detail.png
.venv/bin/python app.py --detail SCP-001 --redact --screenshot /tmp/scp_en.png
.venv/bin/python app.py --screen system --screenshot /tmp/scp_system.png
.venv/bin/python app.py --screen inventory --screenshot /tmp/scp_inventory.png
.venv/bin/python app.py --detail SCP-001 --bottom --screenshot /tmp/scp_bottom.png
```

- `--no-access`: skips the dossier access animation.
- `--shot-delay`: screenshot delay in seconds.
- `--bottom`: scrolls to the bottom before taking the screenshot.
- `--hungarian`: starts with Hungarian document content/labels instead of the
  default English UI.

## Files

- `app.py` – application, header, footer, navigation, overlays, shortcuts.
- `screens.py` – archive, dossier, system diagnostics, side rails.
- `widgets.py` – panels, buttons, radar, oscilloscope, barcode, ticker.
- `inventory.py` – large inventory, catalog, custom and preset sets.
- `data.py` – JSON loading, normalization, derived metadata, English UI labels.
- `theme.py` – colors, fonts, metrics.
- `inventory_sets.json` – local inventory and set save file (gitignored).
- `assets/icon.png` – window icon.

Fan-made project; unofficial SCP Foundation publication.
