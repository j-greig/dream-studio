"""What the studio asks of the nets. No server and no page in here.

A sketch is what you ask for: colours painted on the 80 x 50 screen, windows, words. A dream is what the net makes of it: it picks every cell but
the words and the cells you keep. A way is how the sketch is put to the net. A job is everything one dream needs, so it can be dreamt again.
"""
import base64, io, json, re, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageOps
import faces
from fit import EL, Eye, QUARTERS, lab, numbers

HERE = Path(__file__).resolve().parent
W, H = 80, 50
NAMES = ["black", "blue", "green", "teal", "red", "purple", "brown", "grey", "darkgrey", "periwinkle", "lime", "cyan", "salmon", "pink", "yellow", "white"]
EGA = np.array([(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170), (85, 85, 85), (85, 85, 255),
                (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)], "u1")
NETS = ("desks", "beings", "bigger", "small")
ABOUT = {"desks": "the newest and best, full of windows", "beings": "knows our creatures best", "bigger": "the one before: darker, looser", "small": "the first one, rougher"}
WAYS = {
    "close": "keeps to what you drew",
    "windows": "breaks it into desk windows",
    "odd": "your shapes, other colours",
    "loose": "takes a hint, wanders off",
    "mirror": "left and right halves answer each other",
}
DIALS = {  # name: [lowest, highest, at the start, what it does]
    "hold": [.2, 2.4, 1., "how hard your sketch leans on the net"],
    "wild": [.4, 1.5, .88, "how strange its colours may be"],
    "babble": [.2, 1.3, .6, "how strange its letters may be"],
    "full": [0., 2.2, 1.1, "how full of windows: the push away from the older net"],
    "care": [4, 30, 14, "passes over the screen: more is slower and tidier"],
}


# ---- pictures of screens

_A = {}


def atlas():
    """{code: 16 bytes}, the letters of the terminal films, for every character the nets know ."""
    if not _A:
        _A.update({int(k): np.unpackbits(np.frombuffer(bytes.fromhex(v), "u1")).reshape(16, 8).astype(bool)
                   for k, v in json.loads((HERE.parent / "page/atlas.json").read_text()).items()})
    return _A


def picture(cells, scale=2):
    """8 x 16 dots a cell, times scale. Every dot is its cell's ink or its paper."""
    ch, ink, paper = cells["ch"], cells["ink"], cells["paper"]
    seen, at = np.unique(ch, return_inverse=True)
    a = atlas()
    dots = np.stack([a.get(int(c), a[32]) for c in seen])[at.reshape(ch.shape)]
    rgb = np.where(dots[..., None], EGA[ink][:, :, None, None], EGA[paper][:, :, None, None]).transpose(0, 2, 1, 3, 4).reshape(ch.shape[0] * 16, ch.shape[1] * 8, 3)
    return Image.fromarray(rgb.repeat(scale, 0).repeat(scale, 1))


def text(cells):
    return "\n".join("".join(chr(c) if c > 31 else " " for c in row) for row in cells["ch"].tolist())


# ---- the sketch

def colour(c):
    """A number 0 to 15, a hex digit, or a name."""
    c = str(c).strip().lower().replace(" ", "").replace("-", "").replace("_", "")
    also = {"gray": "grey", "darkgray": "darkgrey", "magenta": "purple", "hotpink": "pink", "brightgreen": "lime", "brightcyan": "cyan", "violet": "periwinkle", "orange": "brown"}
    c = also.get(c, c)
    if c in NAMES:
        return NAMES.index(c)
    v = int(c) if c.isdigit() else int(c, 16) if len(c) == 1 and c in "abcdef" else -1
    if not 0 <= v < 16:
        raise ValueError(f"no colour {c!r}: use 0 to 15 or one of {', '.join(NAMES)}")
    return v


def box(at):
    x0, y0, x1, y1 = (float(v) for v in at)
    x0, x1, y0, y1 = max(0., min(x0, x1)), min(float(W), max(x0, x1)), max(0., min(y0, y1)), min(float(H), max(y0, y1))
    if x1 - x0 < .5 or y1 - y0 < .5:
        raise ValueError(f"nothing of {at} is on the screen (80 across, 50 down)")
    return [x0, y0, x1, y1]


