![Dream Studio](pictures/title.png)

Dream Studio is a drawing program with a small neural net inside. You draw a rough face, or bring a picture, and the net redraws it as a screen of text: 80 characters across, 50 down, in the 16 colours of an old PC. It makes several versions at once. You pick one and carry on drawing on it.

![A bad drawing of a face, and five dreams of it](pictures/drawing.png)

You can use it at **[dreamstudio.wibandwob.com](https://dreamstudio.wibandwob.com)**. The nets, and the Python that steers them, run in your own browser, so the pictures you bring are not sent to a server. The first visit fetches about 60 MB, or 20 MB on a phone, which gets the smallest net.

It also runs on your own computer, where a script or an AI agent can use it.

## How to use it

1. Draw a face with the brush and the stamps (eyes, glasses, nose, mouth). Or press `H` for a head to start from, or paste a picture.
2. Press `D`. Each dream window treats your drawing its own way: one stays close, one breaks it into desktop windows, one changes the colours.
3. Click a dream to put it on the canvas. Paint on it, wipe a bit out or type words, then press `D` again. Only the parts you touched are dreamt again.
4. Press `S` to save a PNG. The menu on each dream can also save a GIF of it forming.

`?` lists all the keys.

![Glasses added to the Mona Lisa, then dreamt](pictures/glasses.png)

The colours can be changed at any time, on the drawing and on finished dreams. There are eight ready-made sets, four dials, and a button for surprises.

![A shouting face in purple, brown and yellow](pictures/colours.png)

You can have up to nine dream windows, each with its own way and its own net.

![The Mona Lisa and nine dreams of her](pictures/nine.png)

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/).

```
./dream up                 # starts it at http://127.0.0.1:8580 and opens the page
./dream help               # everything it can do
./dream picture me.jpg
./dream dream --wait
./dream look all --out all.png
./dream take 2
./dream save
```

The page and the command line share one desk, so you can watch a script draw. Saved dreams go to `~/Desktop/dreams`; set `DREAMS` to change that.

For AI agents, `./dream mcp` is an MCP server with the same commands:

```
claude mcp add dream-studio -- /path/to/dream-studio/dream mcp
```

There is also a plain HTTP API. `GET /api` lists the commands, and `POST /api/NAME` with JSON runs one. It only answers requests from the same computer.

## Build the website

```
python3 build.py           # writes ./site, a folder of plain files
python3 build.py serve     # the same, then serves it at http://127.0.0.1:8590
```

Any static host will do. `site/_headers` (read by Cloudflare Pages and Netlify) sets the two headers that let a browser use several processor cores. Browsers with WebGPU use the graphics chip: a dream takes about 5 seconds on a MacBook Air. Without one it takes longer, about 18 seconds on a four-core machine. iPhones, iPads and Safari before version 27 use the processor, because of [a bug in how Safari handles the graphics version of the library](https://webkit.org/b/304810).

Pyodide and ONNX Runtime Web are loaded from the jsDelivr CDN. If you type `@name`, your browser asks unavatar.io for that person's X picture.

## How it works

A net is given a screen with some or all of its cells hidden. It says how likely each colour and each character is in every hidden cell. The studio adds what you drew to those odds, draws lots, keeps some of the answers, hides the rest again, and repeats this about 14 times. So your drawing leans on the net but doesn't decide: every character you see was chosen by the net, apart from words you typed and parts you kept.

| Folder | What is in it |
|---|---|
| `studio/` | The Python: `think.py` dreams, `engine.py` turns a drawing into a request, `serve.py` is the desk and its commands, `here.py` runs the same desk in a browser |
| `page/` | The page, used by both versions |
| `web/` | What only the website needs: two web workers (the desk and the nets) and the link to them |
| `nets/` | The nets, as ONNX files |
| `tests/` | `python3 studio/test_studio.py` tries every command; `tests/web.js` does the same in a browser |

## The nets

There are four. `desks` is the newest and is used unless you choose another. They have between 3 and 12 million numbers each, small enough to run on a laptop.

They learned from screens of our own films and drawings made in [WibWob-DOS](https://github.com/j-greig/wibandwob-dos-tvision), a text-mode desktop. A few of those screens include ASCII art by other people, among them Joan Stark (jgs). We didn't check every screen for other people's work.

A net can repeat a small drawing it has seen. In a test of 72 dreams, one that started from an empty canvas contained a tower by Joan Stark, line for line, without her initials. If you publish a dream and recognise something in it, please credit whoever drew it.

## Credits

Made by James Greig and [Wib&Wob](https://wibandwob.com). The letters are from [GNU Unifont](https://unifoundry.com/unifont/) (SIL Open Font License 1.1). The paintings in the pictures above are in the public domain.

The code is under the [AGPL 3.0](LICENSE).
