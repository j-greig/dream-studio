#!/usr/bin/env python3
"""The website, as a folder of plain files: python3 build.py [OUT, default ./site]. Serve it from anywhere; web/_headers lets browsers use several cores.
To try it here: python3 build.py serve [PORT, default 8590]"""
import functools, hashlib, http.server, shutil, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SERVE = sys.argv[1:2] == ["serve"]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 and not SERVE else HERE / "site"
CODE = "colours engine faces fit here monodraw serve think".split()

# Browsers keep files for hours, and old ones must not meet new ones: everything but the page and the nets lives in a folder named after what is in it
code = sorted([*(HERE / "page").iterdir(), *(HERE / "web").iterdir(), *(HERE / f"studio/{n}.py" for n in CODE), *(HERE / "nets").glob("*.json")])
mark = hashlib.sha256(b"".join(f.name.encode() + f.read_bytes() for f in code if f.is_file())).hexdigest()[:10]
IN = OUT / "v" / mark
shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(HERE / "page", IN)
for f in (HERE / "web").iterdir():
    shutil.copy(f, OUT if f.name == "_headers" else IN)
for folder, files in (("studio", [HERE / f"studio/{n}.py" for n in CODE]), ("nets", (HERE / "nets").glob("*.json"))):
    (IN / folder).mkdir()
    for f in files:
        shutil.copy(f, IN / folder)
(OUT / "nets").mkdir()
for f in (HERE / "nets").glob("*.onnx"):
    shutil.copy(f, OUT / "nets")
page = (IN / "index.html").read_text().replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n<base href="/v/{mark}/">')
(IN / "index.html").unlink()
(OUT / "404.html").write_text("<!doctype html><title>Not here</title><p>Nothing here. <a href='/'>Dream Studio</a>\n")
card = {"og:title": "Dream Studio", "og:description": "Draw a rough face. Small neural nets in your browser dream it as a screen of text.", "og:image": "https://dreamstudio.wibandwob.com/title.png"}
page = page.replace("<title>", "".join(f'<meta property="{k}" content="{v}">\n' for k, v in card.items()) + f'<meta name="description" content="{card["og:description"]}">\n<meta name="twitter:card" content="summary_large_image">\n<title>')
shutil.copy(HERE / "pictures/title.png", OUT)
(OUT / "index.html").write_text(page.replace('<script src="studio.js">', '<script src="link.js"></script>\n<script src="studio.js">'))
print(OUT, f"{sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.0f} MB")


class Door(http.server.SimpleHTTPRequestHandler):
    def end_headers(s):
        for line in (HERE / "web/_headers").read_text().splitlines()[1:]:
            s.send_header(*line.strip().split(": ", 1))
        s.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(s, *a):
        pass


if SERVE:
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8590
    print(f"http://127.0.0.1:{port}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Door, directory=str(OUT))).serve_forever()