def region(r):
    """The cells a window covers."""
    x0, y0, x1, y1 = r["at"]
    Y, X = np.mgrid[0:H, 0:W] + .5
    if r.get("oval"):
        return ((X - (x0 + x1) / 2) / max(.5, (x1 - x0) / 2)) ** 2 + ((Y - (y0 + y1) / 2) / max(.5, (y1 - y0) / 2)) ** 2 <= 1
    return (X > x0) & (X < x1) & (Y > y0) & (Y < y1)


def flat(paint, windows, fine=None):
    """The sketch as one colour a cell, -1 where nothing is asked. A fine picture counts by the colour most of the cell has."""
    g = paint.copy()
    if fine is not None:
        q = quarters(fine)
        n = np.stack([(q == c).sum(-1) for c in range(16)], -1)
        g = np.where((g < 0) & (q >= 0).any(-1), n.argmax(-1), g).astype("i1")
    for r in windows:
        if r.get("papers"):
            g[region(r)] = r["papers"][0]
    return g


def quarters(fine):
    """[row, column, four dots] of a picture of 160 x 100."""
    return fine.reshape(H, 2, W, 2).transpose(0, 2, 1, 3).reshape(H, W, 4)


def shown(fine):
    """A fine picture as cells, in quarter blocks; character 0xFFFF where nothing is asked."""
    chars = [ord(c) for c in QUARTERS]
    ch, ink, paper = Eye(fine, chars, 1.).best(chars)
    return dict(ch=np.where((quarters(fine) >= 0).any(-1), ch, 0xFFFF).astype("u4"), ink=ink, paper=paper)


def rows(m):
    return ["".join("." if v < 0 else "%x" % v for v in row) for row in m.tolist()]


def unrows(m):
    return np.array([[-1 if c == "." else int(c, 16) for c in row] for row in m], "i1")


def stamp(kind, x, y, size=1., skin=-1, seed=0):
    """A part of a face as windows, centred on x, y."""
    light = 11 if skin in (15, 7) else 15
    dark = 1 if skin != 1 else 0
    def w(dx, dy, ww, hh, p, push=2.3, **k):
        ww, hh = ww * size, hh * size
        return dict(at=[round(v, 1) for v in (x + dx * size - ww / 2, y + dy * size - hh / 2, x + dx * size + ww / 2, y + dy * size + hh / 2)], papers=[p],
                    push=3.2 if ww <= 5 or hh <= 2 else push, **k)
    if kind == "eye":
        return [w(0, 0, 10, 5, light, frame=True, shadow=True), w(.8, 0, 3, 3, dark, clean=True)]
    if kind == "glasses":
        return [q for s in (-1, 1) for q in (w(s * 9, 0, 15, 7, 0, frame=True), w(s * 9, 0, 11, 5, light, clean=True), w(s * 9 + .6, 0, 3, 2, dark, clean=True))] + [w(0, -1, 5, 1.2, 0, clean=True)]
    if kind == "nose":
        return [w(0, 0, 5, 7, 4 if skin != 4 else 12, frame=True, push=1.8)]
    if kind == "mouth":
        lip = 12 if skin in (0, 8) else 4 if skin not in (4, 12) else 0
        return [w(0, 0, 14, 4, lip, frame=True), w(0, .2, 9, 1.4, 15 if seed % 2 else 0, clean=True)]
    if kind == "grin":
        return [w(0, 0, 18, 5, 0, frame=True), w(0, -.4, 14, 2, 15, clean=True)]
    raise ValueError(f"no stamp {kind!r}: eye, glasses, nose, mouth, grin")


def heads():
    return list(faces.P)


def sitter(name=None, seed=1):
    """A head to start from: one of the sitters in faces.py, or with no name a new one from the seed."""
    if name:
        if name not in faces.P:
            raise ValueError(f"no sitter {name!r}: {', '.join(faces.P)}")
        return faces.recipe(name, seed)["paint"]
    return [dict(at=[round(v, 1) for v in (b[0] * W, b[1] * H, b[2] * W, b[3] * H)], papers=b[4], push=round(b[6] * 1.5, 2), **({"shadow": True, "frame": True} if b[5] else {}))
            for b in faces.nobody(seed)]


# ---- a picture becomes a sketch


