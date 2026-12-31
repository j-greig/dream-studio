"""How a net dreams a screen, in numpy. The net itself is asked for from outside: `dream` and `doubt` are generators that yield what they want to know,
(see, net, characters, colours) or (say, net, what it saw, colours, cells), and are sent the answer. On this computer onnxruntime answers (`run`); in a web page
onnxruntime-web does (web/dreamer.js). So both dream the same way.

A net starts from an empty screen and fills it in a few passes. In each it picks a colour and a character for every cell, keeps some and hides the rest again.
"""
import json, os
from pathlib import Path
import numpy as np
import fit

H, W = 50, 80
NETS = Path(os.environ.get("NETS", Path(__file__).resolve().parent.parent / "nets"))
FRAME, SOLID = "─│┌┐└┘├┤┬┴═║╔╗╚╝╠╣█▀▄▌▐", "█▓▒▀▄▌▐▙▟▛▜▚▞▖▗▘▝"
PAPER, INK = np.arange(256) >> 4, np.arange(256) & 15
_N, _C = {}, {}


def chars_of(name):
    """The characters a net knows, by number."""
    if name not in _C:
        _C[name] = np.array(json.loads((NETS / f"{name}.json").read_text()), "u4")
    return _C[name]


class Net:
    """A net in onnxruntime. NAME.onnx: from characters and colours to what it saw, and its odds for the 256 colours. NAME.ch.onnx: from what it saw and
    the colours chosen to its odds for the characters, in the cells asked about."""
    def __init__(s, name):
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = int(os.environ.get("DREAM_THREADS", 0)) or (os.cpu_count() or 1)
        o.log_severity_level = 3
        s.a, s.b = (ort.InferenceSession(str(NETS / f), o, providers=["CPUExecutionProvider"]) for f in (f"{name}.onnx", f"{name}.ch.onnx"))

    def see(s, c, k):
        x, col = s.a.run(None, {"c": c[None].astype("i8"), "k": k[None].astype("i8")})
        return x, col[0]

    def say(s, x, k, at):
        return s.b.run(None, {"x": x, "k": k[None].astype("i8"), "at": at.astype("i8")})[0]


def net(name):
    if name not in _N:
        _N[name] = Net(name)
    return _N[name]


def run(asking):
    """Answer a generator's questions with onnxruntime, and give back what it returns."""
    try:
        q = next(asking)
        while True:
            q = asking.send(getattr(net(q[1]), q[0])(*q[2:]))
    except StopIteration as e:
        return e.value


class Chance:
    def __init__(s, seed):
        s.g = np.random.default_rng(seed)

    def rand(s, shape):
        return s.g.random(shape, "f4")


def lean_of(papers, inks, push):
    v = np.where(np.isin(PAPER, papers), 4.5, np.where(PAPER < 2, -6.5, -3.)) - 1.5 * (INK == PAPER)
    return push * (v + (2. * np.isin(INK, inks) if inks else 0))


def painted(regions, lean, lch, chars):
    has = lambda s: np.isin(chars, [ord(c) for c in s]).astype("f4")
    Y, X = np.mgrid[0:H, 0:W] + .5
    for r in regions:
        x0, y0, x1, y1 = r["at"]
        push = r.get("push", .7)

        def inside(dx=0, dy=0, m=0):
            if r.get("oval"):
                return ((X - dx - (x0 + x1) / 2) / max(.5, (x1 - x0) / 2 - 2 * m)) ** 2 + ((Y - dy - (y0 + y1) / 2) / max(.5, (y1 - y0) / 2 - m)) ** 2 <= 1
            return (X - dx > x0 + m) & (X - dx < x1 - m) & (Y - dy > y0 + m) & (Y - dy < y1 - m)
        if r.get("shadow"):
            m = inside(2, 1)
            lean[:, m], lch[:, m] = lean_of([0], None, push * .8)[:, None], 0
        m = inside()
        lean[:, m], lch[:, m] = lean_of(r["papers"], r.get("inks"), push)[:, None], 0
        if r.get("marks"):
            lch[:, m] = (has(r["marks"]) * r.get("mark_push", 2.))[:, None]
        if r.get("clean"):
            lch[:, m] -= 5. * has(SOLID)[:, None]
        if r.get("frame"):
            lch[:, m & ~inside(m=1)] += (has(FRAME) * 2.5 * push)[:, None]
        if r.get("bar"):
            lean[:, m & (Y < y0 + 1)] = lean_of(r["bar"], None, push)[:, None]


def drawn(r, lean, lch, chars):
    has = lambda s: np.isin(chars, [ord(c) for c in s]).astype("f4")
    m = np.array([[-1 if c == "." else int(c, 16) for c in row] for row in r["map"]])
    for p in np.unique(m):
        if p >= 0:
            lean[:, m == p] = lean_of([p], None, r.get("map_push", .7))[:, None]
    if r.get("map_clean"):
        lch[:, m >= 0] -= r["map_clean"] * has(SOLID)[:, None]
    if r.get("map_edge"):
        e = np.zeros((H, W), bool)
        e[:, 1:] |= m[:, 1:] != m[:, :-1]
        e[1:] |= m[1:] != m[:-1]
        lch[:, e & (m >= 0)] += r["map_edge"] * has(FRAME[:22])[:, None]


