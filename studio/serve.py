"""The studio: one sketch, one canvas, up to nine dreams at a time. The page, the command line and MCP all call the verbs in here, so they share one desk
and each sees what the others do.

A verb is a method marked @verb. Its arguments, their defaults and its docstring are the whole of its interface: /api lists them, `dream help` prints
them, `dream mcp` offers them as tools.
"""
import base64, hashlib, inspect, io, json, multiprocessing as mp, os, pickle, queue, random, re, subprocess, sys, threading, time, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import numpy as np
import engine as E
import monodraw
import think
import colours as C
from engine import H, W

PAGE = E.HERE.parent / "page"
SAVES = Path(os.environ.get("DREAMS", "~/Desktop/dreams")).expanduser()
VERBS = {}
BUILD = hashlib.sha1(b"".join(f.read_bytes() for f in sorted(PAGE.iterdir()) if f.is_file())).hexdigest()[:8]      # an open page that is older loads itself again


def verb(f):
    VERBS[f.__name__.strip("_")] = f
    return f


def spec():
    out = {}
    for n, f in VERBS.items():
        a = [dict(name=p.name, kind=getattr(p.annotation, "__name__", str(p.annotation)), **({} if p.default is p.empty else {"default": p.default}))
             for p in list(inspect.signature(f).parameters.values())[1:]]
        out[n] = dict(help=inspect.cleandoc(f.__doc__), args=a)
    return out


# ---- the dreamers: up to three processes; the other dreams wait their turn

WAYS, MOST = ["close", "windows", "odd", "mirror", "loose", "windows", "odd", "close", "mirror"], 9      # what a new window starts with

class Stopped(Exception):
    pass


def steps(chars, c, k, hid):
    """A dream on its way, as bytes: characters (0xFFFF where still hidden), then colours."""
    return np.where(hid, 0xFFFF, chars[np.minimum(c, len(chars) - 1)]).astype("<u2").tobytes() + np.where(hid, 0, k).astype("u1").tobytes()


def dreamer(pipe, threads):
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    os.environ["DREAM_THREADS"] = str(threads)
    for n in ("desks", "bigger"):
        think.net(n)
    pipe.send(("ready", None, None))
    while True:
        try:
            m = pipe.recv()
        except EOFError:
            return
        if m is None:
            continue
        kind, n, x = m
        try:
            if kind == "doubt":
                pipe.send(("doubt", n, think.run(think.doubt(x))))
                continue
            jb = x["job"]
            chars = think.chars_of(jb["net"])

            def watch(c, k, hid):
                pipe.send(("step", n, steps(chars, c, k, hid)))
                if pipe.poll():
                    raise Stopped
            pipe.send(("done", n, think.run(think.dream(jb["recipe"], jb["net"], jb["seed"], E.held(x["words"], x["base"], x["hole"], chars), watch))))
        except Stopped:
            pipe.send(("stopped", n, None))
        except Exception as e:
            pipe.send(("failed", n, f"{type(e).__name__}: {e}"))


def pack(cells):
    return base64.b64encode(cells["ch"].astype("<u2").tobytes() + (cells["paper"] * 16 + cells["ink"]).astype("u1").tobytes()).decode()


def clean(name):
    """A safe file name, and a folder to put it in."""
    SAVES.mkdir(parents=True, exist_ok=True)
    return re.sub(r"[^\w-]+", "-", name).strip("-") or time.strftime("dream-%Y%m%d-%H%M%S")


def kept(name, kind):
    """A saved dream's file: a path, or a name in the save folder (older ones lie beside the PNG)."""
    p = Path(name).expanduser()
    p = p.with_name(p.name.removesuffix(".png").removesuffix(".npz").removesuffix(".json") + kind)
    return next((q for q in (p, p.parent / "data" / p.name, SAVES / "data" / p.name, SAVES / p.name) if q.is_file()), None)


def cells_in(at=None, cells=None, shape="rect", size=1):
    """A mask from a box, an oval, a line, or a list of cells."""
    m = np.zeros((H, W), bool)
    if cells:
        for x, y in cells:
            if 0 <= x < W and 0 <= y < H:
                m[int(y), int(x)] = True
    elif at:
        if shape == "line":
            x0, y0, x1, y1 = (float(v) for v in at)
            Y, X = np.mgrid[0:H, 0:W] + .5
            dx, dy = x1 - x0, 2 * (y1 - y0)
            t = np.clip(((X - x0) * dx + 2 * (Y - y0) * dy) / max(1e-6, dx * dx + dy * dy), 0, 1)
            m = np.hypot(X - x0 - t * dx, 2 * (Y - y0) - t * dy) <= max(1., size)
        elif shape in ("rect", "oval"):
            m = E.region(dict(at=E.box(at), oval=shape == "oval"))
        else:
            raise ValueError(f"no shape {shape!r}: rect, oval, line")
    else:
        raise ValueError("where? give four numbers: left, top, right, bottom, on a screen 80 across and 50 down")
    return m