def split(L, x0, y0, x1, y1, thr, out):
    """Cut where the two sides differ most, until each piece is quiet: big quiet parts stay whole."""
    P = L[y0:y1, x0:x1]
    e = ((P - P.mean((0, 1))) ** 2).sum()
    best = None
    if e > thr:
        for ax, n, m in ((1, x1 - x0, 3), (0, y1 - y0, 2)):
            q = P if ax else P.swapaxes(0, 1)                     # sums by column (or row), so every cut is tried at once
            s, s2, k = q.sum(0).cumsum(0), (q ** 2).sum((0, 2)).cumsum(0), q.shape[0]
            c = np.arange(m, n - m + 1)
            if len(c):
                a, b = s[c - 1], s[-1] - s[c - 1]
                v = s2[-1] - (a ** 2).sum(-1) / (c * k) - np.where(n - c > 0, (b ** 2).sum(-1) / np.maximum(1, (n - c) * k), 0)
                i = int(v.argmin())
                if best is None or v[i] < best[0]:
                    best = (v[i], ax, int(c[i]))
    if best is None or best[0] > .995 * e:
        return out.append((x0, y0, x1, y1))
    _, ax, c = best
    for r in (((x0, y0, x0 + c, y1), (x0 + c, y0, x1, y1)) if ax else ((x0, y0, x1, y0 + c), (x0, y0 + c, x1, y1))):
        split(L, *r, thr, out)


def fetch(source):
    """A path, an http address, data:image/..., or @handle for that person's X picture."""
    if source.startswith("data:"):
        raw = base64.b64decode(source.split(",", 1)[1])
    elif re.match(r"https?://|@\w+$", source):
        url = f"https://unavatar.io/x/{source[1:]}" if source[0] == "@" else source
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 dream-studio"}), timeout=20) as f:
                raw = f.read(30_000_001)
        except OSError as e:
            raise ValueError(f"could not get {source}: {e}")
        if len(raw) > 30_000_000:
            raise ValueError("that picture is over 30 MB")
    else:
        p = Path(source).expanduser()
        if not p.is_file():
            raise ValueError(f"no picture at {source}")
        raw = p.read_bytes()
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGBA")
    except Exception:
        raise ValueError(f"{source[:60]} is not a picture I can read")
    back = Image.new("RGBA", im.size, "white")
    back.alpha_composite(im)
    im = back.convert("RGB")
    im.thumbnail((1600, 1600))
    return im


