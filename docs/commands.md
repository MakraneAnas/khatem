# Commands

How to run the site, rebuild everything it holds, and repeat the scores. From the repository's root, in PowerShell; on macOS or Linux, write `.venv/bin/python` for `.\.venv\Scripts\python`.

## What isn't in git

Three files are too big for git. They are with the [releases](https://github.com/MakraneAnas/khatem/releases):

| File | Unzip or put it in | What it's for |
|---|---|---|
| `site-data.zip` | `site/public/` | The library, the network and the sample photos: all the site needs. And the video |
| `catalogue.zip` | `research/`, as it is | The catalogue's drawings, to rebuild the library or train |
| `long-3h.pt` | `runs/long-3h/ident.pt` | The app's network before it is made smaller |

## The site

Node.js 22 or later, and `site-data.zip`.

```powershell
npm --prefix site install
npm --prefix site run dev              # http://localhost:5173
npm --prefix site test -- --run        # its tests; without --run, they rerun at each change
npm --prefix site run build            # into site/dist
npm --prefix site run preview          # the built site, http://localhost:4173
```

The built site is static files, and works from any folder of any file server. It doesn't work opened straight from the disk: browsers won't let such a page read its data.

**Without a connection.** After its first answer the built site works offline. It keeps these files in the browser:

| When | What | Size |
|---|---|---|
| on the first visit | the pages and the small sample photos | 0.4 MB |
| when the first photo is opened | the network and what runs it | 17.7 MB |
| after the first answer | all 1,335 patterns, the list to browse and the map | 7 MB |
| as they are opened | the results page, and the sample photos at their full size | 0.5 MB, and 0.7 to 1.9 MB each |

**Its pictures and its video.**

```powershell
node tools/pictures.mjs                # the icons, and the picture shown with a link to the site
npm --prefix site run build
node tools/video/record.mjs out        # out/khatem.mp4 and out/steps.jpg: the built site used by a script, filmed; about 80 seconds
blender -b --factory-startup -P tools/render.py -- pattern.glb picture.jpg --view front --size 1600x900   # any .glb file of the app
```

They need Microsoft Edge; the video also needs ffmpeg and Blender 4.2 or later, whose path goes in `$env:BLENDER`. The video belongs in `site/public/video/`, `steps.jpg` in `docs/media/`.

**Publishing it.** Set the address in `site/.env`, build, then push `site/dist` as the only commit of the `gh-pages` branch, which GitHub Pages serves:

```powershell
npm --prefix site run build
Remove-Item -Recurse -Force site/dist/.git -ErrorAction Ignore   # what the last time left: a build keeps it
git -C site/dist init -b gh-pages
git -C site/dist -c core.autocrlf=false add -A                   # each file as it is
git -C site/dist commit -m "The site"
git -C site/dist push --force https://github.com/MakraneAnas/khatem.git gh-pages
```

## The Python side

Python 3.12, and an NVIDIA graphics card to train or to run the off-the-shelf model.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest
```

`requirements.lock` lists the exact versions used. A test that needs the catalogue, the first network or a graphics card is skipped where it's missing, and says so. Tests marked `net` need the internet and run only with `-m net`.

### Repeat the scores

With `site-data.zip` in place:

```powershell
.\.venv\Scripts\python -m khatem.photos.published restore     # the 139 photos, from Wikimedia Commons: 144 MB, about 12 minutes
.\.venv\Scripts\python -m khatem.evaluate run --model phone --side validation   # the app's own files; no graphics card needed
.\.venv\Scripts\python -m khatem.evaluate run --model phone --side test --milestone again
.\.venv\Scripts\python -m khatem.evaluate table "runs/eval/*.json"
```

`restore` rebuilds `data/photos` from `research/photoset.json`, and stops if that folder has photos or labels of its own. The other models need `catalogue.zip` and a graphics card: `--model runs/long-3h/ident.pt` for the network on a computer, and `--model dinov2`, after `khatem.baseline refs`, for the off-the-shelf one, which it downloads.

### Rebuild everything

With `research/catalogue.zip` in place. What these commands make stays out of git: `data/`, `runs/`, and the site's data under `site/public/`.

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
.\.venv\Scripts\python -m khatem.evaluate run --model runs/long-3h/ident.pt --side validation   # it chooses the vote rule; needs data/photos, see above
.\.venv\Scripts\python -m khatem.phone export --run runs/long-3h   # the network and its settings for the site, in site/public/model
.\.venv\Scripts\python -m khatem.phone samples                # Home's five photos and their credits, in site/public/samples
.\.venv\Scripts\python -m khatem.results                      # the page "How well it works": numbers and pictures, from the reports in runs/
.\.venv\Scripts\python -m zipfile -c site-data.zip site/public/library site/public/model site/public/samples site/public/video   # the release file
```

**`train`** also takes `--off` and `--none`:
- `--off perspective,joints` leaves those fake-photo effects out. The effects are perspective, joints, relief, light, stains, shadow, edge, colour and blur.
- `--none 0.25` gives a quarter of each batch to walls that hold no library pattern. Their loss pulls the network's answer towards no pattern at all, so it can learn to say "not sure".

The pattern-free walls are a plain wall and simple grids. `fakes check-none` keeps only those whose tile shapes no library drawing has, and writes `data/maps/none.json`. On 11 December it kept the plain wall and bricks: the library holds a square grid (data5/J09D), a hexagon one (data136/F666) and a triangle one (data136/F33).

**`study`** asks which fake-photo effects help on real photos. It trains eleven runs of 30 minutes: the full recipe twice, with seeds 0 and 1, then each effect left out once. It scores them all on validation with the full run's vote rule, compares each with the full run photo by photo, and writes `runs/study/study.md`. The two full runs show how far two runs differ by chance alone. If the night is cut short, the same command finishes the study: a run with a network but no fake test is moved aside and trained again.

**`library site`** writes what the site reads: `index.json` for browsing, one file per pattern in `p/`, a 192-pixel thumbnail per pattern in `thumbs/`, `map.json`, the land outlines of the atlas, `CREDIT.txt`, and the pack: `patterns.bin`, every pattern file gzipped one after the other, with `patterns.json` to find each one. A phone keeps the pack, 6.6 MB, instead of 1,335 files. A pattern file holds the drawing's repeat cell, its colour groups, its tiles and its records, with the credit. A tile drawn twice is kept once, and one that crosses itself is cut there. A drawing that doesn't repeat (a panel, a border, a single rosette) keeps its whole drawing instead. Each record gets a point on the map from `src/khatem/gazetteer.csv`, typed by hand, when it names one of its places; otherwise it stays in the list only. `library site` takes the repeat cells from `data/library/cells.json` when it exists, and measures them itself otherwise.

**`phone export`** writes what the app recognises patterns with: the network as an ONNX file, its weights in 8 bits, gzipped, and `model.json`, its settings: the pattern ids, the crop recipe, the vote rule from the run's validation report, and the "not sure" threshold. The threshold comes from scoring validation through those same two files, so `evaluate run --model phone` scores what the app does: the photo kept at up to 4096 pixels, the frame brought down to 800, at most 3 crops of a size along each side. The export also writes `runs/phone/check.json`, Python's answer for every validation item, for the browser check (`site/check/`) to compare with.

**`phone samples`** copies Home's photos as they are, each with a 320-pixel thumbnail, and writes `samples.json`: the place, the frame, the pattern of the label, and the author and licence with their links. It prints what the app answers for each. They are five validation items, listed in `src/khatem/phone.py`: three that Khatem gets right, one that it gets wrong, and one whose pattern the library doesn't have. A test photo is refused.

**`results`** needs the final test's report, and the reports of the off-the-shelf model and of the study.

### Collect and label photos

These made the photo set. Run them in PowerShell: Git Bash can garble the accent in "Alcázar".

```powershell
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
.\.venv\Scripts\python -m khatem.photos.published write       # the set as it is published, in research/photoset.json
```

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

### Scoring

Test items are scored only at milestones, with `--side test --milestone <name>`.

Each report also measures "not sure". An item's score is the voted score of its best pattern, whatever number of crops the photo gives, and under a threshold the answer is "not sure". Validation sets the threshold: the one with the best mean of two shares, library items answered and items with no library pattern left unsure. The test reuses it. The table gives both shares of unsure answers: "not sure, with a pattern" should be low, and "not sure, without one" high. The reports of 15 December's test have no threshold, so both columns read n/a.
