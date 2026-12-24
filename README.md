# Khatem

**Which pattern is on this wall?** Khatem is a web app for your phone. You photograph a tiled wall and frame the pattern with four corners, and it finds the closest of 1,335 geometric patterns recorded around the Mediterranean. It shows where else that pattern was recorded, and gives you its exact drawing to recolour, cut or render. It all runs in the browser, so the photo never leaves your phone.

**[Try it](https://makraneanas.github.io/khatem/)**: it has sample photos, so you don't need a wall. Or **[watch it](https://makraneanas.github.io/khatem/video/khatem.mp4)**: 50 seconds.

![Four screens of the app: a wall framed with four corners, the closest patterns, the places and dates where the first one was recorded, and its drawing in new colours](docs/media/steps.jpg)

*Photo: [Attarine Madrasah, Fez](https://commons.wikimedia.org/wiki/File:%D9%85%D8%AF%D8%B1%D8%B3%D8%A9_%D8%A7%D9%84%D8%B9%D8%B7%D8%A7%D8%B1%D9%8A%D9%86%D8%8C_%D9%81%D8%A7%D8%B3_(18620).jpg), by Ideophagous, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).*

## How well it works

Khatem was tested on 47 tiled walls, in 44 photos of 11 buildings. It learned from none of them, and nothing was tuned on them. The right pattern was in its first five answers for 36.

| | right first | in the first five | in the first twenty |
|---|---|---|---|
| **Khatem, as it runs on a phone** | 25 (53%) | **36 (77%)** | 40 (85%) |
| DINOv2, a general image model, as it comes | 1 (2%) | 8 (17%) | 14 (30%) |

- **How sure is the 77%?** On other buildings of this kind it would probably fall between 54% and 91%. Eleven buildings can't say more.
- **When the library doesn't have the pattern,** Khatem said "Not sure" for 40 walls of 43. It also said so for 16 of the 48 it should know.
- **On a Pixel 9 Pro XL,** an answer takes about 2 seconds.

The app's page [How well it works](https://makraneanas.github.io/khatem/#/how) shows all the walls it missed. [docs/scores.md](docs/scores.md) has every number, the earlier ones included.

## How it works

1. **The drawings.** The [Tiling Database](https://tilingsearch.mit.edu/) holds exact drawings of patterns recorded on buildings. Khatem uses 1,335 Mediterranean ones, and finds the part of each that repeats, so that it can fill any size.
2. **Fake photos.** There were no labelled photos of these patterns to learn from, so the graphics card makes fake ones from the drawings during the training: new colours, joints, relief, light, stains, shadows, blur, and a slanted view.
3. **The network.** It's a small one, a ResNet-18 that already knew the everyday photos of ImageNet. It learned to tell the 1,335 patterns apart in three hours on a laptop, from fake photos only.
4. **The answer.** The app straightens the part you framed and cuts it into about 50 pieces of several sizes. Each piece votes for the patterns it looks like. When no pattern gets enough of the votes, the answer is "Not sure".
5. **On the phone.** The network is a 10 MB file. ONNX Runtime Web runs it on the phone's graphics chip, or on its processor. After the first answer, the app works without a connection.

## Make it

![A panel of glazed tiles set by hand: gold rosettes, green stars, and blue, black and white pieces around them](docs/media/render.jpg)

Every pattern can take new colours and any size, and be saved as:

- **an SVG drawing**, to print or edit;
- **a laser file**, with a closed path for each tile, in millimetres, that allows for the joint and for the width of the cut;
- **a Blender file** (.glb), with each tile a solid piece. The picture above is one of them, a pattern of the Mausoleum of Moulay Ismail in Meknes, rendered by [tools/render.py](tools/render.py).

## What it can't do

- **It's for tiles.** It reads carved stone, wood and plaster badly.
- **It only knows its library.** For a wall it can't name, you can keep the part you framed in the browser, with the date, the place and the five closest patterns, and take your saved walls with you as a zip.
- **Walls it has no record of are harder.** For 34 of the 47, the catalogue recorded the pattern in the photo's own building: 29 of those were in the first five. Of the other 13, 7 were.
- **It doesn't say where a pattern was invented.** A mark on the map is a place where the catalogue records it, and nothing more.

## Run it

You need [Node.js](https://nodejs.org/) 22 or later, and `site-data.zip` from the [releases](https://github.com/MakraneAnas/khatem/releases), unzipped in `site/public/`. Then:

```powershell
npm --prefix site install
npm --prefix site run dev
```

The app is at http://localhost:5173. [docs/commands.md](docs/commands.md) has the rest: the tests, the library, the training, and how to repeat the scores on the same photos.

| Folder | What's in it |
|---|---|
| `site/` | The app: TypeScript and Vite, no framework |
| `src/khatem/`, `tests/` | The Python side: drawings, fake photos, training (PyTorch, MLflow), scores, and the export to ONNX |
| `research/` | What came first, an atlas of the catalogue and its tables, and the list of labelled photos |
| `tools/` | The render, the video and the icons |

## Credits

**Drawings and records:** Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, [CC BY-NC-SA 2.0](https://creativecommons.org/licenses/by-nc-sa/2.0/). Everything made from them has the same terms, the trained network and the files you export included: name them, don't sell it, and share it under the same licence.

**Photos:** Wikimedia Commons, each under its own licence. [research/photoset.json](research/photoset.json) lists their authors and pages.

**Code:** Anas Makrane, [MIT licence](LICENSE). [LICENSE-DATA.md](LICENSE-DATA.md) says what covers the rest. The network runs with ONNX Runtime Web, by Microsoft, MIT licence.
