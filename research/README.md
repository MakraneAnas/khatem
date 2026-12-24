# The pattern research

What came before the app: the catalogue read by machine, and the numbers of the Pattern Atlas (`atlas/index.html`, a page to open in a browser).

## What is here

| File | What it holds |
|---|---|
| `catalogue.zip` (74 MB, not in git: it's with the [releases](https://github.com/MakraneAnas/khatem/releases)) | The 2,938 pattern pages and 2,937 drawings of the Tiling Database, downloaded on 7 December 2026. Unzip it to get the `tiling` folder the scripts ask for, and spare MIT's server. |
| `data/patterns.csv` | One row per pattern: symmetry, star types and angles, tile shapes. |
| `data/sightings.csv` | One row per reference, as the catalogue writes it: place, source, date. |
| `data/located.csv` | The references I could place, with country, culture and 20 corrected dates. |
| `data/groups.json` | The 1,367 Mediterranean patterns, where each is recorded, and whether its drawing is usable. |
| `data/geometry.csv` | Tile counts per drawing, and which drawings the three-grid generator can reproduce. |
| `photoset.json` | The app's own photo set: which pattern is on which openly licensed photo. The scores in [docs/scores.md](../docs/scores.md) come from it, not from the first test below. |
| `data/real_photo_test.json` | The first recognition test, photo by photo: right answer, rank, first five guesses. |
| `data/material.json`, `data/by_material.json` | My tile or carved label for each photo, and the scores per group. |
| `model/ident.pt` (not in git) | The network from that test: ResNet-18, 1,335 patterns, 20 minutes of training. |

## Which script gives which number

| Number | Script |
|---|---|
| 2,938 patterns, 5,305 references | `parse_tilings.py` |
| Countries, cultures, dates | `classify.py` |
| 1,367 Mediterranean patterns, 1,335 usable | `make_maps2.py`, then `groups.py` |
| Star table, west or east from geometry alone | `families.py` |
| Estimate of the patterns nobody has published | `missing.py` |
| How much of a new book we would already have | `known_rate.py` |
| 2 of 2,937 drawings from the three-grid generator | `match_generator.py` |
| Recognition test | `train_fast.py`, then `test_real.py` |

Each script says how to run it in its first lines. For example, from this folder:

```powershell
python scripts/known_rate.py data
```

They need `pandas`, `scikit-learn`, `opencv-python`, `pillow` and `pypdf`. The last two scripts also need `torch` and `torchvision` with a graphics card.

`build_atlas.py` made the page, and `by_material.py` split the photo scores. Both expect the folders I worked in, so change the paths at their top first.

## What is not here

The photos of that first test. They are by David Wade (patterninislamicart.com) and under copyright. They served for one private test and were deleted. No photo, label or score of the app comes from them.

## Licence

The drawings and records are from the Tiling Database, created by Brian Wichmann and kept by MIT Libraries with the Aga Khan Documentation Center, under CC BY-NC-SA 2.0. Credit it, don't sell it, and share what you make from it under the same licence. See [LICENSE-DATA.md](../LICENSE-DATA.md).
