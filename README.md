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

Plans 1, 1b, 2 and 3, in order. Everything they make stays out of git: `data/`, `runs/`, and the site's data under `site/public/`. Run the Commons commands in PowerShell: Git Bash can garble the accent in "Alcázar".

```powershell
.\.venv\Scripts\python -m khatem.maps                         # training maps for the 1,335 patterns
.\.venv\Scripts\python -m khatem.train --minutes 180 --name long-3h   # training, logged in MLflow
.\.venv\Scripts\python -m khatem.fakes check-none             # walls with no library pattern, checked against the 1,335 drawings
.\.venv\Scripts\python -m khatem.train --minutes 180 --name notsure-3h --none 0.25   # a quarter of each batch shows such walls
.\.venv\Scripts\python -m khatem.study --minutes 30           # the fake-photo study: 11 runs of 30 minutes, about 6 hours
.\.venv\Scripts\mlflow ui --backend-store-uri sqlite:///runs/mlflow.db
.\.venv\Scripts\python -m khatem.library                      # thumbnails and the browsing index
.\.venv\Scripts\python -m khatem.cells                        # repeat cells of the 1,335 drawings, into data/library/cells.json
.\.venv\Scripts\python -m khatem.library site                 # the site's data, in site/public/library
.\.venv\Scripts\python -m khatem.library pack                 # only its pack, every pattern in one file; `site` makes it too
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
.\.venv\Scripts\python -m khatem.phone export --run runs/long-3h   # the network and its settings for the site, in site/public/model
.\.venv\Scripts\python -m khatem.evaluate run --model phone --side validation   # scores the app's own files
.\.venv\Scripts\python -m khatem.phone samples                # the home page's five photos and their credits, in site/public/samples
```

`train` also takes `--off` and `--none`:
- `--off perspective,joints` leaves those fake-photo effects out. The effects are perspective, joints, relief, light, stains, shadow, edge, colour and blur.
- `--none 0.25` gives a quarter of each batch to walls that hold no library pattern. Their loss pulls the network's answer towards no pattern at all, so it can learn to say "not sure".

The pattern-free walls are a plain wall and simple grids. `fakes check-none` keeps only those whose tile shapes no library drawing has, and writes `data/maps/none.json`. On 11 December it kept the plain wall and bricks: the library holds a square grid (data5/J09D), a hexagon one (data136/F666) and a triangle one (data136/F33).

`study` asks which fake-photo effects help on real photos. It trains eleven runs of 30 minutes: the full recipe twice, with seeds 0 and 1, then each effect left out once. It scores them all on validation with the full run's vote rule, compares each with the full run item by item, and writes `runs/study/study.md`. The two full runs show how far two runs differ by chance alone. If the night is cut short, the same command finishes the study: a run with a network but no fake test is moved aside and trained again. Its results are under Scores.

`library site` writes what the site reads: `index.json` for browsing, one file per pattern in `p/`, a 192-pixel thumbnail per pattern in `thumbs/`, `map.json`, the land outlines of the atlas, and the pack: `patterns.bin`, every pattern file gzipped one after the other, with `patterns.json` to find each one. A phone keeps the pack, 6.6 MB, instead of 1,335 files. A pattern file holds the drawing's repeat cell, its colour groups, its tiles and its records, with the credit. A drawing that doesn't repeat (a panel, a border, a single rosette) keeps its whole drawing instead. Each record gets a point on the map from `src/khatem/gazetteer.csv`, typed by hand, when it names one of its places; otherwise it stays in the list only. `library site` takes the repeat cells from `data/library/cells.json` when it exists, and measures them itself otherwise.

`phone export` writes what the app recognises patterns with: the network as an ONNX file, its weights in 8 bits, gzipped, and `model.json`, its settings. Those are the pattern ids, the crop recipe, the vote rule from the run's validation report, and the "not sure" threshold. The threshold comes from scoring validation through those same two files, so `evaluate run --model phone` scores what the app does: the photo kept at up to 4096 pixels, the frame brought down to 800, at most 3 crops of a size along each side. The export also writes `runs/phone/check.json`, Python's answer for every validation item, for the browser check to compare with.

