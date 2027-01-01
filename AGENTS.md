# Dream Studio: notes for agents

For an agent that changes this repo, or draws with it. `README.md` says what the studio is and how a person uses it. Commands here were run on 1 January 2027.

## Draw with it

- `./dream up --no-open`, then `./dream help` for every command, `./dream help paint` for one. It needs `uv`. `./dream down` stops it.
- A round: `./dream picture me.jpg`, `./dream dream --wait`, `./dream look all --out all.png`, `./dream take 2`, `./dream wipe --at 30 20 50 30`, `./dream dream --wait`, `./dream save`.
- Look at the PNG from `look` before you choose. Words in a dream are nonsense; words you place with `./dream words` stay as typed.
- A person may be using the same desk. Run `./dream state` first. Never open tabs or windows on somebody's computer to test: use `--no-open`.
- For a desk of your own, set another port and save folder: `DREAM_PORT=8599 DREAMS=/tmp/dreams ./dream up --no-open`. Set both for every later command too.
- The same sketch, way, dials, net and seed give the same dream. `./dream again FILE` checks a saved one.

## How a dream is made

1. `studio/engine.py`, `job()`: turns the sketch, the way and the dials into a recipe, which is a plain dictionary.
2. `studio/think.py`, `dream()`: starts with every cell hidden. In each of about 14 passes the net gives odds for the colour, then for the character, of each hidden cell; the
   studio adds its leanings, draws lots, keeps some cells and hides the rest again. Then it dreams the 400 least likely cells again, twice.
3. `studio/fit.py`: how a picture leans on the odds, at 160 x 100 dots, four to a cell.

A net is two files: `NAME.onnx` (characters and colours in; what it saw and the odds for 256 colours out) and `NAME.ch.onnx` (the odds for the characters, once the
colours are chosen). `NAME.json` lists its 526 characters. Colour number = paper x 16 + ink. The character number 526 and the colour number 256 mean "hidden".

All steering is added to the odds, never to the inside of the net:

| dial or recipe key | what it does |
|---|---|
| `wild`, `hc` | heat of the colours, .88 at the start |
| `babble`, `hh` | heat of the characters, .6 at the start |
| `full`, `guide` | push away from the older net `bigger`: fuller screens, titled windows. 1.1 at the start. Only `desks` and `beings` use it |
| `hold`, and `map`, `paint`, `fine` in a recipe | how hard the sketch leans |
| `care`, `passes` | passes over the screen |

- Small things (eyes, mouths) need about twice the push of large ones, or they dissolve. `stamp()` in `engine.py` does this.
- The nets have a middle layer of 13 rows by 20 columns where every square looks at every other. It is inside the ONNX files and can't be reached from here.

## Change it

- A command is one method marked `@verb` in `studio/serve.py`. Page, shell, HTTP and MCP all take its arguments and help from there.
- The website runs the same Python in the browser (Pyodide). `studio/here.py` is its desk, `web/dreamer.js` runs the nets, `web/desk.js` is the worker between them.
- A new file in `studio/` must be added in two places: `CODE` in `build.py`, and the list in `web/where.js`. A new net goes in `web/where.js`, and in `NETS` and `ABOUT` in `studio/engine.py`.
- Nets come ready-made; the code that teaches and exports them is not here. Only the four in `nets/` may be in this repo. Ask James before adding another net, or a picture of a real person.
- Dreams use exactly the 16 EGA colours and the 8 x 16 letters in `page/atlas.json`. Draw cells with `engine.picture()`.

## Test

- `uv run --with onnxruntime --with numpy --with pillow --with 'opencv-python-headless<5' python3 studio/test_studio.py`: every command, 70 checks, a minute and a half on four cores.
- Website: `python3 build.py serve &`, then `node tests/web.js pictures/glasses.png` (every button) and `node tests/speed.js` (times). Both need Playwright.
- Neither test covers a real phone or Safari. Say so when a change could matter there.

## Put it online

- Live at https://dreamstudio.wibandwob.com, on Cloudflare Pages. A merge here does not put it online.
- From a clean, current `main`: `python3 build.py`, then `wrangler pages deploy site --project-name dream-studio`. It needs James's Cloudflare login.
- To see if the live site is this code, compare the `/v/…/` name: `curl -s https://dreamstudio.wibandwob.com | grep -o '/v/[0-9a-f]*' | head -1` with the same search in `site/index.html`.

## Traps

- **Phones run out of memory and the page dies.** They get only the `small` net, one at a time, on the processor, without OpenCV, so no face is found in a picture there.
  Keep any step that handles all 4,000 cells at once small: `fit.py` works through 200 at a time because a picture once took 1.6 GB.
- **Safari 26 fills its memory** with the graphics version of ONNX Runtime ([webkit.org/b/304810](https://webkit.org/b/304810)). `web/dreamer.js` keeps it, and every iPhone and iPad, on the processor.
- The site needs the two headers in `web/_headers`. Without them the nets use one processor core and are much slower.
- ONNX Runtime Web has no `LogSoftmax` on the graphics chip, so these nets spell it out. A net exported the usual way falls back to the processor.
- Browsers keep the nets in a cache named `nets-2` (`web/dreamer.js`). When a net changes under the same name, change that name, or visitors keep the old one.
- A seed gives another dream here than in the PyTorch tools, because the chance is drawn differently. Keep a dream's own saved recipe.
- The nets can repeat a small drawing they learned from, without its maker's initials. Look for that before anything is published.
- A port that is already taken makes `dream` talk to the studio that is there, perhaps somebody else's.