class Studio:
    def __init__(s):
        s.fresh()
        s.fetch_out()
        s.wake()

    def fresh(s):
        s.lock = threading.Condition(threading.RLock())
        s.ears, s.back, s.fore, s.version = [], [], [], 0
        s.base, s.base_id, s.dials, s.ways = None, None, {k: v[2] for k, v in E.DIALS.items()}, WAYS[:3]
        s.nets = ["desks"] * 3
        s.seed, s.live, s.im, s.im_name, s.im_set = random.randrange(1, 9999), False, None, "", {}
        s.said, s.count, s.timer = "", 0, None
        s.blank()
        s.tint, s.lut, s.share, s.liked = dict(C.START), np.arange(16), np.zeros(16), None      # other colours for all that is on the desk: colours.py
        s.offers = [None] * 3                                     # one for each dream window. dicts: n, way, seed, state, on, cells, job, base, hole, words
        s.many = max(1, int(os.environ.get("DREAM_AT_ONCE", 0)) or min(3, (os.cpu_count() or 4) // 2))
        s.todo, s.at = [], [None] * s.many                          # dreams waiting, as messages; and what each dreamer is at, by number
        s.past = {}                                               # every finished dream of this sitting by number, the newest 200
        s.doubts, s.ready, s.gone = queue.Queue(), 0, False

    def wake(s):
        ctx, threads = mp.get_context("spawn"), int(os.environ.get("DREAM_THREADS", 0)) or max(1, min(4, (os.cpu_count() or 4) // s.many))
        s.hands = []
        for i in range(s.many):
            a, b = ctx.Pipe()
            p = ctx.Process(target=dreamer, args=(b, threads), daemon=True)
            p.start()
            b.close()
            s.hands.append((p, a))
            threading.Thread(target=s.listen, args=(i,), daemon=True).start()

    # -- the desk outlives the studio: `down` leaves it in the save folder, `up` finds it

    KEPT = "base base_id dials ways nets seed live im im_name im_set count paint_ windows words_ hole fine_ tint lut share liked past back fore offers".split()

    def put_away(s):
        with s.lock:
            s.stop()
            f = SAVES / "data/desk.pkl"
            f.parent.mkdir(parents=True, exist_ok=True)
            part = f.with_suffix(".part")
            part.write_bytes(pickle.dumps({k: getattr(s, k) for k in s.KEPT}))
            part.replace(f)

    def fetch_out(s):
        try:
            d = pickle.loads((SAVES / "data/desk.pkl").read_bytes())
            s.__dict__.update({k: v for k, v in d.items() if k in s.KEPT})   # what an older version did not know keeps its start
            s.offers = [o and dict(lut=np.arange(16), on=False) | o for o in s.offers]
            s.fit()
        except FileNotFoundError:
            pass
        except Exception as e:
            print(f"the last desk could not be read ({e}): a clean one", flush=True)

    # -- inside

    def blank(s):
        s.paint_, s.windows, s.words_, s.hole, s.fine_ = np.full((H, W), -1, "i1"), [], [], np.zeros((H, W), bool), None

    def sketched(s):
        return bool((s.paint_ >= 0).any() or s.windows or s.words_ or s.hole.any() or s.fine_ is not None)

    def listen(s, i):
        pipe = s.hands[i][1]
        while True:
            try:
                got = pipe.recv()
            except (EOFError, OSError):
                with s.lock:
                    s.gone = True
                    s.said = "a dreamer stopped: run `dream down`, then `dream up`"
                    s.lock.notify_all()
                return s.tell()
            s.heard(i, *got)

    def heard(s, i, kind, n, x):
        """What dreamer i has to say."""
        with s.lock:
            k = next((k for k, o in enumerate(s.offers) if o and o["n"] == n), None)
            o = None if k is None else s.offers[k]
            if kind in ("done", "stopped", "failed"):
                s.at[i] = None
                s.feed()
            if kind == "ready":
                s.ready += 1
            elif kind == "doubt":
                s.doubts.put(x)
                return
            elif not o:
                return
            elif kind == "step":
                o["steps"] += 1
                o.setdefault("film", []).append(zlib.compress(x, 1))
                s.shout(dict(kind="step", slot=k, n=n, at=o["steps"], cells=base64.b64encode(x).decode()))
                return
            elif kind == "done":
                o |= dict(state="done", cells=C.recolour(x, o["after"]) if "after" in o else x, took=round(time.time() - o["began"], 1))
                if not o["draft"]:
                    s.past[n] = dict(o)
                    for old in list(s.past)[:-200]:
                        del s.past[old]
            elif o["state"] == "dreaming":
                o |= dict(state=kind, why=x)
            if kind == "done" and not s.busy():
                s.said = f"dreamt in {time.time() - s.asked:.1f} seconds: click one to go on from it"
            s.lock.notify_all()
        s.tell()

    def shout(s, d):
        line = f"data: {json.dumps(d)}\n\n".encode()
        for q in list(s.ears):
            q.put(line)

    def tell(s):
        with s.lock:
            s.version += 1
            s.shout(s.all())

    def all(s):
        """What the page needs to draw itself."""
        return dict(kind="state", version=s.version, build=BUILD, said=s.said, ready=s.ready == s.many, live=s.live, dials=s.dials, ways=s.ways, nets=s.nets, seed=s.seed, base=pack(s.seen(s.base)) if s.base else None, colours=s.palette(),
                    base_id=s.base_id, sketch=E.rows(s.dyed(s.flat())), hole=["".join(".#"[v] for v in r) for r in s.hole.tolist()], windows=s.windows, words=s.words_,
                    fine=pack(E.shown(s.dyed(s.fine_))) if s.fine_ is not None else None, picture=s.im_name, picture_set=s.im_set, undo=len(s.back), redo=len(s.fore), past=list(s.past)[-30:],
                    offers=[o and dict(n=o["n"], way=o["way"], net=o["net"], seed=o["seed"], state=o["state"], why=o.get("why"), draft=o["draft"], took=o.get("took"), at=o["steps"], of=o["of"], on=o["on"],
                                       cells=pack(s.seen(o["cells"], o["lut"])) if o["cells"] else None) for o in s.offers])

    def snap(s):
        return dict(base=s.base, base_id=s.base_id, paint=s.paint_.copy(), windows=json.loads(json.dumps(s.windows)), words=list(s.words_), hole=s.hole.copy(), fine=s.fine_,
                    tint=dict(s.tint), lut=s.lut, share=s.share, dreams={o["n"]: (o["cells"], o["lut"]) for o in s.offers if o})

    def flat(s):
        return E.flat(s.paint_, s.windows, s.fine_)

    def cover(s, m):
        """What is asked now in these cells is asked instead of the picture there."""
        if s.fine_ is not None:
            s.fine_ = np.where(m.repeat(2, 0).repeat(2, 1), -1, s.fine_).astype("i1")
            if (s.fine_ < 0).all():
                s.fine_ = None

    def mark(s, tweak=None):
        """A step to come back to. Whatever changes the sketch or the canvas first makes the new colours real, so what is painted next is the colour it
        says; a turn of a colour dial (tweak) does not, and a dial being dragged is one step."""
        if tweak and s.back and s.back[-1].get("tweak", ("", 0))[0] == tweak and time.time() - s.back[-1]["tweak"][1] < 2:
            s.back[-1]["tweak"] = (tweak, time.time())
            return
        s.back, s.fore = (s.back + [s.snap() | ({"tweak": (tweak, time.time())} if tweak else {})])[-100:], []
        if not tweak:
            s.settle()

    # colours. The sketch and the canvas keep their own; s.lut says what each is shown and dreamt as. A dream was made under some lut, and is shown moved from that to this.

    def dyed(s, g):
        return np.where(g >= 0, s.lut[np.maximum(0, g)], -1).astype("i1")

    def seen(s, cells, made=np.arange(16)):
        return C.recolour(cells, C.between(made, s.lut, s.share))

    def dyed_windows(s):
        return [q | {f: [int(s.lut[v]) for v in q[f]] for f in ("papers", "bar", "inks") if q.get(f)} for q in s.windows]

    def ground(s):
        """The papers the colour dials work on: the sketch, or the canvas, or the first dream."""
        if s.base is not None:
            return s.base["paper"].astype("i1")
        g = s.flat()
        if (g >= 0).any():
            return g
        o = next((o for o in s.offers if o and o["cells"]), None)
        return o["cells"]["paper"].astype("i1") if o else None

    def dye(s):
        g = s.ground()
        s.share = np.zeros(16) if g is None else C.amounts(s.fine_ if s.base is None and s.fine_ is not None else g)
        s.lut = np.arange(16) if g is None else C.table(s.tint, s.share)

    def settle(s):
        if (s.lut == np.arange(16)).all():
            return
        s.paint_, s.fine_, s.windows = s.dyed(s.paint_), s.dyed(s.fine_) if s.fine_ is not None else None, s.dyed_windows()
        s.base = s.seen(s.base) if s.base else None
        for i, o in enumerate(s.offers):
            if o:
                s.offers[i] = o | (dict(cells=s.seen(o["cells"], o["lut"])) if o["cells"] else dict(after=C.between(o["lut"], s.lut, s.share))) | dict(lut=np.arange(16))
        s.tint, s.lut = C.START | dict(look=C.AS_IS), np.arange(16)

    def palette(s):
        """For the page: how much of each colour is on show, the dials, and every look as a table of sixteen."""
        g = s.ground()
        if g is None:
            return None
        hexes = lambda m: "".join("%x" % v for v in m)
        t = s.tint
        return dict(look=t["look"] or C.AS_IS, **{k: t[k] for k in C.TURNS}, pins=sorted({int(v) for v in t["swaps"].values()}), amounts=[round(float(v), 4) for v in np.bincount(s.lut, s.share, minlength=16)],
                    source=E.rows(g), looks={n: hexes(C.table(t | dict(look=n) if n != C.AS_IS else C.START, s.share)) for n in [C.AS_IS, *C.LOOKS, *(["own"] if t["own"] else [])]})

    def restore(s, d):
        s.base, s.base_id, s.paint_, s.windows, s.words_, s.hole = d["base"], d["base_id"], d["paint"].copy(), d["windows"], d["words"], d["hole"].copy()
        s.fine_ = d.get("fine")
        for k in ("tint", "lut", "share"):
            if k in d:
                setattr(s, k, d[k])
        for i, o in enumerate(s.offers):
            if o and o["n"] in d.get("dreams", {}):
                cells, lut = d["dreams"][o["n"]]
                s.offers[i] = o | dict(lut=lut, cells=cells or o["cells"])
        if "offers" in d:                                         # a clean desk also put the dreams away
            s.stop()
            s.offers = list(d["offers"])
            s.fit()

    def step(s, one, other):
        now = s.snap() | ({"offers": s.offers} if "offers" in one[-1] else {})
        s.restore(one.pop())
        other.append(now)

    def changed(s, said):
        """After the sketch changed: say so, and in live mode dream a quick draft of it."""
        s.said = said
        if s.live:
            if s.timer:
                s.timer.cancel()
            s.timer = s.later(.25, s.draft)
        return said

    def later(s, seconds, f):
        t = threading.Timer(seconds, f)
        t.daemon = True
        t.start()
        return t

    def draft(s):
        with s.lock:
            if s.live and (s.sketched() or s.base):
                s.begin(s.ways, None, dict(care=5), True)
        s.tell()

    def fit(s):
        """As many dreams as there are windows."""
        s.offers = (s.offers + [None] * MOST)[:len(s.ways)]

    def begin(s, ways, seeds=None, more=None, draft=False, nets=None):
        """Dream in every window that has a way in `ways`; the others are left alone. A second window with the same way and net leans less on the sketch,
        a third still less: other seeds alone give nearly the same picture."""
        seen = {}
        nets = nets or s.nets
        words, base = [dict(w) for w in s.words_], s.seen(s.base) if s.base else None
        for i, way in enumerate(ways[:len(s.offers)]):
            if way:
                k = seen[way, nets[i]] = seen.get((way, nets[i]), -1) + 1
                d = s.dials | (more or {})
                d |= dict(hold=d["hold"] * max(.3, 1 - .3 * k), wild=d["wild"] * (1 + .05 * k))
                job = E.job(s.dyed(s.paint_), s.dyed_windows(), words, way, d, seeds[i] if seeds else s.seed + i, base, s.hole, nets[i], s.dyed(s.fine_) if s.fine_ is not None else None,
                            [c for c in range(16) if s.share[c] > .02 and c not in s.lut[s.share > .004]])
                s.put(i, job, way, nets[i], words, base, s.hole.copy(), draft)

    def put(s, i, job, way, net, words, base, hole, draft=False):
        """Hand one dream to the first free dreamer; what this window was dreaming is given up."""
        s.asked = time.time()
        s.count += 1
        o = s.offers[i]
        s.offers[i] = dict(n=s.count, way=way, net=net, seed=job["seed"], state="dreaming", on=False, steps=0, cells=None, job=job, words=words, base=base, lut=s.lut, hole=hole, draft=draft, began=time.time(),
                           of=job["recipe"]["passes"] + 4 * job["recipe"]["rereads"])
        s.drop(o)
        s.todo.append(s.count)
        s.feed()

    def feed(s):
        for h, (_, pipe) in enumerate(s.hands):
            if s.at[h] is None and s.todo:
                n = s.todo.pop(0)
                o = next(o for o in s.offers if o and o["n"] == n)
                s.at[h] = n
                o |= dict(on=True, began=time.time())
                pipe.send(("dream", n, {k: o[k] for k in ("job", "words", "base", "hole")}))

    def drop(s, o):
        """Nobody wants this dream any more."""
        if o and o["state"] == "dreaming":
            o["state"] = "stopped"
            if o["n"] in s.todo:
                s.todo.remove(o["n"])
            elif o["n"] in s.at:
                s.hands[s.at.index(o["n"])][1].send(None)

    def slot(s, v):
        if not 1 <= int(v) <= len(s.offers):
            raise ValueError(f"no dream window {v}: there are {len(s.offers)}, `panels` changes that")
        return int(v) - 1

    def busy(s):
        return any(o and o["state"] == "dreaming" for o in s.offers)

    def which(s, what):
        """(cells, the offer it came from): canvas, sketch, 1 to 3, or #number of a dream from this sitting."""
        w = str(what).strip().lower()
        if w == "sketch":
            g = s.dyed(s.flat())
            c = dict(ch=np.full((H, W), 32, "u4"), ink=np.full((H, W), 8, "u1"), paper=np.maximum(0, g).astype("u1"))
            c["ch"][g < 0] = ord("·")
            if s.fine_ is not None:
                f = E.shown(s.dyed(s.fine_))
                for k in c:
                    c[k] = np.where(f["ch"] == 0xFFFF, c[k], f[k])
            for w in s.words_:
                for i, q in enumerate(w["text"][:W - w["x"]]):
                    c["ch"][w["y"], w["x"] + i], c["ink"][w["y"], w["x"] + i], c["paper"][w["y"], w["x"] + i] = ord(q), w["ink"], w["paper"]
            return c, None
        if w == "canvas":
            if s.base is None:
                raise ValueError("the canvas holds no dream yet: `dream`, then `take 1`")
            return s.seen(s.base), s.past.get(s.base_id)
        o = s.past.get(int(w[1:])) if w[:1] == "#" and w[1:].isdigit() else s.offers[int(w) - 1] if w.isdigit() and 0 < int(w) <= len(s.offers) else None
        if not o:
            raise ValueError(f"nothing at {what!r}: canvas, sketch, 1 to {len(s.offers)}, or #number")
        if not o["cells"]:
            raise ValueError(f"dream {what} is {o['state']}" + (f": {o['why']}" if o.get("why") else ", `wait` for it"))
        return (o["cells"] if w[:1] == "#" else s.seen(o["cells"], o["lut"])), o

    def sheet(s):
        """Every finished dream on one picture."""
        ims = [E.picture(s.which(i)[0], 1) for i, o in enumerate(s.offers, 1) if o and o["cells"]]
        if not ims:
            raise ValueError("no finished dreams to see")
        across = len(ims) if len(ims) < 4 else -(-len(ims) // 2) if len(ims) < 9 else 3
        im = E.Image.new("RGB", (across * 656 - 16, -(-len(ims) // across) * 816 - 16), (0, 0, 0))
        for k, i in enumerate(ims):
            im.paste(i, (k % across * 656, k // across * 816))
        return im

    def doubted(s):
        while not s.doubts.empty():
            s.doubts.get()
        s.hands[0][1].send(("doubt", 0, s.base))
        s.lock.release()                                          # the answer comes through listen(), which needs the lock
        try:
            return s.doubts.get(timeout=60)
        finally:
            s.lock.acquire()

    # -- the verbs

    @verb
    def state(s):
        """What is on the desk now: canvas, sketch, the dreams, the dials, the colours."""
        g = s.dyed(s.flat())
        share = lambda v: {E.NAMES[i]: f"{n / 40:.0f}%" for i, n in sorted(enumerate(np.bincount(v.ravel(), minlength=16)), key=lambda q: -q[1])[:4] if n >= 40}
        return dict(canvas=f"dream #{s.base_id}" if s.base_id else "a dream from a file" if s.base else "empty", sketch=dict(
            asked=share(g[g >= 0]), cells=int((g >= 0).sum()), windows=len(s.windows), words=[w["text"] for w in s.words_], to_dream_again=int(s.hole.sum())),
            dreams=[o and dict(slot=i + 1, number=f"#{o['n']}", way=o["way"], net=o["net"], seed=o["seed"], state=o["state"], draft=o["draft"], took=o.get("took"), why=o.get("why"),
                               colours=share(s.seen(o["cells"], o["lut"])["paper"]) if o["cells"] else None) for i, o in enumerate(s.offers)],
            colours=s.tint | dict(look=s.tint["look"] or C.AS_IS), dials=s.dials, ways=s.ways, nets=s.nets, next_seed=s.seed, live=s.live, picture=s.im_name or None, said=s.said, nets_ready=s.ready == s.many)

    @verb
    def clear(s, what: str = "all"):
        """Start again. what: all (canvas, sketch and the dreams), or sketch (the dreams stay)."""
        if what not in ("all", "sketch"):
            raise ValueError("clear all, or clear sketch")
        s.stop()
        s.mark()
        s.blank()
        if what == "all":
            s.base = s.base_id = None
            s.im, s.im_name, s.im_set, s.tint = None, "", {}, dict(C.START)
            s.back[-1]["offers"], s.offers = s.offers, [None] * len(s.ways)
        s.said = "clean desk: undo brings it back" if what == "all" else "sketch cleared"
        return s.said

    @verb
    def paint(s, colour: str, at: list = None, shape: str = "rect", size: float = 2, cells: list = None):
        """Ask for a colour somewhere. colour: a name or 0 to 15. at: left top right bottom. shape: rect, oval, or line (size: how thick).
        cells: [[x, y], ...] instead of at. On a canvas with a dream, what you paint is dreamt again in that colour and the rest stays."""
        c, m = E.colour(colour), cells_in(at, cells, shape, size)
        s.mark()
        s.paint_[m] = c
        s.cover(m)
        s.bake(m)
        if s.base is not None:
            s.hole |= m
        return s.changed(f"asked for {E.NAMES[c]} in {int(m.sum())} cells")

    def bake(s, m):
        """Paint over a window: the window becomes paint where it was, so the newest is on top."""
        hit = [r for r in s.windows if (E.region(r) & m).any() and E.region(r)[m].sum() > .6 * E.region(r).sum()]
        s.windows = [r for r in s.windows if r not in hit]

    @verb
    def window(s, colour: str, at: list, title: str = "", oval: bool = False, frame: bool = True, shadow: bool = True, push: float = 1.2):
        """Ask for a desk window: colour, then left top right bottom. title: words for its top line. push: how firmly (0.4 a hint, 2 an order)."""
        r = dict(at=E.box(at), papers=[E.colour(colour)], push=float(push), **({"oval": True} if oval else {}), **({"frame": True} if frame else {}), **({"shadow": True} if shadow else {}))
        s.mark()
        s.windows.append(r)
        s.cover(E.region(r))
        if s.base is not None:
            s.hole |= E.region(r)
        if title:
            x0, y0, x1, _ = (int(round(v)) for v in r["at"])
            t = f" {title[:max(1, x1 - x0 - 4)]} "
            s.words_.append(dict(text=t, x=max(0, (x0 + x1 - len(t)) // 2), y=min(H - 1, y0), paper=r["papers"][0], ink=15 if r["papers"][0] < 7 or r["papers"][0] == 8 else 0))
        return s.changed(f"asked for a {E.NAMES[r['papers'][0]]} window")

    @verb
    def stamp(s, kind: str, x: float, y: float, size: float = 1.):
        """Ask for part of a face, centred on x y: eye, glasses, nose, mouth or grin."""
        s.mark()
        g = s.flat()
        if s.base is not None:
            g = np.where(g < 0, s.base["paper"].astype("i1"), g)
        near = g[max(0, int(y) - 5):int(y) + 6, max(0, int(x) - 9):int(x) + 10]
        near = near[near >= 0]
        r = E.stamp(kind, x, y, size, int(np.bincount(near).argmax()) if near.size else -1, s.count)
        s.windows += r
        for q in r:
            s.cover(E.region(q))
        if s.base is not None:
            for q in r:
                s.hole |= E.region(q)
        return s.changed(f"asked for {'glasses' if kind == 'glasses' else 'an eye' if kind == 'eye' else 'a ' + kind}")

    @verb
    def words(s, text: str, x: int, y: int, paper: str = "blue", ink: str = "white"):
        """Put words on the screen, starting at x y. The net keeps them as they are and dreams round them."""
        x, y = int(x), int(y)
        if not (0 <= x < W and 0 <= y < H and text.strip("\n")):
            raise ValueError("words need some text and a place on the screen (80 across, 50 down)")
        w = [dict(text=t[:W - x], x=x, y=y + i, paper=E.colour(paper), ink=E.colour(ink)) for i, t in enumerate(text.split("\n")) if t and y + i < H]
        s.mark()
        s.words_ += w
        if s.base is not None:
            for q in w:                                           # a little room, so the dream can meet the words
                s.hole[max(0, q["y"] - 1):q["y"] + 2, max(0, x - 2):x + len(q["text"]) + 2] = True
        return s.changed(f"wrote {text.splitlines()[0][:30]!r}")

    @verb
    def wipe(s, at: list = None, shape: str = "rect", size: float = 2, cells: list = None):
        """Rub out part of the canvas, for the net to dream again as it likes. The rest stays as it is."""
        if s.base is None:
            raise ValueError("there is no dream on the canvas to wipe: take one first")
        m = cells_in(at, cells, shape, size)
        s.mark()
        s.hole |= m
        s.paint_[m] = -1
        s.cover(m)
        s.bake(m)
        return s.changed(f"{int(s.hole.sum())} cells to dream again")

    @verb
    def keep(s, at: list = None, shape: str = "rect", size: float = 2, cells: list = None):
        """The opposite of paint and wipe: take back what was asked there. On a canvas with a dream, those cells stay as they are."""
        m = cells_in(at, cells, shape, size)
        s.mark()
        s.paint_[m], s.hole[m] = -1, False
        s.cover(m)
        s.windows = [r for r in s.windows if E.region(r)[m].sum() < .5 * max(1, E.region(r).sum())]
        s.words_ = [w for w in s.words_ if not m[w["y"], w["x"]:w["x"] + len(w["text"])].any()]
        return s.changed("taken back")

    @verb
    def face(s, name: str = "", seed: int = 0):
        """A head to start from. name: one of the sitters (archivist, switchboard, nightclerk ...); left out, a new head from the seed."""
        seed = int(seed) or random.randrange(1, 9999)
        r = E.sitter(name or None, seed)
        s.mark()
        s.blank()
        s.base = s.base_id = None
        s.windows = r
        return s.changed(f"a head: {name or 'nobody we know'}, seed {seed}")

    @verb
    def picture(s, source: str = "", detail: float = 1., zoom: float = 1., dx: float = 0., dy: float = 0., parts: bool = True):
        """Turn a picture into a sketch the net can dream over. source: a file, a web address, or @name for somebody's X picture; left out, the last
        one again with new settings. detail: 1 the whole picture at 160 x 100, less for fewer, bigger pieces. zoom, dx, dy: which part. parts: with
        pieces, put eyes and a mouth where a face is."""
        if source:
            im = E.fetch(source)
            s.im, s.im_name = im, source if len(source) < 80 and not source.startswith("data:") else "a pasted picture" if source.startswith("data:") else source[:60] + "..."
        if s.im is None:
            raise ValueError("which picture? a file, a web address or @name")
        s.im_set = dict(detail=float(detail), zoom=float(zoom), dx=float(dx), dy=float(dy), parts=bool(parts))
        paint, wins, fine, seen = E.sketch_of(s.im, **s.im_set)
        s.mark()
        s.blank()
        s.base = s.base_id = None
        s.paint_, s.windows, s.fine_ = paint, wins, fine
        s.tint = dict(s.liked or C.START | dict(look=next(iter(C.LOOKS))))      # never a photograph's colours, unless asked
        s.dye()
        return s.changed(f"sketched {s.im_name}: {seen}. Now dream it")

    @verb
    def colours(s, look: str = "", hue: int = None, heat: int = None, loud: int = None, light: int = None, swap: str = "", free: str = "", of: str = "", surprise: bool = False):
        """Other colours for everything on the desk, at once, letters as they are; the next dream is dreamt in them. look: "as it is", melt, asleep, fall,
        limes, shelves, alert, under or office. hue (-3 to 3): round the wheel. heat (-3 to 3): colder, hotter. loud (-4 to 4): black and greys become
        colours, or the other way. light (-2 to 2): less black, or more. swap: one colour you see into another, black=pink,grey=teal. free: let a
        swapped colour go again, or all. of: take the colours of dream 1, 2, 3 or #number. surprise: any of it."""
        if s.ground() is None:
            raise ValueError("nothing to colour yet: draw, paste a picture or dream")
        s.dye()
        t = dict(s.tint)
        if surprise:
            t = C.surprise(np.random.default_rng(), s.share)
        if of:
            n = C.amounts(s.which(of)[0]["paper"])
            top = np.argsort(-n)
            t |= dict(look="own", own=[int(c) for c in top[:max(3, min(6, int((np.cumsum(n[top]) < .9).sum()) + 1))]])
        if look:
            if look not in (C.AS_IS, *C.LOOKS) and not (look == "own" and t["own"]):
                raise ValueError(f"no look {look!r}: {C.AS_IS}, {', '.join(C.LOOKS)}")
            t["look"] = look
            if look == C.AS_IS:
                t |= dict.fromkeys(C.TURNS, 0) | dict(swaps={})
        for k, v in dict(hue=hue, heat=heat, loud=loud, light=light).items():
            if v is not None:
                t[k] = int(min(C.TURNS[k][1], max(C.TURNS[k][0], v)))
        if free:
            t["swaps"] = {} if free == "all" else {a: b for a, b in t["swaps"].items() if b != E.colour(free)}
        for pair in filter(None, swap.replace(" ", "").split(",")):
            a, _, b = pair.partition("=")
            now = C.table(t, s.share)
            t["swaps"] = t["swaps"] | {int(c): E.colour(b) for c in range(16) if now[c] == E.colour(a)}
        s.mark(tweak=next((k for k, v in dict(hue=hue, heat=heat, loud=loud, light=light).items() if v is not None), "look"))
        s.tint = s.liked = t
        s.dye()
        s.said = f"colours: {t['look'] or C.AS_IS}" + "".join(f", {k} {t[k]:+d}" for k in C.TURNS if t[k]) + (f", {len(t['swaps'])} of your own" if t["swaps"] else "") + ". D dreams it in them"
        return s.said

    @verb
    def doubt(s, share: float = .15):
        """Ask the net which cells of the canvas it is least sure of, and mark that share of them to be dreamt again."""
        if s.base is None:
            raise ValueError("no dream on the canvas yet")
        if s.busy():
            raise ValueError("the net is dreaming: wait or stop first")
        return s.doubting(s.doubted(), share)

    def doubting(s, m, share):
        s.mark()
        s.hole = m > 1 - min(1., max(.01, float(share)))
        return s.changed(f"the net doubts {int(s.hole.sum())} cells")

    @verb
    def dial(s, name: str, value: float):
        """Turn a dial. hold: how hard the sketch leans (0.2 to 2.4). wild: strange colours (0.4 to 1.5). babble: strange letters (0.2 to 1.3).
        full: how full of windows (0 to 2.2). care: passes, slower and tidier (4 to 30)."""
        if name not in E.DIALS:
            raise ValueError(f"no dial {name!r}: {', '.join(E.DIALS)}")
        lo, hi, *_ = E.DIALS[name]
        s.dials[name] = round(min(hi, max(lo, float(value))), 2)
        return s.changed(f"{name} {s.dials[name]:g}")

    @verb
    def panels(s, count: int = 0, close: int = 0):
        """How many dream windows, 1 to 9. They dream up to three at a time. close: take that one window away instead."""
        if close:
            i = s.slot(close)
            if len(s.ways) == 1:
                raise ValueError("the last dream window stays")
            s.drop(s.offers[i])
            for v in (s.ways, s.nets, s.offers):
                del v[i]
        elif 1 <= int(count) <= MOST:
            for o in s.offers[int(count):]:
                s.drop(o)
            s.ways = (s.ways + WAYS[len(s.ways):])[:int(count)]
            s.nets = (s.nets + ["desks"] * MOST)[:int(count)]
            s.fit()
        else:
            raise ValueError(f"1 to {MOST} dream windows, or close=NUMBER")
        s.said = f"{len(s.ways)} dream window{'s' * (len(s.ways) > 1)}"
        return s.said

    @verb
    def view(s, what: str):
        """Change what the open page shows, not the desk. what: tidy, bigger or smaller (the dream windows), a tab of the dials (colours, net, picture, earlier),
        a window's number to see that dream large on the canvas, or canvas to stop that."""
        w = str(what).strip().lower()
        if w.isdigit():
            s.which(w)
        elif w not in ("tidy", "bigger", "smaller", "colours", "net", "picture", "earlier", "canvas"):
            raise ValueError("view tidy, bigger, smaller, colours, net, picture, earlier, canvas or a window's number")
        return s.page(dict(kind="view", what=w), f"view: {w}")

    @verb
    def place(s, window: str, x: int, y: int, size: float = 0):
        """Move a window on the open page. window: tools, canvas, dials or a dream window's number. x, y: its top left corner in characters, below the menu y is 1.
        size: 1, 0.5 or 0.25 of a full screen, for the canvas (1 or 0.5) and the dreams."""
        w = str(window).strip().lower()
        if w not in ("tools", "canvas", "dials"):
            if not w.isdigit():
                raise ValueError("place tools, canvas, dials or a dream window's number")
            w = f"o{s.slot(w) + 1}"
        if float(size) not in (0, 1, .5, .25) or size and w in ("tools", "dials") or w == "canvas" and float(size) == .25:
            raise ValueError("size 1, 0.5 or 0.25; the canvas 1 or 0.5; tools and dials have one size")
        return s.page(dict(kind="place", id=w, x=int(x), y=int(y), k=float(size)), f"window {window} at {int(x)},{int(y)}")

    def page(s, d, said):
        if not s.ears:
            raise ValueError("no page is open: `dream up` opens it")
        s.shout(d)
        s.said = said
        return said

    @verb
    def way(s, slot: int, way: str):
        """How a dream window treats the sketch: close, windows, odd, loose or mirror. slot: its number, or 0 for every one."""
        if way not in E.WAYS:
            raise ValueError(f"one of {', '.join(E.WAYS)}")
        for i in range(len(s.ways)) if not int(slot) else (s.slot(slot),):
            s.ways[i] = way
        return s.changed(f"{'every window' if not int(slot) else f'window {slot}'}: {way}, {E.WAYS[way]}")

    @verb
    def net(s, net: str, slot: int = 0):
        """Which net dreams in a window (left out, in every one). desks: the newest and best. beings: knows our creatures. bigger: the
        one before, darker. small: the first one, rougher. each: a different one in every window."""
        if net not in E.NETS and net != "each":
            raise ValueError(f"net NAME [slot], one of {', '.join(E.NETS)}, each")
        for i in range(len(s.nets)) if not int(slot) or net == "each" else (s.slot(slot),):
            s.nets[i] = net if net != "each" else [*E.NETS][i % len(E.NETS)]
        return s.changed("a different net in every window" if net == "each" else f"{'every window' if not int(slot) else f'window {slot}'}: the {net} net, {E.ABOUT[net]}")

    @verb
    def live_(s, on: bool = True):
        """While on, quick drafts are dreamt every time the sketch changes."""
        s.live = bool(on)
        return s.changed(f"live {'on' if s.live else 'off'}")

    @verb
    def dream(s, ways: list = None, seed: int = 0, slot: int = 0, wait: bool = False):
        """Dream the sketch, a different way in every window. With a dream on the canvas: only what is wiped or painted is dreamt; with nothing marked,
        the whole canvas drifts. slot: only in that window. ways: other ways for this time only. seed: the same seed and sketch give the same dream.
        wait: answer when done."""
        ways = [*(ways or s.ways)][:len(s.ways)]
        s.seed = int(seed) or random.randrange(1, 99999)
        if slot:
            i = s.slot(slot)
            ways = [None] * i + [ways[i] if i < len(ways) else s.ways[i]]
        if s.timer:
            s.timer.cancel()
        s.begin(ways)
        s.said = f"dreaming, seed {s.seed}"
        return s.wait() if wait else s.said

    @verb
    def more(s, slot: int):
        """More like that one: it stays, and every other window dreams the same sketch its way, from other seeds."""
        i = s.slot(slot)
        o = s.offers[i]
        if not o:
            raise ValueError(f"window {slot} has no dream yet")
        s.seed = random.randrange(1, 99999)
        n = len(s.ways)
        s.begin([None if k == i and n > 1 else o["way"] for k in range(n)], nets=[o["net"]] * n)
        s.said = f"more like {slot}: {o['way']}"
        return s.said

    @verb
    def cross(s, a: str, b: str):
        """Two dreams made into one, three ways: side by side, one's windows in the other, and a head from one with a chest from the other. The net dreams the
        seams. a, b: a window's number, canvas or #number."""
        A, B = s.which(a)[0], s.which(b)[0]
        s.seed = random.randrange(1, 99999)
        g = np.random.default_rng(s.seed)
        s.stop()
        for i in range(len(s.ways)):
            how = ("halves", "patches", "bands")[i % 3]
            base, hole = E.crossed(A, B, how, g)
            s.put(i, E.job(np.full((H, W), -1, "i1"), [], [], "close", s.dials, s.seed + i, base, hole, s.nets[i]), how, s.nets[i], [], base, hole)
        s.said = f"crossing {a} with {b}"
        return s.said

    @verb
    def wait(s, seconds: float = 300):
        """Answer when the dreams are done."""
        end = time.time() + float(seconds)
        while (s.busy() or s.timer and s.timer.is_alive()) and not s.gone and time.time() < end:      # a draft about to start counts
            s.lock.wait(max(.05, min(.3, end - time.time())))
        return s.state()

    @verb
    def stop(s):
        """Give up the dreams being made."""
        if s.timer:
            s.timer.cancel()
        for o in s.offers:
            s.drop(o)
        s.said = "stopped"
        s.lock.notify_all()
        return s.said

    @verb
    def take(s, what: str):
        """Put a dream on the canvas, to go on from: a window's number, or #number of an earlier one. The sketch is cleared; undo brings it back."""
        c, o = s.which(what)
        s.mark()
        s.base, s.base_id = c, o["n"] if o else s.base_id
        if o and o["n"] not in s.past:
            s.past[o["n"]] = o
        s.blank()
        s.said = f"dream #{s.base_id} on the canvas: paint, wipe or write on it, then dream again"
        return s.said

    @verb
    def undo(s):
        """One step back, sketch and canvas."""
        if not s.back:
            raise ValueError("nothing to undo")
        s.step(s.back, s.fore)
        return s.changed("one step back")

    @verb
    def redo(s):
        """One step forward again."""
        if not s.fore:
            raise ValueError("nothing to redo")
        s.step(s.fore, s.back)
        return s.changed("one step forward")

    @verb
    def papers(s, what: str = "canvas"):
        """The colours of a screen without its letters: fifty rows of hex digits. what: as for look."""
        return E.rows(s.which(what)[0]["paper"])

    @verb
    def look(s, what: str = "canvas", out: str = "", text: bool = False):
        """See it. what: canvas, sketch, a window's number, all (every dream side by side) or #number. A PNG at out; or text: the letters only."""
        if str(what) == "all":
            im = s.sheet()
        else:
            c, _ = s.which(what)
            if text:
                return E.text(c)
            im = E.picture(c, 1)
        b = io.BytesIO()
        im.save(b, "PNG")
        if out:
            Path(out).expanduser().write_bytes(b.getvalue())
            return str(Path(out).expanduser().resolve())
        return dict(png=base64.b64encode(b.getvalue()).decode())

    @verb
    def save(s, what: str = "canvas", name: str = "", show: bool = False):
        """Keep a dream as a PNG at twice the size (1280 x 1600). Beside it, in the folder data: its cells (.npz) and all it takes to dream it again
        (.json). what: as for look; all is one PNG of every dream. show: point at it in the Finder (Mac)."""
        c, o = (None, None) if str(what) == "all" else s.which(what)
        name = clean(name)
        f, i = SAVES / name, 2
        while f.with_suffix(".png").exists() or kept(f.name, ".npz"):
            f, i = SAVES / f"{name}-{i}", i + 1
        (E.picture(c, 2) if c else s.sheet()).save(f.with_suffix(".png"))
        data = SAVES / "data" / f.name
        data.parent.mkdir(exist_ok=True)
        had = o and o["base"]
        if c:
            np.savez_compressed(data.with_suffix(".npz"), **c, **({"hole": o["hole"], **{f"base_{k}": v for k, v in had.items()}} if had else {}))
        if o:
            data.with_suffix(".json").write_text(json.dumps(o["job"] | dict(moved=[int(v) for v in C.between(o["lut"], s.lut, s.share)] if str(what).strip().isdigit() else list(range(16)), made=time.strftime("%Y-%m-%d %H:%M"))))
        s.said = f"saved {f.name}.png"
        if show and sys.platform == "darwin":
            subprocess.run(["open", "-R", str(f.with_suffix(".png"))], capture_output=True)
        return str(f.with_suffix(".png"))

    @verb
    def film(s, what: str = "1", name: str = "", show: bool = False):
        """A film (GIF, 640 x 800) of a dream forming out of its sketch. what: a window's number or #number. show: point at it in the Finder (Mac)."""
        end, o = s.which(what)
        if not o or not o.get("film"):
            raise ValueError("no film of that one: only dreams made here since the last update have it")
        name, i = clean(name), 2
        f = SAVES / f"{name}.gif"
        while f.exists():
            f, i = SAVES / f"{name}-{i}.gif", i + 1
        first = E.asked(o["job"], o["base"])
        frames = [first]
        for x in o["film"]:
            x = zlib.decompress(x)
            ch, k = np.frombuffer(x[:8000], "<u2").reshape(H, W), np.frombuffer(x[8000:], "u1").reshape(H, W)
            c = dict(ch=ch.astype("u4"), ink=k & 15, paper=k >> 4)
            frames.append({q: np.where(ch == 0xFFFF, first[q], c[q]) for q in c})
        frames = [s.seen(c, o["lut"]) if str(what)[:1] != "#" else c for c in frames] + [end]
        f.parent.mkdir(parents=True, exist_ok=True)
        E.gif(frames, f)
        if show and sys.platform == "darwin":
            subprocess.run(["open", "-R", str(f)], capture_output=True)
        s.said = f"saved {f.name}"
        return str(f)

    @verb
    def monodraw(s, what: str = "canvas", name: str = "", texture: bool = False, show: bool = False):
        """Write a dream as a Monodraw drawing (.monojson) of named layers: each patch of colour a group of its words, lines, texture and colour.
        Monodraw shows no colour behind a letter, so the texture layers come switched off; texture: switched on. show: open it in Monodraw (Mac)."""
        c, _ = s.which(what)
        name, i = clean(name), 2
        f = SAVES / f"{name}.monojson"
        while f.exists():
            f, i = SAVES / f"{name}-{i}.monojson", i + 1
        monodraw.write(c, f, texture)
        if show and sys.platform == "darwin" and subprocess.run(["open", "-a", "Monodraw", str(f)], capture_output=True).returncode:
            subprocess.run(["open", "-R", str(f)])                # no Monodraw here: show the file
        s.said = f"drawn for Monodraw: {f.name}"
        return str(f)

    @verb
    def open_(s, file: str):
        """Put a saved dream (.npz) on the canvas."""
        p = kept(file, ".npz")
        if not p:
            raise ValueError(f"no saved dream {file!r}: `saved` lists them")
        z = np.load(p)
        if z["ch"].shape != (H, W):
            raise ValueError(f"{p.name} is {z['ch'].shape[1]} x {z['ch'].shape[0]}; the studio works at 80 x 50")
        s.mark()
        s.base, s.base_id = dict(ch=z["ch"].astype("u4"), ink=z["ink"].astype("u1"), paper=z["paper"].astype("u1")), None
        s.blank()
        s.said = f"opened {p.stem}"
        return s.said

    @verb
    def saved(s):
        """The names of the saved dreams, newest first."""
        return [p.stem for p in sorted([*SAVES.glob("*.npz"), *SAVES.glob("data/*.npz")], key=lambda p: -p.stat().st_mtime)]

    @verb
    def again(s, file: str):
        """Dream a saved dream again from its .json, in window 1, and say if every cell is the same."""
        p = kept(file, ".json")
        if not p:
            raise ValueError(f"no recipe for {file!r}: `saved` lists the dreams")
        jb, z = json.loads(p.with_suffix(".json").read_text()), np.load(p.with_suffix(".npz"))
        base = {k: z[f"base_{k}"] for k in ("ch", "ink", "paper")} if "base_ch" in z else None
        s.put(0, jb, jb["way"], jb.get("net", "desks"), jb["words"], base, z["hole"] if base else np.zeros((H, W), bool))
        o = s.offers[0]
        s.tell()
        s.wait()
        if not o["cells"]:
            raise ValueError(f"the dream {o['state']}: {o.get('why')}")
        now = C.recolour(o["cells"], np.array(jb.get("moved", range(16))))
        same = float(np.mean([now[k] == z[k] for k in ("ch", "paper", "ink")]))
        s.said = "every cell the same" if same == 1 else f"{same:.1%} the same"
        return s.said

    def call(s, name, args):
        if name not in VERBS:
            raise ValueError(f"no verb {name!r}: {', '.join(VERBS)}")
        f = getattr(type(s), VERBS[name].__name__)
        known = {p.name: p for p in list(inspect.signature(VERBS[name]).parameters.values())[1:]}
        for k in args:
            if k not in known:
                raise ValueError(f"{name} knows no {k!r}: {', '.join(known) or 'it takes nothing'}")
        lacking = [k for k, p in known.items() if p.default is p.empty and args.get(k) is None]
        if lacking:
            raise ValueError(f"{name} needs {', '.join(lacking)}")
        cast = {}
        for k, v in args.items():
            t = known[k].annotation
            if v is None:
                continue
            if t is bool:
                v = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes", "on")
            elif t is list:
                v = v if isinstance(v, list) else [q for q in re.split(r"[,\s]+", str(v)) if q]
            elif t in (int, float, str):
                v = t(float(v)) if t is int and not isinstance(v, int) else t(v)
            cast[k] = v
        with s.lock:
            out = f(s, **cast)
        if name not in ("state", "look", "wait", "saved"):
            s.tell()
        return out


class Door(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    studio, port = None, 0

    def log_message(s, *a):
        pass

    def ours(s):
        """Only this computer, and never a web page from somewhere else: verbs read and write files."""
        here = {f"127.0.0.1:{s.port}", f"localhost:{s.port}"}
        o = s.headers.get("Origin")
        return s.headers.get("Host") in here and (o is None or o.split("//")[-1] in here)

    def answer(s, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        s.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")):
            s.send_header(k, v)
        s.end_headers()
        try:
            s.wfile.write(body)
        except OSError:                                           # whoever asked has gone
            pass

    def do_GET(s):
        if not s.ours():
            return s.answer(403, {"error": "only from this computer"})
        path = s.path.split("?")[0]
        if path == "/events":
            return s.events()
        if path == "/api":
            return s.answer(200, dict(verbs=spec(), names=E.NAMES, ways=E.WAYS, nets=E.ABOUT, dials=E.DIALS, looks=[C.AS_IS, *C.LOOKS], turns=C.TURNS, heads=E.heads(), saves=str(SAVES), pages=len(s.studio.ears), pid=os.getpid()))
        f = PAGE / ("index.html" if path == "/" else path.lstrip("/"))
        kinds = dict(html="text/html; charset=utf-8", css="text/css; charset=utf-8", js="text/javascript; charset=utf-8", json="application/json", woff2="font/woff2")
        if f.parent != PAGE or not f.is_file():
            return s.answer(404, {"error": "not here"})
        s.answer(200, f.read_bytes(), kinds.get(f.suffix[1:], "application/octet-stream"))

    def do_POST(s):
        if not s.ours() or "json" not in s.headers.get("Content-Type", ""):
            return s.answer(403, {"error": "only from this computer, as JSON"})
        n = int(s.headers.get("Content-Length") or 0)
        if n > 60_000_000:
            s.close_connection = True
            return s.answer(413, {"error": "too big"})
        try:
            a = json.loads(s.rfile.read(n) or b"{}")
            s.answer(200, {"ok": s.studio.call(s.path.removeprefix("/api/"), a)})
        except (ValueError, TypeError, KeyError, OSError) as e:
            s.answer(400, {"error": str(e)})

    def events(s):
        q = queue.Queue()
        s.send_response(200)
        s.send_header("Content-Type", "text/event-stream")
        s.send_header("Cache-Control", "no-store")
        s.send_header("Connection", "close")
        s.end_headers()
        s.close_connection = True
        with s.studio.lock:
            s.studio.ears.append(q)
            q.put(f"data: {json.dumps(s.studio.all())}\n\n".encode())
        try:
            while True:
                try:
                    line = q.get(timeout=15)
                except queue.Empty:
                    line = b": still here\n\n"
                s.wfile.write(line)
                s.wfile.flush()
        except OSError:
            pass
        finally:
            s.studio.ears.remove(q)


def main(port):
    Door.port = port
    door = ThreadingHTTPServer(("127.0.0.1", port), Door)          # the port first: a second studio ends here, before it loads any net
    door.daemon_threads = True
    Door.studio = Studio()
    print(f"dream studio on http://127.0.0.1:{port}", flush=True)
    try:
        door.serve_forever()
    except KeyboardInterrupt:
        Door.studio.put_away()


if __name__ == "__main__":
    main(int(sys.argv[1]))