`phone samples` copies the home page's photos as they are, each with a 320-pixel thumbnail, and writes `samples.json`: the place, the frame, the pattern of the label, and the author and licence with their links. It prints what the app answers for each. They are five validation items, listed in `src/khatem/phone.py`: three that Khatem gets right, one that it gets wrong, and one whose pattern the library doesn't have. A test photo is refused.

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

Each report also measures "not sure". An item's score is the voted score of its best pattern, whatever number of crops the photo gives, and under a threshold the answer is "not sure". Validation sets the threshold: the one with the best mean of two shares, library items answered and items with no library pattern left unsure. The test reuses it. The table gives both shares of unsure answers: "not sure, with a pattern" should be low, and "not sure, without one" high. A week 1 validation report has no threshold, so a test report made from it has none either, and both columns read n/a.

## Scores

### Week 1 (test)

Three models were scored on the test side, once, on 15 December 2026, each with the vote rule from its validation run. The table covers the 47 tile items: 44 photos from 11 buildings, none of them on the validation side.

| model | right first | in the first five | in the first twenty |
|---|---|---|---|
| long-3h: 3 hours of training on fake photos | 53% (38% to 68%) | 83% (72% to 94%) | 87% (77% to 96%) |
| first: the research's network, 20 minutes on fake photos | 47% (32% to 60%) | 72% (60% to 85%) | 79% (66% to 89%) |
| DINOv2, off the shelf | 2% (0% to 6%) | 17% (6% to 28%) | 30% (17% to 43%) |

- **Against the target:** the right pattern in the first five for at least 3 in 4 tile photos. The long run has it for 39 of 47. Other walls could still fall under the target: photos of one building are alike, and when whole buildings are resampled the interval is 70% to 93%.
- **Against DINOv2:** the long run has 31 more items in its first five, and misses none that DINOv2 has (+66 points, +52 to +78 when buildings are resampled). Training on fake photos helps.
- **Against the first network:** the long run has 5 more and misses none that the first network has. That lead isn't settled (+11 points, 0 to +23 when buildings are resampled).

What this test can't say:
- It is smaller than planned: 48 items with a library pattern, not about 80. The 48th isn't tile.
- Each item is a pattern the labeller was sure of, so walls that are hard to recognise are missing.
- 41 of the 47 come from buildings the library documents. For 26, the library names the pattern in that very building, so its drawing may come from the same wall. Walls from elsewhere may be harder.
- The labels were made with DINOv2's suggestions and never with Khatem's network. If they favour a model, it's DINOv2.

### Week 2 (validation only)

**"Not sure".** Four models on the 24 validation items with a library pattern, and on the 30 without one:

| model | right first | in the first five | in the first twenty | not sure, with a pattern | not sure, without one |
|---|---|---|---|---|---|
| long-3h | 42% (25% to 62%) | 71% (50% to 88%) | 75% (58% to 92%) | 17% (4% to 33%) | 93% (83% to 100%) |
| notsure-3h | 46% (25% to 67%) | 75% (58% to 92%) | 88% (71% to 100%) | 21% (4% to 38%) | 73% (57% to 90%) |
| first | 38% (21% to 58%) | 67% (46% to 83%) | 79% (62% to 92%) | 17% (4% to 33%) | 43% (27% to 63%) |
| DINOv2 | 0% (0% to 0%) | 8% (0% to 21%) | 17% (4% to 29%) | 46% (29% to 67%) | 83% (70% to 97%) |

notsure-3h trained like long-3h, with a quarter of each batch on plain and brick walls. It was meant to be the best at staying unsure when there is no pattern, and it isn't: 22 of the 30, against 28 for long-3h. Without any threshold, and with one vote rule for both, an item with a pattern scores above one without it 79% of the time for notsure-3h and 92% for long-3h. Two study runs that differ only in their seed give 66% and 76% there, so part of the gap may be chance, but these fake walls show no gain.

