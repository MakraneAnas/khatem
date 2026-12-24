# Scores

Every score of the project, the final one first, then the others week by week.

- **A wall** here is an openly licensed photo from Wikimedia Commons, or the part of one inside a frame of four corners, labelled by hand: its pattern, or that the library doesn't have it. There are 145 on 139 photos, 61 of them framed, listed in [research/photoset.json](../research/photoset.json).
- **Validation and test** never share a building. Every choice (crops, votes, the "not sure" threshold) was made on validation.
- **In brackets**: 95% intervals.

## The final test, 24 December 2026

The app's own files were scored, once, on the 47 tiled walls of the test side: 44 photos of 11 buildings. Nothing was tuned afterwards.

| | right first | in the first five | in the first twenty |
|---|---|---|---|
| **Khatem, as it runs on a phone** | 53% (35% to 70%) | **77%** (54% to 91%) | 85% (73% to 95%) |
| DINOv2, off the shelf | 2% (0% to 5%) | 17% (3% to 32%) | 30% (7% to 50%) |

These intervals redraw whole buildings, because photos of one building are alike. They are wider than those of the older tables below, which redraw single photos: by that method the first five would read 77% (64% to 87%).

- **Target:** the right pattern in the first five for at least 3 walls in 4. It has 36 of 47.
- **Against DINOv2:** 28 more walls in the first five, and none that only DINOv2 has (+60 points, +42 to +73).
- **On a computer,** with more crops of each photo, the same network has 39 of 47 in the first five (15 December, below). The app looks at fewer, to answer in under 3 seconds. That costs 3 walls.
- **"Not sure":** said for 40 of the 43 walls whose pattern the library doesn't have, and for 16 of the 48 whose pattern it has.
- **The 48th** isn't tiled, so the table leaves it out. Its pattern came first.

| Building | walls | right first | in the first five |
|---|---|---|---|
| Alhambra, Granada | 12 | 8 | 12 |
| Ben Youssef Madrasah, Marrakesh | 10 | 4 | 8 |
| Alcázar, Seville | 7 | 5 | 6 |
| Tomb of Moulay Ishmael, Meknes | 6 | 1 | 2 |
| Moulay Idriss Zaouia, Fez | 3 | 1 | 1 |
| Royal Palace, Fez | 3 | 3 | 3 |
| Glaoui Kasbah | 2 | 0 | 1 |
| Four others | 4 | 3 | 3 |

What this test can't say:

- **Walls from elsewhere are harder.** 44 of the 47 come from buildings the catalogue records. For 34, it records the pattern in that very building, so its drawing may come from the same wall: Khatem has 29 of those 34 in its first five, and 7 of the other 13.
- **Hard walls are missing.** Each label is a pattern the labeller was sure of.
- **It's small.** 47 walls, not the 80 or so that were planned: there are few openly licensed photos of tiled walls whose pattern the catalogue has.
- **The labels were found with help.** DINOv2 suggested patterns to look at; Khatem's network never did. If that favours one of them, it's DINOv2.
- **It's the second look at these walls.** They were first scored on 15 December. The app's network was one of the three scored then, and nothing was chosen from either score.

## Week 1: three models on the test side, 15 December 2026

Each model once, with the vote rule from its own validation run, on a computer.

