# SCP // ENTITÁSARCHÍVUM — Kivy terminál

Túltervezett, „containment terminal” hangulatú Kivy-asztalapplikáció a
`../scp-entitas-archivum` archívumhoz. A dizájn szándékosan sűrű:
monospace címkék, osztályozósávok, sarokjelölők, radar, barcode,
műszaki rácsvonalak, élő rendszernapló, 30 298 bejegyzés.

## Mit tud?

- **Főarchívum és minden szekció** – SCP (3 000), SCP-7K (4 000), SCP-DEVIL
  (5 300), SCP-ITEM (10 000), SCP-SHADOW (2 200, ebből 1 300 Nightmare),
  SCP-GU (1165), SCP-JJK (1 500 entitás + 100 átoktechnika), SCP-RELIC (100),
  SCP-JP (100), SCP-PC (500), MTF (150), GATES, ANOMALY, GHOUL, SINS, Illuminatus, Keter feletti szintek, Tanácsok,
  Interdimidri és a dimenziós SCP-k.
- **Keresés és szűrés** – azonnali szöveges keresés, osztálychipek,
  `class:keter`, `series:II`, `id:001` típusú keresőtokenek.
- **Dossziénézet** – magyar/angol dokumentumnyelv-váltás, metaadat-rács,
  szekciókra bontott tartalom, kapcsolódó dokumentumok, barcode,
  ellenőrzőösszeg, olvasási idő.
- **Redakciós mód** – a telephely, engedély, checksum és dátum maszkolása.
- **Nagy Inventory és szettek** – külön **INVENTORY** képernyő 256 hellyel.
  A katalógusból bármelyik szekció bármelyik bejegyzése betehető
  (kereséssel és lapozással), a dossziékból az `INVENTORY+` gombbal is.
  A saját szettek névvel menthetők, betölthetők és törölhetők; mellettük
  néhány előre beállított szett is elérhető. Az inventory és a saját szettek
  automatikusan mentődnek az `inventory_sets.json` fájlba.
- **Élő műszerfal** – szektorradar, oszcilloszkóp, rendszernapló,
  véletlen dosszié, előző/következő, HTML-megnyitás böngészőben.
- **Rendszerdiagnosztika** – szekciókihasználtság, állapotkártyák,
  nagy radar, napló.

## Indítás

A legegyszerűbb indítás:

```bash
cd /home/mart/scp-kivy
./run.sh
```

A `run.sh` szükség esetén létrehozza a `.venv` virtuális környezetet, és ha
nincs benne Kivy, telepíti a `requirements.txt` alapján. A meglévő `.venv`
`--system-site-packages` módban készült, így a gépen már meglévő Kivy 2.3.1-et
használja. Teljesen izolált venvhez (ha van szabad hely):

```bash
rm -rf .venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

A projekt mappájában található `KivySCP.desktop` fájl használható asztali
indítóként is (az `Exec` a helyi `/home/mart/scp-kivy/run.sh` útvonalra mutat).

## Adatok

Az app alapból a szomszédos archívumot olvassa:

```text
../scp-entitas-archivum/data/*.json
```

Másik adatmappa:

```bash
SCP_ARCHIVE_DATA=/út/az/adatokhoz ./run.sh
```

Ha az adatok nem találhatók, az app néhány beépített mintával is elindul.

Az inventory és a saját szettek mentési helye alapból:

```text
inventory_sets.json
```

Másik mentési fájl:

```bash
SCP_INVENTORY_FILE=/út/inventory_sets.json ./run.sh
```

## Gyorsbillentyűk

| Billentyű | Művelet |
| --- | --- |
| `Ctrl+F` | Keresőmező fókuszálása |
| `Ctrl+R` | Véletlen dosszié |
| `Ctrl+L` | Dokumentum nyelve HU/EN |
| `Ctrl+D` | Redakció be/ki |
| `Ctrl+I` | Inventory képernyő megnyitása |
| `Esc` | Vissza az archívumba |
| `F1` | Súgó |
| `/` | Keresés (archívumban) |
| `Enter` | Keresés azonnali futtatása |

## Fejlesztői kapcsolók

A képernyőképek készítéséhez:

```bash
.venv/bin/python app.py --section ITEM --screenshot /tmp/scp.png
.venv/bin/python app.py --detail SCP-001 --no-access --shot-delay 4.5 --screenshot /tmp/scp_detail.png
.venv/bin/python app.py --detail SCP-001 --english --redact --screenshot /tmp/scp_en.png
.venv/bin/python app.py --screen system --screenshot /tmp/scp_system.png
.venv/bin/python app.py --detail SCP-001 --bottom --screenshot /tmp/scp_bottom.png
```

- `--no-access`: kihagyja a dossziényitási animációt.
- `--shot-delay`: képkészítés késleltetése másodpercben.
- `--bottom`: a nézet aljára görgetés a kép előtt.

## Fájlok

- `app.py` – alkalmazás, fejléc, lábléc, navigáció, overlay-ek.
- `screens.py` – archívum, dosszié, rendszerdiagnosztika, oldalsávok.
- `widgets.py` – panelek, gombok, radar, oszcilloszkóp, barcode, ticker.
- `data.py` – JSON-betöltés, normalizálás, származtatott metaadatok.
- `inventory.py` – nagy inventory, katalógus, saját és előre beállított szettek.
- `theme.py` – színek, fontok, metrikák.
- `inventory_sets.json` – a helyi inventory- és szettmentés (gitignore-olva).
- `assets/icon.png` – ablakikon.

Fan-made projekt; nem hivatalos SCP Foundation-kiadvány.
