# Khatem

Khatem is a web app for your phone. You photograph a geometric pattern on a wall, mostly zellige, and Khatem shows which of the 1,335 known Mediterranean patterns look most like it. You pick the right one. Khatem then shows where else, and when, that pattern is recorded, and gives you its exact drawing to recolour and export. It all runs in the browser, so the photo never leaves the phone.

The design is in [docs/superpowers/specs/2026-12-09-khatem-design.md](docs/superpowers/specs/2026-12-09-khatem-design.md) and the build plans in [docs/superpowers/plans/](docs/superpowers/plans/). The research behind it, with its data and the first network, is in [research/](research/README.md).

## Setup

Windows, Python 3.12 and an NVIDIA graphics card. From the repository root, in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest
```

`requirements.lock` lists the exact versions used. Tests marked `gpu` need the graphics card; tests marked `net` need the internet and are skipped unless you ask for them with `-m net`.

## Commands

Plans 1, 1b and 2, in order. Everything they make goes to `data/` and `runs/`, which stay out of git. Run the Commons commands in PowerShell: Git Bash can garble the accent in "Alcázar".

```powershell
.\.venv\Scripts\python -m khatem.maps                         # training maps for the 1,335 patterns
.\.venv\Scripts\python -m khatem.train --minutes 180 --name long-3h   # training, logged in MLflow
.\.venv\Scripts\python -m khatem.fakes check-none             # walls with no library pattern, checked against the 1,335 drawings
.\.venv\Scripts\python -m khatem.train --minutes 180 --name notsure-3h --none 0.25   # a quarter of each batch shows such walls
.\.venv\Scripts\mlflow ui --backend-store-uri sqlite:///runs/mlflow.db
.\.venv\Scripts\python -m khatem.library                      # thumbnails and the browsing index
.\.venv\Scripts\python -m khatem.cells                        # repeat cells of the 1,335 drawings, into data/library/cells.json
.\.venv\Scripts\python -m khatem.library site                 # the site's data, in site/public/library
.\.venv\Scripts\python -m khatem.photos.commons collect --category Zellij --depth 2
# the second pass: tile photos of documented buildings
.\.venv\Scripts\python -m khatem.photos.commons collect --depth 0 --category "Bou Inania Madrasa, Fes" --category "Main courtyard of the Bou Inania Madrasa, Fes" --category "Prayer hall of the Bou Inania Madrasa, Fes" --category "Lateral chambers of the Bou Inania Madrasa, Fes" --category "Mihrab of the Bou Inania Madrasa, Fes" --category "Main entrance of the Bou Inania Madrasa, Fes" --category "Vestibule of the Bou Inania Madrasa, Fes" --category "Azulejos in the Alcázar of Seville" --category "Azulejos alicatados in the Alcázar of Seville"
.\.venv\Scripts\python -m khatem.photos.commons collect --depth 1 --category "Mausoleum of Moulay Ismail" --category "Zellij in Meknes" --category "Azulejos in the Alhambra" --category "Zellij in Fez"
.\.venv\Scripts\python -m khatem.photos.commons download      # openly licensed photos, with author and licence; never prints or paintings
.\.venv\Scripts\python -m khatem.photos.commons mark          # near-duplicates and unusable photos among those on disk; fetches nothing
.\.venv\Scripts\python -m khatem.baseline refs                # the off-the-shelf model's references
.\.venv\Scripts\python -m khatem.baseline suggest             # its 20 suggestions for each photo
.\.venv\Scripts\python -m khatem.photos.label_server --port 8766   # the labelling page, http://localhost:8766
.\.venv\Scripts\python -m khatem.photos.split                 # the photo set: items, split by building
.\.venv\Scripts\python -m khatem.evaluate run --model runs/long-3h/ident.pt --side validation
.\.venv\Scripts\python -m khatem.evaluate table "runs/eval/*-validation.json"
```

`train` also takes `--off` and `--none`:
- `--off perspective,joints` leaves those fake-photo effects out. The effects are perspective, joints, relief, light, stains, shadow, edge, colour and blur.
- `--none 0.25` gives a quarter of each batch to walls that hold no library pattern. Their loss pulls the network's answer towards no pattern at all, so it can learn to say "not sure".

The pattern-free walls are a plain wall and simple grids. `fakes check-none` keeps only those whose tile shapes no library drawing has, and writes `data/maps/none.json`. On 11 December it kept the plain wall and bricks: the library holds a square grid (data5/J09D), a hexagon one (data136/F666) and a triangle one (data136/F33).

`library site` writes what the site reads: `index.json` for browsing, one file per pattern in `p/`, a 192-pixel thumbnail per pattern in `thumbs/`, and `map.json`, the land outlines of the atlas. A pattern file holds the drawing's repeat cell, its colour groups, its tiles and its records, with the credit. A drawing that doesn't repeat (a panel, a border, a single rosette) keeps its whole drawing instead. Each record gets a point on the map from `src/khatem/gazetteer.csv`, typed by hand, when it names one of its places; otherwise it stays in the list only. `library site` takes the repeat cells from `data/library/cells.json` when it exists, and measures them itself otherwise.

The label server also takes `--photos DIR` (default `data/photos`: the candidates, the photos and `labels.jsonl`) and `--library DIR` (default `data/library`: the thumbnails and the index).

On the labelling page, a test item is a frame: click the four corners of one pattern, in any order. The page shows the frame straightened, keeping its own proportions, which is what gets scored. One photo can hold several items. Without a frame, a label covers the whole photo, as item 0. Click an item's chip to relabel it.

| Key | Action |
|---|---|
| Enter | In the library, with the patterns picked |
| N | Not in the library |
| U | Unsure |
| D | Skip the item opened from its chip |
| X | No pattern on this photo (only while it has no items) |
| S | Next photo |
| B | Back to the photo before |
| Z | Zoom the photo |
| Esc | Clear the frame |

`split` and `evaluate` work on these items. The last label of each item wins. At most three items share one list of patterns, and at most twelve come from one building, its library items first: the page's count next to the building counts those. All items of one building stay on one side of the split. Validation gets about a third of the library items, and each framed item is scored on its straightened patch.

`data/photos/sides.json` holds two things:
- `same_as` gives another name of one building, such as `"Mausoleum of Moulay Ismail": "Tomb of Moulay Ishmael, Meknes"`. Add one when a building appears under two names: its items then share one twelve and one side.
- `sides` is written by the first score. From then on, each building keeps its side. `evaluate` refuses a photo set that moves one: run `split` again.

Test items are scored only at milestones, with `--side test --milestone <name>`.

Each report also measures "not sure". An item's score is the voted score of its best pattern, and under a threshold the answer is "not sure". Validation sets the threshold: the one with the best mean of two shares, library items answered and items with no library pattern left unsure. The test reuses it. The table gives both shares of unsure answers: "not sure, with a pattern" should be low, and "not sure, without one" high. A week 1 validation report has no threshold, so a test report made from it has none either, and both columns read n/a.

## The site

The site is static files: there is no server, and nothing leaves the browser. It needs Node.js, and the site's data from `python -m khatem.library site`. From the repository root:

```powershell
npm --prefix site install
npm --prefix site run dev
npm --prefix site test
npm --prefix site run build
```

`dev` serves the site at http://localhost:5173. `test` runs its tests once with `-- --run`, or watches them without. `build` writes the site to `site/dist`. Any static file server can serve that folder, under any path (`npm --prefix site run preview` is one). Opened straight from the disk, the browser won't let the page read its data.

The browse page filters the 1,335 patterns by region, star, symmetry and text. A pattern's page shows its drawing repeated to fill a frame, or once as drawn when it doesn't repeat, and its passport: a map of the places where the catalogue records it, a timeline of the dated records, and the list of records. A mark is a record, not where the pattern was invented. The page also exports the pattern as an SVG file sized in centimetres, with its name, its catalogue page, the credit and the licence inside. A file of more than 60,000 tiles is refused.

## Credit

Pattern drawings and records: Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0. No commercial use. Anything built from them, the trained network included, is shared under the same terms.