Each threshold is set on the same items it is measured on, so all the "not sure" shares look better here than they will on new photos.

**The fake-photo study** of 12 December 2026, on the 24 validation items. Two full runs, different only in their seed, differ by +0.007 in MRR (-0.064 to +0.086):

| run | effect left out | fake photos right first | validation MRR | in the first five | against the full run |
|---|---|---|---|---|---|
| full | none | 89.7% | 0.498 | 15 of 24 | the reference |
| full-seed1 | none | 90.1% | 0.505 | 14 of 24 | +0.007 (-0.064 to +0.086) |
| no-perspective | perspective | 85.7% | 0.468 | 14 of 24 | -0.030 (-0.123 to +0.063) |
| no-joints | joints | 63.2% | 0.427 | 14 of 24 | -0.071 (-0.280 to +0.155) |
| no-relief | relief | 89.2% | 0.484 | 14 of 24 | -0.014 (-0.105 to +0.074) |
| no-light | light | 89.9% | 0.480 | 14 of 24 | -0.018 (-0.078 to +0.044) |
| no-stains | stains | 90.0% | 0.475 | 14 of 24 | -0.022 (-0.089 to +0.047) |
| no-shadow | shadow | 90.0% | 0.508 | 15 of 24 | +0.010 (-0.057 to +0.087) |
| no-edge | edge | 88.9% | 0.485 | 14 of 24 | -0.012 (-0.076 to +0.055) |
| no-colour | colour | 89.4% | 0.492 | 15 of 24 | -0.006 (-0.064 to +0.057) |
| no-blur | blur | 49.5% | 0.140 | 6 of 24 | -0.357 (-0.511 to -0.211) |

MRR is the mean reciprocal rank: an item counts 1 when its pattern comes first, 1/2 when second, and so on. The new fake photos carry all nine effects, whatever a run left out.

An effect counts only when leaving it out costs more than the gap between the two full runs and the interval stays below zero. Only blur does: without it, 6 items have their pattern in the first five instead of 15. For the other eight the study sees no difference. That doesn't make them useless, since 24 photos can only show a large effect. The fake photos don't settle it either: without joints, the network gets 63% of them right first instead of 90%, yet its loss on the real photos can't be told from zero. No effect does harm that the study can see, so the recipe keeps all nine.

**Repeat cells.** Of the 1,335 drawings, 1,150 repeat, so the site can fill any size with them. 110 are borders and 75 don't repeat: both are shown once, as drawn.

### Week 3 (validation only)

The site now recognises patterns itself, in the browser. long-3h is exported to ONNX with its weights in 8 bits (10.4 MB, gzipped) and runs on the phone's graphics chip, or on its processor. The photo never leaves the phone.

**Crops.** Before the export, three crop recipes were scored on validation, on 15 December 2026. "Above" is how often an item with a pattern scores higher than one without, before any threshold.