| model | right first | in the first five | in the first twenty |
|---|---|---|---|
| long-3h: 3 hours of training on fake photos (the app's network) | 53% (38% to 68%) | 83% (72% to 94%) | 87% (77% to 96%) |
| first: the research's network, 20 minutes on fake photos | 47% (32% to 60%) | 72% (60% to 85%) | 79% (66% to 89%) |
| DINOv2, off the shelf | 2% (0% to 6%) | 17% (6% to 28%) | 30% (17% to 43%) |

- When whole buildings are redrawn, the long run's first five reads 83% (70% to 93%).
- **Against DINOv2:** the long run has 31 more walls in its first five, and misses none that DINOv2 has (+66 points, +52 to +78 by building). Training on fake photos helps.
- **Against the first network:** 5 more, and none missed that the first network has. That lead isn't settled (+11 points, 0 to +23 by building).

## Week 2: "not sure", and what each fake-photo effect is worth (validation only)

**"Not sure".** Four models on the 24 validation walls with a library pattern, and on the 30 without one:

| model | right first | in the first five | in the first twenty | not sure, with a pattern | not sure, without one |
|---|---|---|---|---|---|
| long-3h | 42% (25% to 62%) | 71% (50% to 88%) | 75% (58% to 92%) | 17% (4% to 33%) | 93% (83% to 100%) |
| notsure-3h | 46% (25% to 67%) | 75% (58% to 92%) | 88% (71% to 100%) | 21% (4% to 38%) | 73% (57% to 90%) |
| first | 38% (21% to 58%) | 67% (46% to 83%) | 79% (62% to 92%) | 17% (4% to 33%) | 43% (27% to 63%) |
| DINOv2 | 0% (0% to 0%) | 8% (0% to 21%) | 17% (4% to 29%) | 46% (29% to 67%) | 83% (70% to 97%) |

notsure-3h trained like long-3h, with a quarter of each batch on plain and brick walls. It was meant to be the best at staying unsure when there is no pattern, and it isn't: 22 of the 30, against 28 for long-3h. Without any threshold, and with one vote rule for both, a wall with a pattern scores above one without it 79% of the time for notsure-3h and 92% for long-3h. Two study runs that differ only in their seed give 66% and 76% there, so part of the gap may be chance, but these fake walls show no gain.

Each threshold is set on the same walls it is measured on, so all the "not sure" shares look better here than on new photos.

**The fake-photo study** of 12 December 2026: eleven networks, 30 minutes of training each, on the 24 validation walls. Two full runs, different only in their seed, differ by +0.007 in MRR (-0.064 to +0.086):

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

MRR is the mean reciprocal rank: a wall counts 1 when its pattern comes first, 1/2 when second, and so on. The new fake photos carry all nine effects, whatever a run left out.

An effect counts only when leaving it out costs more than the gap between the two full runs and the interval stays below zero. Only blur does: without it, 6 walls have their pattern in the first five instead of 15. For the other eight the study sees no difference. That doesn't make them useless, since 24 photos can only show a large effect. The fake photos don't settle it either: without joints, the network gets 63% of them right first instead of 90%, yet its loss on the real photos can't be told from zero. No effect does harm that the study can see, so the recipe keeps all nine.

**Repeat cells.** Of the 1,335 drawings, 1,150 repeat, so the site can fill any size with them. 110 are borders and 75 don't repeat: both are shown once, as drawn.

## Week 3: on the phone (validation only)

long-3h is exported to ONNX with its weights in 8 bits (10.4 MB, gzipped) and runs in the browser, on the phone's graphics chip or on its processor.

**Crops.** Before the export, three crop recipes were scored on validation, on 15 December 2026. "Above" is how often a wall with a pattern scores higher than one without, before any threshold.

| recipe | crops, typically | right first, in five, in twenty (of 24) | above | not sure, with a pattern and without |
|---|---|---|---|---|
| A: seven sizes, at most 4 crops per side | 70 | 11, 18, 21 | 92% | 3 of 24, 27 of 30 |
| **B: seven sizes, at most 3 per side (the site's)** | 46 | 12, 16, 18 | 88% | 5 of 24, 27 of 30 |
| C: sizes .62, .37 and .21, at most 3 per side | 24 | 12, 16, 19 | 85% | 5 of 24, 28 of 30 |
| week 1's: at most 5 per side, the photo at 1600 px | 95 | 10, 17, 18 | 92% | 4 of 24, 28 of 30 |

A was the first choice. On a Pixel 9 Pro XL it took 3.1 s a photo, over the 3 seconds aimed for, so the site uses B, the next one down. With 24 walls, most of these gaps could be chance.

**The app's files**, scored with `evaluate run --model phone`:

| model | right first | in the first five | in the first twenty | not sure, with a pattern | not sure, without one |
|---|---|---|---|---|---|
| phone, recipe B | 50% (29% to 71%) | 67% (50% to 83%) | 75% (58% to 92%) | 21% (8% to 38%) | 90% (77% to 100%) |

- **The 8-bit file against PyTorch:** the same first pattern on 53 of the 54 validation walls, the same first five on 47.
- **The browser against Python:** 55 photos, the 54 validation walls and one saved on its side with the tag that says so. The browser gives Python's first pattern and first five on every one: on the laptop, on its graphics chip and on its processor, and on the phone. "Not sure" differs once, for a wall that scores exactly at the threshold.
- **On the phone:** a Pixel 9 Pro XL, in Chrome 159, on its graphics chip. Over the 55 photos, an answer took 1.8 s (median), 2.9 s at most. A camera photo of 2268 x 4032 pixels, 3.9 MB, opened in 0.3 s and was answered in 1.9 s.
- **What it downloads:** 17.7 MB before the first answer, the network and what runs it, then 7 MB of patterns to work without a connection. Over a USB cable, the first answer, downloads included, came after 6.7 s with recipe A.

## The first test

Before all this, the first network was tried on photos from a published collection, which were under copyright, are deleted, and are used nowhere in Khatem: [research/README.md](../research/README.md). None of the scores above comes from them.