def find_faces(im):
    """[{box, eyes}] in shares of the picture, largest first. Needs opencv-python-headless; without it, none."""
    try:
        import cv2
    except ImportError:
        return []
    g = cv2.equalizeHist(np.asarray(im.convert("L")))
    see = lambda n: cv2.CascadeClassifier(cv2.data.haarcascades + n + ".xml")
    small = max(40, min(im.size) // 6)
    found = []
    for n in ("haarcascade_frontalface_alt2", "haarcascade_frontalface_default"):
        found = list(see(n).detectMultiScale(g, 1.08, 5, minSize=(small, small)))
        if len(found):
            break
    out = []
    for x, y, w, h in sorted(found, key=lambda r: -r[2] * r[3]):
        top = g[y + h // 6:y + int(h * .58), x:x + w]
        eyes = []
        for n in ("haarcascade_eye_tree_eyeglasses", "haarcascade_eye"):
            e = [(x + a + c / 2, y + h // 6 + b + d / 2) for a, b, c, d in see(n).detectMultiScale(top, 1.05, 4, minSize=(w // 9, w // 9))]
            left = [q for q in e if q[0] < x + w / 2]
            right = [q for q in e if q[0] >= x + w / 2]
            if left and right:
                eyes = [min(left, key=lambda q: abs(q[0] - x - w * .3)), min(right, key=lambda q: abs(q[0] - x - w * .7))]
                break
        sure = bool(eyes)
        eyes = eyes or [(x + w * .31, y + h * .39), (x + w * .69, y + h * .39)]
        out.append(dict(box=[x / im.width, y / im.height, (x + w) / im.width, (y + h) / im.height], eyes=[[a / im.width, b / im.height] for a, b in eyes], sure=sure))
    return out


def crop_of(im, face=None, zoom=1., dx=0., dy=0.):
    """The part of the picture that fills the screen, as wide as 4 to its 5 high: around the face, or the middle."""
    iw, ih = im.size
    w = min(iw, ih * .8)
    cx, cy = iw / 2, ih / 2
    if face:
        x0, y0, x1, y1 = face["box"]
        w = min(w, (x1 - x0) * iw * 1.9)
        cx, cy = (x0 + x1) / 2 * iw, ((y0 + y1) / 2 + (y1 - y0) * .1) * ih
    w = max(16., w / max(.2, zoom))
    h = w / .8
    cx, cy = cx + dx * w, cy + dy * h
    x0 = cx - w / 2 if w > iw else min(max(cx - w / 2, 0), iw - w)
    y0 = cy - h / 2 if h > ih else min(max(cy - h / 2, 0), ih - h)
    return x0, y0, x0 + w, y0 + h


def sketch_of(im, detail=1., zoom=1., dx=0., dy=0., parts=True):
    """(paint, windows, fine, what was found): the picture in the sixteen colours. detail 1: all of it, at 160 x 100, as `fine`. Below that: big quiet
    pieces in `paint`, with eyes and a mouth where a face is."""
    faces = find_faces(im)
    c = crop_of(im, faces[0] if faces else None, zoom, dx, dy)
    if detail >= 1:
        a = np.asarray(im.transform((W * 8, H * 8), Image.EXTENT, c, Image.BICUBIC).resize((W * 2, H * 2), Image.BOX), float)
        lo, hi = np.percentile(a.mean(-1), [2, 98])
        L = lab(np.clip((a - lo) * 255 / max(20, hi - lo), 0, 255)) * np.array([1, 1.9, 1.9])
        fine = (((EL - L[:, :, None]) * np.array([1.1, .8, .8])) ** 2).sum(-1).argmin(-1).astype("i1")
        return np.full((H, W), -1, "i1"), [], fine, f"{len(faces)} face{'s' * (len(faces) > 1)}" if faces else "no face"
    a = np.asarray(im.transform((W * 4, H * 4), Image.EXTENT, c, Image.BILINEAR).resize((W, H), Image.BOX), float)
    lo, hi = np.percentile(a.mean(-1), [3, 97])
    a = np.clip((a - lo) * 255 / max(20, hi - lo), 0, 255)
    l = a.mean(-1)                                                # local light and dark brought out, so small things survive
    a = np.clip(a + (.8 * (l - np.asarray(Image.fromarray(l.astype("u1")).filter(ImageFilter.GaussianBlur(9)), float)))[..., None], 0, 255)
    L, out = lab(a), []
    split(L, 0, 0, W, H, 60000 * .02 ** min(1., max(0., detail)), out)
    paint = np.full((H, W), -1, "i1")
    for x0, y0, x1, y1 in out:
        m = np.median(L[y0:y1, x0:x1].reshape(-1, 3), 0) * np.array([1, 1.9, 1.9])
        paint[y0:y1, x0:x1] = int((((EL - m) * np.array([1.1, .8, .8])) ** 2).sum(1).argmin())
    wins, seen = [], "no face"
    if faces and parts:
        f = faces[0]
        put = lambda q: ((q[0] * im.width - c[0]) / (c[2] - c[0]) * W, (q[1] * im.height - c[1]) / (c[3] - c[1]) * H)
        e = [put(q) for q in f["eyes"]]
        gap = max(6., e[1][0] - e[0][0])
        bx, by = put(f["box"][:2]), put(f["box"][2:])
        around = paint[int(max(0, by[1] * .5 + bx[1] * .5)):int(min(H, by[1])), int(max(0, bx[0])):int(min(W, by[0]))]
        skin = int(np.bincount(np.maximum(0, around).ravel(), minlength=16).argmax()) if around.size else -1
        for x, y in e:
            wins += stamp("eye", x, y, min(1.6, max(.6, gap / 20)), skin)
        mx, my = sum(q[0] for q in e) / 2, sum(q[1] for q in e) / 2 + gap * .56     # a cell is twice as tall as wide
        wins += stamp("mouth", mx, my, min(1.5, max(.6, gap / 22)), skin)
        seen = f"{len(faces)} face{'s' * (len(faces) > 1)}, eyes {'found' if f['sure'] else 'guessed'}"
    return paint, wins, None, seen


# ---- from a sketch to a job

FINE = 7.                                                         # how much a picture leans: at 3 the net wanders off, at 15 it only copies
FAMILIES = [[0, 1, 8, 4, 5], [2, 6, 9, 3, 12, 13], [7, 10, 11, 14, 15]]      # dark, middling, light


def swap(seed, dark=False):
    """Another colour for each colour: dark for dark, light for light. dark: black must become a colour."""
    g = np.random.default_rng(seed)
    m = {a: int(b) for f in FAMILIES for a, b in zip(f, g.permutation(f))}
    if dark:
        while m[0] in (0, 8):
            m |= {a: int(b) for a, b in zip(FAMILIES[0], g.permutation(FAMILIES[0]))}
    elif seed % 2 == 0:                                             # half the time black and white stay: eyes keep their light
        for a in (0, 15):
            other = next(k for k, v in m.items() if v == a)
            m[other], m[a] = m[a], a
    return m


def pieces(paint, detail=7000):
    """The painted part as windows. A piece mostly not painted is left out."""
    if not (paint >= 0).any():
        return []
    ys, xs = np.where(paint >= 0)
    L = np.where((paint >= 0)[..., None], EL[np.maximum(0, paint)], np.array([50., 0., -200.]))
    out, R = [], []
    split(L, int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, detail, out)
    for x0, y0, x1, y1 in sorted(out, key=lambda r: -(r[2] - r[0]) * (r[3] - r[1])):
        p = paint[y0:y1, x0:x1]
        n = np.bincount(p[p >= 0].ravel(), minlength=16)
        if n.sum() * 2 < p.size:
            continue
        A = p.size
        r = dict(at=[x0, y0, x1, y1], papers=[int(n.argmax())], push=.75 if A > 150 else 1.1 if A > 40 else 1.5)
        R.append(r | ({"frame": True} if A >= 60 and x1 - x0 > 7 and y1 - y0 > 3 else {"clean": True} if A < 60 else {}))
    return R


def job(paint, windows, words, way, dials, seed, base=None, hole=None, net="desks", fine=None, shun=()):
    """Everything one dream needs. With a base, only the hole is dreamt; with a base and no hole, all of it is, leaning on the base's colours."""
    if way not in WAYS:
        raise ValueError(f"no way {way!r}: {', '.join(WAYS)}")
    if net not in NETS:
        raise ValueError(f"no net {net!r}: {', '.join(NETS)}")
    d = {k: v[2] for k, v in DIALS.items()} | dials
    drift = base is not None and not hole.any()
    paint, wins = (base["paper"].astype("i1").copy() if drift else paint.copy()), json.loads(json.dumps(windows))
    r = dict(net=net, child="bigger", guide=round(d["full"], 3), hc=round(d["wild"], 3), hh=round(d["babble"], 3), passes=int(d["care"]), rereads=1 if d["care"] < 10 else 2)
    if len(shun):                                                 # colours the person has turned into others: the net should not bring them back
        r["shun"] = [[int(c) for c in shun], 3.]
    push, loose = d["hold"], 1.
    if way == "mirror" and (base is None or drift):
        r["twin"] = "mirror"
    elif way == "loose":
        r |= dict(hc=round(d["wild"] * 1.12, 3), guide=round(d["full"] * 1.3, 3))
        loose = .42
    if net not in ("desks", "beings"):                            # the push away from `bigger` helps only the two that were taught from it
        r["guide"] = 0.
    if drift:                                                     # each way goes off somewhere else: close stays near, loose keeps little more than the mood
        loose *= dict(close=1., windows=.8, odd=.7, loose=.45, mirror=.5)[way]
    if way == "odd":
        m = swap(seed, dark=((fine if fine is not None and (fine >= 0).any() else paint) == 0).mean() > .2)
        paint = np.where(paint >= 0, np.array([m[i] for i in range(16)])[np.maximum(0, paint)], -1).astype("i1")
        for q in wins:
            for f in ("papers", "bar"):
                if q.get(f):
                    q[f] = [m[v] for v in q[f]]
    if fine is not None and (fine >= 0).any() and not drift:
        if way == "odd":
            fine = np.where(fine >= 0, np.array([m[i] for i in range(16)])[np.maximum(0, fine)], -1)
        r |= dict(fine=rows(fine), fine_push=round(FINE * push * dict(windows=.5, loose=.3).get(way, 1.), 3))
    if (paint >= 0).any() and way in ("windows", "odd") and not (drift and way == "odd"):
        ps = pieces(paint)
        if drift:                                                 # a third of them let go, others for every seed
            g = np.random.default_rng(int(seed))
            ps = [q for q in ps if g.random() > .35]
        wins = ps + wins
    elif wins and way in ("close", "loose") and not drift:        # drawn cell by cell: big windows lose their frames, small ones (eyes) stay windows
        small = [q for q in wins if (q["at"][2] - q["at"][0]) * (q["at"][3] - q["at"][1]) < 130]
        paint, wins = flat(paint, [q for q in wins if q not in small]), small
    if (paint >= 0).any() and not (way == "windows" or way == "odd" and not drift):
        r |= dict(map=rows(paint), map_push=round(.85 * push * loose, 3), map_edge=round(1.6 * loose, 3), map_clean=round(1.5 * loose, 3))
    if wins:
        r["paint"] = [q | {"push": round(q.get("push", .8) * push * loose, 3)} for q in wins]
    return dict(recipe=r, seed=int(seed), way=way, net=net, dials=d, words=words, base=base is not None, drift=drift)


def crossed(a, b, how, g):
    """(one screen of two, the seam to dream). halves: side by side, the border wandering. patches: a few windows of b in a. bands: the top of one, the rest of the other."""
    x, y = np.meshgrid(np.arange(W), np.arange(H))
    walk = lambda n, step: np.clip(np.cumsum(g.integers(-step, step + 1, n // 3 + 1)), -3 * step, 3 * step).repeat(3)[:n]
    if how == "halves":
        m = x >= W // 2 + 2 * walk(H, 2)[:, None]
    elif how == "bands":
        m = y >= 24 + g.integers(-3, 4) + walk(W, 1)[None]
        a, b = (a, b) if g.random() < .5 else (b, a)
    else:
        m = np.zeros((H, W), bool)
        while m.mean() < .4:
            w, h = g.integers(14, 38), g.integers(7, 20)
            u, v = g.integers(0, W - w + 1), g.integers(1, H - h)
            m[v:v + h, u:u + w] = True
    p = np.pad(m, 2, mode="edge")
    near = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (0, 2), (0, -1), (0, -2), (1, 0), (-1, 0)):
        near |= p[2 + dy:2 + dy + H, 2 + dx:2 + dx + W] != m
    return {k: np.where(m, b[k], a[k]) for k in ("ch", "ink", "paper")}, near


def asked(jb, base=None):
    """What a job asked for, as a screen without letters: where a film of it begins."""
    r, g = jb["recipe"], np.zeros((H, W), "i1")
    if base is not None:
        return {k: base[k].copy() for k in ("ch", "ink", "paper")}
    if r.get("fine"):
        f = shown(numbers(r["fine"]))
        return {k: np.where(f["ch"] == 0xFFFF, 0 if k != "ch" else 32, f[k]) for k in f}
    g = np.maximum(0, flat(numbers(r["map"]) if r.get("map") else np.full((H, W), -1, "i1"), r.get("paint", [])))
    return dict(ch=np.full((H, W), 32, "u4"), ink=g.astype("u1"), paper=g.astype("u1"))


def gif(frames, f):
    """640 x 800 in the sixteen colours: a moment on the sketch, the dream coming, a rest at the end."""
    pal = EGA.astype("u1").tobytes() + bytes(768 - 48)
    ims = []
    for c in frames:
        im = picture(c, 1)
        a = np.asarray(im).astype(int)
        at = (a[..., 0] // 85) * 16 + (a[..., 1] // 85) * 4 + a[..., 2] // 85
        q = Image.fromarray(_index()[at])
        q.putpalette(pal)
        ims.append(q)
    ims[0].save(f, save_all=True, append_images=ims[1:], duration=[700] + [110] * (len(ims) - 2) + [2500], loop=0, optimize=False, disposal=1)


def _index():
    t = np.zeros(64, "u1")
    for i, (r, g, b) in enumerate(EGA.astype(int)):
        t[(r // 85) * 16 + (g // 85) * 4 + b // 85] = i
    return t


def held(words, base, hole, chars):
    """The cells the net is given: what is kept of the base, and the words."""
    c = {k: (base[k].copy() if base is not None else np.zeros((H, W), t)) for k, t in (("ch", "u4"), ("ink", "u1"), ("paper", "u1"))}
    m = ~hole if base is not None and hole.any() else np.zeros((H, W), bool)
    known = set(int(v) for v in chars)
    for w in words:
        for i, q in enumerate(w["text"]):
            x, y = w["x"] + i, w["y"]
            if 0 <= x < W and 0 <= y < H:
                c["ch"][y, x], c["paper"][y, x], c["ink"][y, x], m[y, x] = ord(q) if ord(q) in known else 32, w["paper"], w["ink"], True
    return (m, c["ch"], c["ink"], c["paper"]) if m.any() else None