| recipe | crops, typically | right first, in five, in twenty (of 24) | above | not sure, with a pattern and without |
|---|---|---|---|---|
| A: seven sizes, at most 4 crops per side | 70 | 11, 18, 21 | 92% | 3 of 24, 27 of 30 |
| **B: seven sizes, at most 3 per side (the site's)** | 46 | 12, 16, 18 | 88% | 5 of 24, 27 of 30 |
| C: sizes .62, .37 and .21, at most 3 per side | 24 | 12, 16, 19 | 85% | 5 of 24, 28 of 30 |
| week 1's: at most 5 per side, the photo at 1600 px | 95 | 10, 17, 18 | 92% | 4 of 24, 28 of 30 |

A was the first choice. On a Pixel 9 Pro XL it took 3.1 s a photo, over the 3 seconds aimed for, so the site uses B, the next one down. With 24 items, most of these gaps could be chance.

**The phone pipeline**, scored with `evaluate run --model phone`, as the site runs it:

| model | right first | in the first five | in the first twenty | not sure, with a pattern | not sure, without one |
|---|---|---|---|---|---|
| phone, recipe B | 50% (29% to 71%) | 67% (50% to 83%) | 75% (58% to 92%) | 21% (8% to 38%) | 90% (77% to 100%) |

- **The 8-bit file against PyTorch:** the same first pattern on 53 of the 54 validation items, the same first five on 47.
- **The browser against Python:** 55 photos, the 54 validation items and one saved on its side with the tag that says so. The browser gives Python's first pattern and first five on every one: on the laptop, on its graphics chip and on its processor, and on the phone. "Not sure" differs once, for an item that scores exactly at the threshold.
- **On the phone:** a Pixel 9 Pro XL, in Chrome 159, on its graphics chip. Over the 55 photos, an answer took 1.8 s (median), 2.9 s at most. A camera photo of 2268 x 4032 pixels, 3.9 MB, opened in 0.3 s and was answered in 1.9 s. In the app, with a camera photo, one from the gallery and the phone on its side, answers took about 2 s, in airplane mode too.
- **What it downloads:** 17.7 MB before the first answer, the network and what runs it, then 7 MB of patterns (see "Without signal"). Over a USB cable, the first answer, downloads included, came after 6.7 s with recipe A.

These numbers are validation's, and the recipe and the threshold were chosen on it, so they look better here than they will on new photos.

## The site

The site is static files: there is no server, and nothing leaves the browser. It needs Node.js, and the site's data from `python -m khatem.library site`. From the repository root:

```powershell
npm --prefix site install
npm --prefix site run dev
npm --prefix site test
npm --prefix site run build
```

`dev` serves the site at http://localhost:5173. `test` runs its tests once with `-- --run`, or watches them without. `build` writes the site to `site/dist`. Any static file server can serve that folder, under any path (`npm --prefix site run preview` is one). Opened straight from the disk, the browser won't let the page read its data.

**Without signal.** After its first answer, the built site works without a connection. It keeps these files in the browser:

| When | What | Size |
|---|---|---|
| on the first visit | the pages and the small sample photos | 0.4 MB |
| when the first photo is opened | the network and what runs it | 17.7 MB |
| after the first answer | all 1,335 patterns, the list to browse and the map | 7 MB |
| as they are opened | the sample photos, at their full size | 0.7 to 1.9 MB each |

- Your own photos are never kept, and never sent.
- The patterns are not fetched ahead for a visitor who asked the browser to save data.
- On a very slow first visit, the network may come before the browser is ready to keep it. It is then fetched again after the first answer.
- A new version replaces only what changed: a new network doesn't fetch the patterns again. The pages of the version before stay until the next one, for a tab that is still open.
- The page itself comes from the network when it answers within three seconds, and from the phone otherwise.
- This needs a secure address: https, or localhost. `dev` keeps nothing, so try it with `build`, then `preview`, at http://localhost:4173.

Home asks for a photo of a geometric pattern on a tiled wall, or offers five sample photos to try, all from the validation side. On the next page, four corners frame the pattern, and [ Find ] straightens that part, cuts it into pieces and lets each piece vote. The matches page shows the closest patterns with their share of the votes, the part that was framed, and how many pieces were looked at in how long. When no drawing stands out, it says "Not sure". For a sample, it also says whether Khatem got it right. Each page has its own address, so the back button works. The network runs on the graphics chip when the browser has WebGPU and gives the processor's answers on 16 made images, and on the processor otherwise.

The browse page filters the 1,335 patterns by region, star, symmetry and text. A pattern's page shows its drawing repeated to fill a frame, or once as drawn when it doesn't repeat, and its passport: a map of the places where the catalogue records it, a timeline of the dated records, and the list of records. A mark is a record, not where the pattern was invented. The page also exports the pattern as an SVG file sized in centimetres, with its name, its catalogue page, the credit and the licence inside. A file of more than 60,000 tiles is refused.

## Credit

Pattern drawings and records: Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0. No commercial use. Anything built from them, the trained network included, is shared under the same terms.

The network runs in the browser with ONNX Runtime Web: Copyright (c) Microsoft Corporation, MIT License.