def dream(r, name, seed, held=None, watch=None, chance=None):
    """r: a recipe from engine.job. held: (which cells are given, characters, inks, papers). watch(characters, colours, what is hidden) after each pass."""
    dice, chars, g = chance or Chance(seed), chars_of(name), r.get("guide", 0.)
    V, older = len(chars), r["child"] if g else None
    lean, lch = np.zeros((256, H, W), "f4"), np.zeros((V, H, W), "f4")
    if r.get("map"):
        drawn(r, lean, lch, chars)
    eye = fit.Eye(r["fine"], chars, r["fine_push"]) if r.get("fine") else None
    if eye:
        lean += eye.colours()
    if r.get("paint"):
        painted(r["paint"], lean, lch, chars)
    if r.get("shun"):
        lean -= r["shun"][1] * np.isin(PAPER, r["shun"][0])[:, None, None]
    turn, half = r.get("twin") == "mirror", np.arange(W)[None].repeat(H, 0) < W // 2

    lean, lch, over = lean.reshape(256, -1), lch.reshape(V, -1), np.arange(H * W).reshape(H, W)[:, ::-1].ravel()

    def colours(c, k, t, at):
        """The odds for the colours of the cells `at`, and a function for those of their characters. Only these cells are worked out: it is most of the time."""
        x, l = yield "see", name, c, k
        l0 = l.reshape(256, -1)
        lb = None
        if older:
            b, lb = yield "see", older, c, k
            lb = lb.reshape(256, -1)

        def of(q):
            v = l0[:, q]
            if older:
                v = v + g * np.clip(v - lb[:, q], -4, 4)
            return v + lean[:, q] if t < 1 else v

        def letters(nk):
            q = yield "say", name, x, nk, at
            if older:
                q = q + g * np.clip(q - (yield "say", older, b, nk, at), -4, 4)
            q = q + lch[:, at]
            return q + eye.letters(nk, at) if eye else q
        return (of(at) + of(over[at])) / 2 if turn else of(at), letters

    def draw(l, heat):
        l = l / heat
        up = np.exp(l - l.max(0)).cumsum(0)
        return (up < dice.rand(l.shape[1:]) * up[-1]).sum(0).clip(0, len(l) - 1)

    def put(old, at, new):
        v = old.ravel().copy()
        v[at] = new
        return v.reshape(old.shape)

    def go(c, k, hid, passes, cool, t0=0.):
        n0 = int(hid.sum())
        c, k = np.where(hid, V, c), np.where(hid, 256, k)
        for p in range(passes):
            at = hid.ravel().nonzero()[0]
            l, letters = yield from colours(c, k, t0 + (1 - t0) * p / passes, at)
            nk = put(np.minimum(k, 255), at, draw(l, r["hc"] * cool))
            if turn:
                nk = np.where(hid & ~half, nk[:, ::-1], nk)
            nc = put(np.minimum(c, V - 1), at, draw((yield from letters(nk)), r["hh"] * cool))
            left = int(n0 * np.cos((p + 1) / passes * np.pi / 2))
            key = np.where(hid, dice.rand(hid.shape), 9.)
            if turn:
                key = np.where(half, key, key[:, ::-1])
            still = hid & (key.ravel().argsort(kind="stable").argsort().reshape(hid.shape) < left)
            c, k, hid = np.where(still, V, nc), np.where(still, 256, nk), still
            if watch:
                watch(c, k, hid)
        return c, k
    c, k, hid, m = np.zeros((H, W), "i8"), np.zeros((H, W), "i8"), np.ones((H, W), bool), None
    if held is not None:
        m, hc, hi, hp = held
        c, k, hid = np.where(m, np.searchsorted(chars, hc).clip(0, V - 1), c), np.where(m, hp.astype("i8") * 16 + hi, k), ~m
    c, k = yield from go(c, k, hid, r["passes"], 1.)
    for _ in range(r["rereads"]):
        l, letters = yield from colours(c, k, 1., np.arange(H * W))
        soft = lambda v: v - np.log(np.exp(v - v.max(0)).sum(0)) - v.max(0)
        s = np.take_along_axis(soft(l), k.reshape(1, -1), 0)[0] + np.take_along_axis(soft((yield from letters(k))), c.reshape(1, -1), 0)[0]
        s = s.reshape(H, W)
        if turn:
            s = np.where(half, s, s[:, ::-1])
        if m is not None:
            s = np.where(m, 1e9, s)
        s = s + 1e-4 * dice.rand(s.shape)
        few = max(1, int(.1 * (H * W if m is None else int((~m).sum()))))
        c, k = yield from go(c, k, s <= np.partition(s.ravel(), few - 1)[few - 1], 4, .8, 1.)
    return dict(ch=chars[c].astype("u4"), ink=(k % 16).astype("u1"), paper=(k // 16).astype("u1"))


def doubt(cells, name="desks"):
    """How unlikely the net finds each cell of a screen, 0 (sure) to 1, evened out a little."""
    chars = chars_of(name)
    c, k = np.searchsorted(chars, cells["ch"]).clip(0, len(chars) - 1), cells["paper"].astype("i8") * 16 + cells["ink"]
    x, col = yield "see", name, c, k
    s = np.pad(-np.take_along_axis(col, k[None], 0)[0] - np.take_along_axis((yield "say", name, x, k, np.arange(H * W)), c.reshape(1, -1), 0).reshape(H, W), 1)
    s = sum(s[a:a + H, b:b + W] for a in range(3) for b in range(3)) / 9
    return s.argsort(None).argsort().reshape(s.shape) / s.size
