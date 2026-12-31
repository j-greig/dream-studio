"""The studio inside a web page. The same desk and the same verbs as serve.py, in Python that runs in the visitor's own browser (Pyodide); the dreaming is
steered here and done by a second worker that holds the nets. Nothing is sent anywhere. web/desk.js is the other half of this file.

`out` hands messages to JavaScript: out.page(text), out.dreamer(bytes), out.later(id, ms).
"""
import base64, json, os, pickle, shutil
from pathlib import Path
import numpy as np
import engine as E, serve, think
from serve import C, Studio, VERBS

SHELL_ONLY = {"wait", "again"}                                    # these answer when a dream is done; a page is told instead


class Line:
    """The way to the dreamer, shaped like the pipe of serve.py."""
    def __init__(s, out):
        s.out = out

    def send(s, m):
        s.out.dreamer(pickle.dumps(m))


class Later:
    def __init__(s, at, n):
        s.at, s.n = at, n

    def cancel(s):
        s.at.pop(s.n, None)

    def is_alive(s):
        return s.n in s.at


class Here(Studio):
    def __init__(s, out, light=False):
        s.out, s.at_, s.n_, s.share_ = out, {}, 0, 0
        s.fresh()
        s.many, s.at = 1, [None]
        s.fetch_out()
        s.hands = [(None, Line(out))]
        if light:                                                 # a phone: the net that is quick to fetch and to run
            s.nets = ["small"] * len(s.nets)

    def shout(s, d):
        s.out.page(json.dumps(d))

    def page(s, d, said):
        s.shout(d)
        s.said = said
        return said

    def later(s, seconds, f):
        s.n_ += 1
        s.at_[s.n_] = f
        s.out.later(s.n_, int(seconds * 1000))
        return Later(s.at_, s.n_)

    def rung(s, n):
        f = s.at_.pop(n, None)
        if f:
            f()

    def got(s, raw):
        kind, n, x = pickle.loads(raw)
        if kind == "doubt":                                       # asked for earlier; the canvas may have gone meanwhile
            if s.base is not None:
                s.doubting(x, s.share_)
            s.tell()
        else:
            s.heard(0, kind, n, x)

    def doubt(s, share: float = .15):
        if s.base is None:
            raise ValueError("no dream on the canvas yet")
        if s.busy():
            raise ValueError("the net is dreaming: wait or stop first")
        s.share_ = share
        s.hands[0][1].send(("doubt", 0, s.base))
        s.said = "asking the net what it doubts"
        return s.said

    def file(s, path):
        """(name, bytes) of what a verb has just written. Its cells and recipe stay in the page's own store, so it can be opened again."""
        p = Path(path)
        raw = p.read_bytes()
        p.unlink()
        return p.name, raw

    def put_away(s):
        """Keep the desk without disturbing it: dreams on their way are kept as stopped."""
        was = s.offers
        s.offers = [o | dict(state="stopped") if o and o["state"] == "dreaming" else o for o in was]
        s.offers = [o and {k: v for k, v in o.items() if k != "film"} for o in s.offers]
        past, back, fore = s.past, s.back, s.fore
        s.past = {n: {k: v for k, v in o.items() if k not in ("film", "base")} | dict(base=None) for n, o in list(past.items())[-40:]}
        s.back, s.fore = [{k: v for k, v in b.items() if k != "offers"} for b in back[-20:]], []
        try:
            f = serve.SAVES / "data/desk.pkl"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(pickle.dumps({k: getattr(s, k) for k in s.KEPT}))
        finally:
            s.offers, s.past, s.back, s.fore = was, past, back, fore

    def forget(s):
        shutil.rmtree(serve.SAVES / "data", ignore_errors=True)


def about():
    return json.dumps(dict(verbs={k: v for k, v in serve.spec().items() if k not in SHELL_ONLY}, names=E.NAMES, ways=E.WAYS, nets=E.ABOUT, dials=E.DIALS, looks=[C.AS_IS, *C.LOOKS], turns=C.TURNS, heads=E.heads(), online=True))


# ---- dreaming, between the desk's other work

class Stopped(Exception):
    pass


async def dreams(raw, ask, tell, stopped, light=False):
    """Answer one message of the desk's. ask(what, net, ...) is JavaScript running a net; tell(bytes) goes back to the desk.
    light: on a phone one net dreams alone, without the push away from the older one."""
    from pyodide.ffi import to_js
    kind, n, x = pickle.loads(raw)
    say = lambda *m: tell(pickle.dumps(m))
    ints = lambda a: to_js(np.ascontiguousarray(a, "i8").ravel())

    async def run(asking):
        try:
            q = next(asking)
            while True:
                if stopped():
                    raise Stopped
                if q[0] == "see":
                    r = await ask("see", q[1], ints(q[2]), ints(q[3]))
                    a = None, np.asarray(r.to_py(), "f4").reshape(256, 50, 80)          # what it saw stays with the net
                else:
                    at = np.resize(q[4], -(-len(q[4]) // 500) * 500)                        # by the 500, so the graphics chip meets few sizes
                    r = await ask("say", q[1], None, ints(q[3]), ints(at))
                    a = np.asarray(r.to_py(), "f4").reshape(-1, len(at))[:, :len(q[4])]
                q = asking.send(a)
        except StopIteration as e:
            return e.value
    try:
        if kind == "doubt":
            return say("doubt", n, await run(think.doubt(x, "small" if light else "desks")))
        jb = x["job"]
        chars = think.chars_of(jb["net"])
        if light:
            jb["recipe"]["guide"] = 0.
        say("done", n, await run(think.dream(jb["recipe"], jb["net"], jb["seed"], E.held(x["words"], x["base"], x["hole"], chars), lambda c, k, hid: say("step", n, serve.steps(chars, c, k, hid)))))
    except Stopped:
        say("stopped", n, None)
    except Exception as e:
        say("failed", n, f"{type(e).__name__}: {e}"[:200])
