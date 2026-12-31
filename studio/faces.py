"""Heads to start from: each sitter is a list of windows that lean on the net's colours and marks. The net still chooses every cell.
Units: cells of an 80 x 50 screen. `turn` -1 to 1: which way the head looks (0 is straight at us).
"""
import numpy as np
BOX = "─│┌┐└┘├┤═║╔╗╚╝"
SHADE, LINES, DOTS, WAVE, TEXT = "░▒▓", "─═≡-=", ".·:'°", "~≈∿()", "abcdefghijklmnopqrstuvwxyz ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class Head:
    """A head as planes. Every plane is a window. Widths are shares of the head, so one sitter can be long, squat, narrow."""
    def __init__(s, rng, turn=0., cx=40, top=9, w=38, h=33, jaw=.62, skin=(14,), dark=(6,), coat=(1,), back=(3,), hair=(0,), push=.75, tilt=0):
        s.r, s.t, s.cx, s.top, s.w, s.h, s.jaw = rng, turn, cx + rng.uniform(-1.5, 1.5), top + rng.uniform(-.7, .7), w * rng.uniform(.95, 1.05), h, jaw
        s.skin, s.dark, s.coat, s.back, s.hair, s.push, s.tilt = map(lambda v: list(v) if isinstance(v, tuple) else v, (skin, dark, coat, back, hair, push, tilt))
        s.L = []

    def x(s, u, v=.5):                      # u: -.5 far left to .5 far right of the head; v: 0 top, 1 chin
        return s.cx + u * s.w + s.tilt * (.6 - v) * s.h

    def y(s, v):
        return s.top + v * s.h

    def win(s, u0, v0, u1, v1, papers, **k):
        m = (v0 + v1) / 2
        j = k.pop("jit", .012)
        q = s.r.uniform(-j, j, 4)
        a, b = sorted((s.x(u0 + q[0], m), s.x(u1 + q[1], m)))
        s.L.append(dict(at=[round(float(z), 1) for z in (a, s.y(v0 + q[2]), b, s.y(v1 + q[3]))], papers=list(papers), push=k.pop("push", s.push), **k))
        return s

    def raw(s, x0, y0, x1, y1, papers, **k):
        s.L.append(dict(at=[x0, y0, x1, y1], papers=list(papers), push=k.pop("push", s.push), **k))
        return s

    # the usual order: ground, back of the hair, neck, coat, planes, features, front of the hair
    def ground(s, *more, **k):
        s.raw(0, 1, 80, 49, s.back, push=k.pop("push", s.push * .75), **k)
        for m in more:
            s.raw(*m[:4], m[4], **({"shadow": True, "frame": True} | (m[5] if len(m) > 5 else {})))
        return s

    def neck(s, wide=.42, papers=None, long=1.):
        d = s.t * -.06
        return s.win(d - wide / 2, .8, d + wide / 2, 1.12 * long, papers or s.dark)

    def body(s, y=.0, collar=None, wide=1., split=None):
        t = s.y(1.03) + y
        c = s.cx - s.t * 3
        s.raw(c - 30 * wide, t + 2.5, c + 30 * wide, 49, s.coat, frame=True, shadow=False)
        s.raw(c - 21 * wide, t, c + 21 * wide, 49, s.coat, frame=True)
        if split:
            s.raw(c, t, c + 30 * wide, 49, split, frame=True)
        if collar:
            s.raw(c - 12, t - .5, c - 2 + s.t * 4, t + 5, collar, frame=True, shadow=True)
            s.raw(c + 2 + s.t * 4, t - .5, c + 12, t + 5, collar, frame=True, shadow=True)
        return s

    def planes(s, marks=None, front=None, side=None):
        """Light front, darker side. Turned heads: the front slides the way they look, and the far edge steps in at the eye, out at the cheek."""
        t, a = s.t, abs(s.t)
        g = 1 if t >= 0 else -1
        front, side = front or s.skin, side or s.dark
        j = s.jaw / 2
        k = dict(push=s.push * 1.2, clean=True)
        if a < .15:
            s.win(-.5, .06, .5, .7, front, frame=True, shadow=True, marks=marks, **k)
            s.win(-.42, .6, .42, .86, front, **k)
            s.win(-j, .8, j, 1., front, **k)
            return s.win(.3, .16, .5, .7, side, **k).win(.27, .68, .42, .86, side, **k).win(j - .08, .84, j, 1., side, **k)
        s.win(-.5 * g, .04, .1 * g, .6, side, shadow=True, **k)
        s.win(-.38 * g, .5, .1 * g, .8, side, **k)
        s.win(-.2 * g, .7, .2 * g, .95, side, **k)
        s.win(-.12 * g, .04, .46 * g, .35, front, frame=True, marks=marks, **k)   # brow
        s.win(-.1 * g, .3, .4 * g, .5, front, **k)                                # socket, the far edge steps in
        s.win(-.08 * g, .47, .46 * g, .68, front, **k)                            # cheek
        s.win(-.04 * g, .64, .38 * g, .86, front, **k)                            # lips
        return s.win(.02 * g, .82, .33 * g, 1.02, front, **k)                     # chin

    def spots(s):
        """Where the eyes, nose and mouth go: near eye, far eye, widths, middle line."""
        t, a = s.t, min(1, abs(s.t) / .7)
        if a < .2:
            return dict(mid=0, l=-.22, r=.2, wl=.2, wr=.2)
        g = 1 if t > 0 else -1
        near, far = ((.2 - .2) * a - .2 * (1 - a)) * g, (.34 * a + .2 * (1 - a)) * g
        n, f = ("l", "r") if g > 0 else ("r", "l")
        return {"mid": .2 * a * g, n: near, f: far, "w" + n: .21, "w" + f: .2 - .07 * a}

    def eyes(s, white=(15,), pupil=(0,), v=.42, tall=.11, look=0., lid=None, brow=None, kind="window", brow_tilt=0., pw=.38, only="lr", wide=1.):
        p = s.spots()
        tall = max(tall, .1)
        for k in only:
            c, w = p[k], p["w" + k] * wide
            sg = -1 if k == "l" else 1
            s.win(c - w / 2, v - tall / 2, c + w / 2, v + tall / 2, white, frame=kind == "window", shadow=kind == "window", bar=lid, jit=.004, push=s.push * 1.7, clean=True)
            q = c + look * w * .3
            s.win(q - w * pw / 2, v - tall * .42 + (tall * .25 if lid else 0), q + w * pw / 2, v + tall * .5, pupil, jit=.003, push=s.push * 2, clean=True)
            if brow:
                b = brow_tilt * sg
                s.win(c - w * .62, v - tall / 2 - .085 + b * -.03, c, v - tall / 2 - .03 + b * -.03, brow, jit=.004, push=s.push * 1.6, clean=True)
                s.win(c, v - tall / 2 - .085 + b * .03, c + w * .62, v - tall / 2 - .03 + b * .03, brow, jit=.004, push=s.push * 1.6, clean=True)
        return s

    def nose(s, papers=None, side=None, long=.24, wide=.12, v=.42, tip=None):
        """A stepped wedge: a lit ridge, the near side dark and wider lower down."""
        m, t = s.spots()["mid"], s.t
        g = 1 if t >= 0 else -1
        a = min(1, abs(t) / .7)
        papers, side = papers or s.skin, side or s.dark
        k = dict(jit=.003, push=s.push * 1.6, clean=True)
        e = wide * (.35 + .75 * a)
        s.win(m - .055 * g, v - .02, m, v + long * .5, side, **k)
        s.win(m - .09 * g, v + long * .45, m, v + long, side, **k)
        s.win(m, v - .06, m + .05 * g, v + long, papers, **k)
        s.win(m - .02 * g, v + long * .55, m + e * g, v + long, tip or papers, frame=True, **k)
        return s.win(m - .09 * g, v + long, m + e * g, v + long + .035, [0] if 0 not in s.dark else side, **k)

    def mouth(s, lip=(4,), inside=None, v=.8, wide=.3, tall=.07, off=0., marks=None):
        m = s.spots()["mid"] * .95 + off
        w = wide * (1 - abs(s.t) * .2)
        s.win(m - w / 2, v - tall / 2, m + w / 2, v + tall / 2, lip, frame=tall > .06, jit=.004, push=s.push * 1.7, clean=True)
        if inside:
            s.win(m - w * .38, v - tall * .25, m + w * .38, v + tall * .25, inside, jit=.002, marks=marks, push=s.push * 1.9)
        return s

    def ear(s, papers=None, both=False):
        g = 1 if s.t >= 0 else -1
        for q in ([-g, g] if both or abs(s.t) < .15 else [-g]):
            u = q * .5 if abs(s.t) < .15 else q * .26
            s.win(u - .06, .38, u + .06, .6, papers or s.skin, frame=True, shadow=True, push=s.push * 1.4).win(u - .02, .44, u + .03, .55, s.dark, jit=.002, push=s.push * 1.4)
        return s


P = {}
def sitter(f):
    P[f.__name__] = f
    return f


@sitter
def archivist(r):          # three-quarter right. Remembers everything, slightly disappointed. Hair is a cascade of files.
    h = Head(r, turn=.7, skin=(12,), dark=(6,), coat=(8,), back=(3,), hair=(0,), w=50, h=34, top=9, cx=36)
    h.ground((62, 30, 77, 40, [1]))
    for i in range(4):
        h.win(-.62 + i * .03, -.12 + i * .16, -.24, .2 + i * .17, [0] if i % 2 else [8], frame=True, shadow=True, marks=LINES)
    h.neck(wide=.36).body(collar=[15]).planes().ear().eyes(lid=[4], look=.4, pupil=[1], brow=[0], tall=.13).nose(tip=[13]).mouth(lip=[4], wide=.26, tall=.06, v=.82)
    return h.win(-.5, -.12, .5, .1, [0], frame=True, bar=[13], shadow=True, marks=LINES).win(-.52, .04, -.32, .34, [0], frame=True, marks=LINES).L


@sitter
def switchboard(r):        # facing us. Talks to forty people at once; the mouth is a row of keys.
    h = Head(r, turn=0, skin=(13,), dark=(5,), coat=(1,), back=(8,), w=40, jaw=.7)
    h.ground((2, 4, 16, 20, [0], dict(marks=DOTS)), (64, 8, 78, 26, [0], dict(marks=DOTS)))
    h.win(-.6, -.12, .6, .3, [1], frame=True, shadow=True).neck().body(collar=[11]).planes()
    h.win(-.68, .32, -.46, .68, [11], frame=True, shadow=True).win(.46, .32, .68, .68, [11], frame=True, shadow=True)
    h.win(-.52, -.06, .52, .14, [1], frame=True, bar=[11], marks=WAVE)
    h.eyes(tall=.13, look=-.6, pupil=[1], brow=[1], brow_tilt=1).nose()
    return h.mouth(lip=[0], inside=[15], wide=.46, tall=.13, marks="│║▌█").L


@sitter
def nightclerk(r):         # looks left. Awake since 1987. Two black terminals for glasses.
    h = Head(r, turn=-.6, skin=(7,), dark=(8,), coat=(4,), back=(1,), w=48, h=36, top=8, jaw=.5, cx=43)
    h.ground((4, 32, 18, 42, [13]))
    h.win(-.1, -.12, .58, .55, [6], frame=True, shadow=True, marks=SHADE).neck(wide=.34).body(collar=[10]).planes().ear()
    p = h.spots()
    h.nose(long=.28, tip=[13])
    for k in "lr":
        w = p["w" + k] * .62
        h.win(p[k] - w, .31, p[k] + w, .54, [0], frame=True, shadow=True, clean=True, push=1.5, jit=.003).win(p[k] - w * .75, .4, p[k] + w * .2, .46, [10], push=1.6, jit=.003)
    h.win(p["r"] + .1, .38, .3, .43, [0], jit=.002, push=1.4)
    h.mouth(lip=[4], wide=.24, tall=.06, v=.83)
    return h.win(-.46, -.12, .46, .12, [6], frame=True, shadow=True, marks=SHADE).L


@sitter
def twominds(r):           # facing us. One face, two people, one is winning.
    h = Head(r, turn=0, skin=(14,), dark=(14,), coat=(5,), back=(0,), w=42, jaw=.66)
    h.ground((0, 1, 40, 49, [6], dict(frame=False, shadow=False)), (40, 1, 80, 49, [3], dict(frame=False, shadow=False)))
    h.neck().body(split=[10]).planes()
    h.win(0, .06, .5, .72, [9], frame=True).win(0, .66, .42, .88, [9]).win(0, .84, .33, 1., [9])
    h.win(-.54, -.1, .02, .16, [4], frame=True, shadow=True, marks=LINES).win(-.02, -.16, .56, .1, [15], frame=True, shadow=True, marks=WAVE).win(.42, .04, .58, .5, [15], frame=True)
    h.eyes(only="l", pupil=[4], brow=[4], brow_tilt=1, tall=.09).eyes(only="r", white=[0], pupil=[14], tall=.17, brow=[15], brow_tilt=1)
    h.nose(papers=[9], side=[6]).win(-.2, .77, 0, .82, [4], jit=.003).win(0, .74, .24, .86, [0], frame=True)
    return h.win(.03, .76, .2, .79, [15], jit=.002).L


@sitter
def lighthouse(r):         # three-quarter left, chin up. Very long neck, tiny hat. Certain of everything.
    h = Head(r, turn=-.75, skin=(15,), dark=(7,), coat=(12,), back=(9,), w=44, h=27, top=9, jaw=.5, cx=44)
    h.ground((62, 22, 78, 36, [1]))
    c = h.cx
    h.raw(c - 7, 32, c + 9, 46, [7], frame=True, marks=LINES, shadow=True, push=1.)
    h.raw(c - 26, 43, c + 28, 49, [12], frame=True, shadow=True).raw(c - 13, 40, c + 15, 44, [14], frame=True, shadow=True)
    h.planes().win(.26, -.02, .56, .66, [4], frame=True, shadow=True, marks=WAVE).ear()
    h.eyes(tall=.15, look=-.6, pupil=[1], lid=[12], brow=[4], v=.4).nose(long=.26, wide=.17, tip=[12]).mouth(lip=[4], wide=.24, tall=.09, v=.82)
    return h.win(-.46, -.04, .5, .1, [0], frame=True, shadow=True, push=1.).win(-.2, -.26, .3, -.02, [0], frame=True, bar=[14], shadow=True, push=1.).L


@sitter
def choir(r):              # facing us. Five eyes that disagree about where to look.
    h = Head(r, turn=0, skin=(11,), dark=(3,), coat=(13,), back=(5,), w=40, h=35, jaw=.74, top=8)
    h.ground().neck().body(collar=[0]).planes()
    h.win(-.58, -.1, .58, .1, [0], frame=True, shadow=True, marks=DOTS).win(-.6, .04, -.42, .8, [0], frame=True).win(.42, .04, .6, .8, [0], frame=True)
    for u, v, w, l in ((-.2, .42, .2, -.3), (.2, .42, .2, .3), (0, .24, .2, 0), (-.27, .24, .14, .3), (.27, .24, .14, -.3)):
        h.win(u - w / 2, v - .06, u + w / 2, v + .06, [15], frame=True, shadow=True, bar=[12], jit=.006)
        h.win(u + l * w * .5 - .035, v - .02, u + l * w * .5 + .035, v + .055, [0], jit=.003)
    return h.nose(v=.46, long=.2).mouth(lip=[12], inside=[0], wide=.3, tall=.13).L


@sitter
def gardener(r):           # three-quarter right, calm, eyes shut. Moss for hair, a beard that is a page of text.
    h = Head(r, turn=.55, skin=(6,), dark=(4,), coat=(1,), back=(7,), w=50, h=33, top=9, jaw=.6, cx=37)
    h.ground((64, 26, 78, 40, [14]))
    h.win(-.62, -.06, -.2, .7, [2], frame=True, marks=WAVE, shadow=True).neck().body().planes().ear(papers=[6])
    h.win(-.26, .7, .42, 1.12, [10], frame=True, shadow=True, marks=TEXT, push=1.).win(-.12, 1.05, .34, 1.28, [10], frame=True, marks=TEXT)
    p = h.spots()
    for k in "lr":
        w = p["w" + k] / 2
        h.win(p[k] - w, .4, p[k] + w, .47, [0], jit=.002, push=1.6, clean=True).win(p[k] - w * 1.15, .26, p[k] + w * 1.15, .33, [2], jit=.003, push=1.4)
    h.nose(long=.24, tip=[12], side=[4]).mouth(lip=[12], v=.8, wide=.26, tall=.07)
    return h.win(-.6, -.14, .2, .14, [2], frame=True, shadow=True, marks=WAVE).win(-.04, -.18, .5, .1, [2], frame=True, bar=[14], shadow=True, marks=WAVE).L


@sitter
def alarm(r):              # facing us, too close. Has just remembered the oven.
    h = Head(r, turn=0, skin=(14,), dark=(12,), coat=(4,), back=(4,), w=52, h=41, top=5, jaw=.66)
    h.ground().win(-.58, -.1, .58, .4, [0], frame=True, shadow=True).neck().planes()
    h.win(-.54, -.1, .54, .1, [0], frame=True, marks="/\\|│")
    h.eyes(tall=.24, wide=1.25, pw=.22, pupil=[0], brow=[0], brow_tilt=-1.4, v=.4).nose(long=.22, v=.5)
    return h.mouth(lip=[4], inside=[0], wide=.26, tall=.2, v=.85).L


@sitter
def duchess(r):            # three-quarter left. Enormous hair of stacked windows, one earring worth more than the house.
    h = Head(r, turn=-.6, skin=(15,), dark=(12,), coat=(0,), back=(2,), w=40, h=29, top=15, jaw=.5, cx=39)
    h.ground()
    for x0, y0, x1, y1, p in ((16, 8, 44, 18, 5), (24, 2, 56, 12, 13), (40, 6, 70, 20, 13), (50, 16, 72, 32, 5), (52, 28, 68, 42, 13)):
        q = r.uniform(-1.2, 1.2, 4)
        h.raw(x0 + q[0], y0 + q[1], x1 + q[2], y1 + q[3], [p], frame=True, shadow=True, marks=WAVE)
    h.neck(wide=.34).body(collar=[14], wide=.9).planes().ear().eyes(tall=.16, lid=[9], pupil=[0], look=-.4, brow=[5], brow_tilt=.8).nose().mouth(lip=[4], wide=.22, tall=.1, v=.83)
    return h.win(.2, .62, .33, .86, [14], frame=True, shadow=True, push=1.3).win(-.46, -.1, .4, .12, [13], frame=True, marks=WAVE, shadow=True).L


@sitter
def cyclops(r):            # facing us. One vast patient eye that is a whole application.
    h = Head(r, turn=0, skin=(9,), dark=(1,), coat=(6,), back=(7,), w=40, h=34, jaw=.8)
    h.ground((3, 28, 14, 42, [12]), (66, 5, 78, 15, [12])).neck().body(collar=[12]).planes()
    h.win(-.5, -.06, .5, .1, [0], frame=True, shadow=True)
    h.win(-.36, .18, .36, .56, [15], frame=True, shadow=True, bar=[4]).win(-.17, .25, .17, .54, [10], frame=True).win(-.08, .31, .08, .48, [0], jit=.004)
    return h.nose(v=.6, long=.1, wide=.16).mouth(lip=[13], wide=.36, tall=.07, v=.84).ear().L


@sitter
def apprentice(r):         # three-quarter right, looking up. Big ear, spots, fringe, new badge.
    h = Head(r, turn=.5, skin=(12,), dark=(4,), coat=(2,), back=(11,), w=46, h=31, top=11, jaw=.56, cx=37)
    h.ground((62, 4, 78, 14, [15])).win(-.56, -.05, -.1, .5, [14], frame=True, shadow=True, marks=LINES).neck(wide=.3).body(collar=[15]).planes()
    h.win(-.42, .36, -.18, .68, [12], frame=True, shadow=True, push=1.2).win(-.34, .44, -.24, .6, [4], push=1.2)
    h.eyes(tall=.2, look=.5, pupil=[1], v=.42, pw=.45).nose(long=.2, wide=.15, tip=[13]).mouth(lip=[0], inside=[15], wide=.32, tall=.12, v=.83)
    c = h.cx
    h.raw(c + 9, 43, c + 19, 48, [14], frame=True, shadow=True, push=1.)
    return h.win(-.54, -.14, .5, .1, [14], frame=True, shadow=True, marks=LINES).win(.08, .0, .3, .22, [14], frame=True).L


@sitter
def undertaker(r):         # facing us. Thin, polite, top hat. The kindest one here.
    h = Head(r, turn=0, skin=(7,), dark=(3,), coat=(0,), back=(13,), w=36, h=32, top=14, jaw=.5)
    h.ground((4, 28, 17, 40, [5])).neck(wide=.3).body(collar=[15]).planes().ear()
    h.eyes(tall=.13, white=[15], pupil=[5], look=0, lid=[0], brow=[0], brow_tilt=-1.3).nose(long=.26, wide=.14).mouth(lip=[5], wide=.4, tall=.07, v=.82)
    h.win(-.12, 1.02, .12, 1.12, [12], frame=True, push=1.2)
    return h.win(-.42, -.4, .42, .1, [0], frame=True, shadow=True, push=1.).win(-.68, .06, .68, .15, [0], frame=True, shadow=True, push=1.).win(-.42, -.03, .42, .05, [12], push=1.2).L


@sitter
def profile(r):            # full side view, facing right. The forger: the whole face is one stepped edge.
    h = Head(r, turn=0, skin=(10,), dark=(2,), coat=(5,), back=(0,), w=44, h=36, top=8, cx=35)
    h.ground((58, 4, 77, 12, [4]))
    h.win(-.5, -.04, .12, .74, [9], frame=True, shadow=True, marks=WAVE).win(-.2, .7, .16, 1.2, [2], push=1.).body(y=1)
    k = dict(push=1.05, clean=True)
    h.win(-.1, .02, .36, .36, [10], frame=True, **k).win(-.1, .3, .31, .5, [10], **k).win(-.1, .44, .36, .68, [10], **k).win(-.06, .62, .35, .84, [10], **k).win(.0, .8, .32, 1., [10], **k)
    h.win(.3, .4, .42, .5, [10], **k).win(.3, .47, .5, .57, [10], **k).win(.3, .53, .6, .63, [10], frame=True, **k).win(.3, .63, .5, .66, [2], **k)      # nose, in steps
    h.win(.12, .34, .3, .46, [15], frame=True, shadow=True, clean=True, push=1.4).win(.22, .37, .29, .47, [4], push=1.6, clean=True).win(.08, .24, .36, .3, [1], push=1.4, clean=True)
    h.win(.16, .74, .42, .78, [12], push=1.5, clean=True).win(.16, .78, .39, .82, [4], push=1.5, clean=True)
    h.win(-.1, .4, .02, .62, [10], frame=True, shadow=True, push=1.2).win(-.06, .46, 0, .57, [2], push=1.2)
    return h.win(-.54, -.12, .34, .12, [9], frame=True, bar=[13], shadow=True, marks=WAVE).L


@sitter
def twins(r):              # two heads, one coat. They finish each other's windows.
    a = Head(r, turn=-.55, skin=(13,), dark=(5,), coat=(3,), back=(8,), w=34, h=27, top=9, cx=23)
    b = Head(r, turn=.55, skin=(14,), dark=(6,), coat=(3,), back=(8,), w=34, h=27, top=13, cx=56)
    a.ground().neck(long=1.3)
    b.neck(long=1.3)
    a.raw(8, 40, 73, 49, [3], frame=True, shadow=True).raw(34, 38, 46, 49, [15], frame=True, shadow=True)
    for h, hair, lip in ((a, [1], [4]), (b, [4], [0])):
        h.planes().ear().eyes(tall=.18, pupil=[0], look=-.5 if h is a else .5, brow=hair).nose(wide=.13).mouth(lip=lip, wide=.3, tall=.1, v=.83)
        h.win(-.52, -.16, .52, .1, hair, frame=True, shadow=True, marks=WAVE)
        g = 1 if h.t > 0 else -1
        h.win(-.56 * g, -.05, -.34 * g, .7, hair, frame=True, marks=WAVE)
    return a.L + b.L


@sitter
def oracle(r):             # facing us, veil of menus. Only the eyes and one tooth.
    h = Head(r, turn=0, skin=(5,), dark=(1,), coat=(0,), back=(12,), w=44, h=36, top=9, jaw=.7)
    h.ground().win(-.62, -.14, .62, 1.2, [0], frame=True, shadow=True, marks=LINES, push=.9).planes()
    h.win(-.44, .56, .44, 1.16, [3], frame=True, bar=[15], shadow=True, marks=TEXT, push=1.)
    h.eyes(tall=.15, white=[14], pupil=[0], pw=.26, brow=[0], wide=1.2)
    h.win(-.1, .14, .1, .26, [10], frame=True, shadow=True, push=1.4)
    return h.win(-.04, .46, .04, .6, [13], push=1.3).L


@sitter
def jukebox(r):            # three-quarter right, headphones, singing with the mouth wide. Cannot hear you.
    h = Head(r, turn=.6, skin=(11,), dark=(9,), coat=(13,), back=(6,), w=48, h=34, top=10, cx=37)
    h.ground((62, 6, 78, 20, [14])).win(-.54, -.08, -.1, .6, [5], frame=True, shadow=True, marks=SHADE).neck().body().planes()
    p = h.spots()
    for k in "lr":
        w = p["w" + k] / 2
        h.win(p[k] - w, .38, p[k] + w, .43, [0], jit=.002, push=1.6, clean=True).win(p[k] - w * .6, .34, p[k] + w * .6, .39, [0], jit=.002, push=1.5, clean=True)
    h.nose(long=.22, tip=[13]).mouth(lip=[4], inside=[0], wide=.36, tall=.24, v=.82)
    h.win(-.54, -.12, .5, .12, [5], frame=True, shadow=True, marks=SHADE)
    return h.win(-.44, .26, -.14, .72, [4], frame=True, shadow=True, push=1.2).win(-.37, .36, -.21, .62, [14], frame=True, push=1.3).win(-.34, -.14, -.22, .3, [4], push=1.2).L


@sitter
def moonface(r):           # facing us. Round, bald, tiny features. Has never once been in a hurry.
    h = Head(r, turn=0, skin=(14,), dark=(12,), coat=(9,), back=(1,), w=56, h=36, top=6)
    h.ground().body(y=1, collar=[15])
    c, t = h.cx, h.top
    h.raw(c - 27, t, c + 27, t + 36, [12], oval=True, shadow=True, push=1.).raw(c - 27, t, c + 20, t + 34, [14], oval=True, push=1., marks=DOTS)
    for u in (-.13, .1):
        h.win(u - .07, .4, u + .07, .54, [15], frame=True, shadow=True, push=1.7, clean=True).win(u - .03, .44, u + .035, .54, [0], push=1.9, clean=True)
    h.raw(c - 19, t + 21, c - 10, t + 26, [13], oval=True, push=1.2).raw(c + 7, t + 21, c + 16, t + 26, [13], oval=True, push=1.2)
    return h.win(-.05, .54, .04, .64, [12], push=1.6).mouth(lip=[4], wide=.16, tall=.09, v=.75).L


@sitter
def leaner(r):             # three-quarter left, head tipped, long hair on one side. Listening to something in the wall.
    h = Head(r, turn=-.65, tilt=.5, skin=(13,), dark=(5,), coat=(14,), back=(3,), w=42, h=33, top=9, cx=38)
    h.ground((2, 6, 16, 30, [8], dict(marks=LINES)))
    h.win(.02, -.1, .62, 1.2, [0], frame=True, shadow=True, marks=WAVE, push=.95).neck().body().planes()
    h.eyes(tall=.17, look=-.5, white=[15], pupil=[3], brow=[0]).nose(side=[5]).mouth(lip=[4], wide=.24, tall=.09, v=.82)
    h.win(-.44, -.1, .3, .12, [0], frame=True, shadow=True, marks=WAVE).win(.22, .02, .5, .92, [0], frame=True, marks=WAVE)
    return h.win(.24, .02, .46, .22, [12], frame=True, shadow=True, push=1.3).win(.3, .08, .4, .17, [14], push=1.4).L


@sitter
def halfway(r):            # half a face, very near, coming in from the edge of the screen.
    h = Head(r, turn=0, skin=(12,), dark=(4,), coat=(1,), back=(10,), w=84, h=58, top=-4, cx=72, jaw=.7)
    h.ground((4, 6, 22, 18, [2]), (6, 30, 20, 40, [15]))
    h.win(-.56, -.02, .5, .3, [1], frame=True, shadow=True, marks=WAVE).planes()
    h.win(-.38, .32, -.1, .52, [15], frame=True, shadow=True, bar=[1], push=1.2).win(-.3, .36, -.17, .51, [3], frame=True, push=1.3).win(-.26, .4, -.21, .48, [0], push=1.4)
    h.win(-.4, .22, -.08, .27, [0], push=1.3)
    return h.win(-.06, .4, .1, .7, [13], frame=True, shadow=True, push=1.1).win(-.2, .78, .2, .84, [0], push=1.3).win(-.2, .84, .2, .89, [4], push=1.3).L


@sitter
def smallest(r):           # small head low on a tall desk, everything looming over it. Runs the place.
    h = Head(r, turn=.45, skin=(15,), dark=(11,), coat=(4,), back=(9,), w=30, h=20, top=23, cx=38, jaw=.6)
    h.ground((4, 3, 34, 14, [1], dict(marks=TEXT)), (30, 6, 74, 18, [8], dict(marks=LINES)), (56, 16, 77, 34, [3]), (3, 18, 15, 38, [5]))
    h.win(-.6, -.12, -.1, .6, [6], frame=True, shadow=True, marks=WAVE).neck().body(collar=[14], wide=.7).planes().ear()
    h.eyes(tall=.24, pupil=[0], look=.3, brow=[6]).nose(long=.2, tip=[12]).mouth(lip=[4], wide=.36, tall=.12, v=.84)
    return h.win(-.56, -.2, .52, .12, [6], frame=True, shadow=True, bar=[14], marks=WAVE).L


@sitter
def fourpanes(r):          # one face through four windows that were opened on four different days.
    h = Head(r, turn=0, skin=(14,), dark=(6,), coat=(8,), back=(8,), w=46, h=38, top=6, cx=40)
    h.ground().body(y=1)
    c, m = h.cx, h.y(.52)
    for x0, y0, x1, y1, p, d in ((c - 27, 4, c - 1, m, 14, 6), (c + 1, 3, c + 26, m - 2, 13, 5), (c - 25, m + 1, c - 2, 46, 11, 3), (c, m - 1, c + 28, 45, 12, 4)):
        h.raw(x0, y0, x1, y1, [p], frame=True, shadow=True, bar=[d], push=1.)
    h.win(-.38, .28, -.12, .42, [15], frame=True, shadow=True, push=1.3).win(-.3, .31, -.2, .42, [0], push=1.5)
    h.win(.12, .22, .42, .4, [0], frame=True, shadow=True, push=1.3).win(.2, .27, .32, .36, [14], push=1.5)
    h.win(-.1, .42, .0, .7, [3], push=1.4).win(.0, .38, .12, .7, [4], push=1.4)
    return h.win(-.3, .78, -.03, .86, [1], push=1.4).win(.0, .75, .3, .88, [0], push=1.4).win(.03, .79, .26, .83, [15], push=1.5).L


@sitter
def spikes(r):             # three-quarter right. A crest of thin windows. Soft voice, terrible jokes.
    h = Head(r, turn=.65, skin=(7,), dark=(5,), coat=(0,), back=(14,), w=44, h=31, top=15, cx=36, jaw=.56)
    h.ground().neck(wide=.32).body().planes().ear()
    for i in range(7):
        u = -.4 + i * .12
        h.win(u, -.42 + abs(i - 3.4) * .05, u + .085, .1, [13 if i % 2 else 12], frame=True, shadow=True, push=1.)
    h.eyes(tall=.15, look=.3, pupil=[0], lid=[5], brow=[0], brow_tilt=-.8).nose(tip=[12]).mouth(lip=[0], wide=.28, tall=.07, v=.82, off=.02)
    return h.win(-.18, .62, -.1, .8, [14], push=1.4).L


@sitter
def diver(r):              # three-quarter left inside a round helmet. Has been down there longer than agreed.
    h = Head(r, turn=-.5, skin=(12,), dark=(6,), coat=(6,), back=(1,), w=32, h=24, top=13, cx=39, jaw=.6)
    c = h.cx
    h.ground((3, 6, 14, 14, [9]), (66, 24, 77, 34, [9]))
    h.raw(c - 30, 38, c + 30, 49, [6], frame=True, shadow=True).raw(c - 31, 4, c + 31, 43, [14], oval=True, shadow=True, push=1.).raw(c - 25, 8, c + 25, 40, [3], oval=True, push=1., marks=DOTS)
    h.planes().ear().eyes(tall=.2, look=-.3, brow=[0]).nose().mouth(lip=[4], wide=.3, tall=.1, v=.84).win(-.44, -.1, .5, .12, [0], frame=True, marks=WAVE)
    return h.raw(c - 14, 40, c + 14, 45, [14], frame=True, shadow=True, push=1.1).L


@sitter
def host(r):               # facing us, with a much smaller face living in the hair. The small one does the talking.
    h = Head(r, turn=0, skin=(10,), dark=(2,), coat=(13,), back=(6,), w=42, h=30, top=17, jaw=.64)
    h.ground().neck().win(-.66, -.42, .66, .5, [1], frame=True, shadow=True, marks=WAVE, push=.95).body(collar=[15]).planes()
    h.eyes(tall=.12, lid=[2], pupil=[0], brow=[1]).nose().mouth(lip=[2], wide=.3, tall=.05, v=.82)
    h.win(-.52, -.06, .52, .12, [1], frame=True, marks=WAVE)
    c = h.cx
    h.raw(c - 2, 4, c + 18, 18, [12], frame=True, shadow=True, push=1.2)
    for x in (c + 2, c + 10):
        h.raw(x, 7, x + 5, 10, [15], push=1.5).raw(x + 1.5, 8, x + 3.5, 10, [0], push=1.6)
    return h.raw(c + 4, 12.5, c + 13, 16, [0], frame=True, push=1.5).L


@sitter
def boxer(r):              # facing us. Wide jaw, one eye shut, nose that has been moved. Crochets.
    h = Head(r, turn=0, skin=(6,), dark=(4,), coat=(11,), back=(9,), w=50, h=36, top=7, jaw=.86)
    h.ground().body(y=1, collar=[1]).planes().ear()
    h.eyes(only="l", tall=.13, pupil=[1], brow=[0], brow_tilt=1).win(.08, .36, .34, .5, [5], frame=True, shadow=True, push=1.3).win(.1, .43, .32, .47, [0], push=1.5)
    h.win(-.05, .34, .04, .5, [12], push=1.2).win(.0, .46, .1, .62, [12], push=1.3).win(-.08, .58, .16, .67, [12], frame=True, shadow=True, push=1.4)
    h.mouth(lip=[0], inside=[15], wide=.44, tall=.1, v=.82, off=-.03)
    h.win(-.36, .56, -.2, .66, [13], frame=True, shadow=True, push=1.4)
    return h.win(-.5, -.04, .5, .12, [0], frame=True, bar=[14], marks=SHADE).L


@sitter
def weaver(r):             # three-quarter right, eyes down, two curtains of hair to the bottom of the screen.
    h = Head(r, turn=.5, skin=(11,), dark=(9,), coat=(5,), back=(12,), w=38, h=32, top=10, cx=38, jaw=.5)
    h.ground().win(-.74, -.08, .72, 1.3, [4], frame=True, shadow=True, marks=LINES, push=.9).neck(wide=.3).planes()
    p = h.spots()
    for k in "lr":
        w = p["w" + k] / 2
        h.win(p[k] - w, .34, p[k] + w, .47, [13], frame=True, shadow=True, push=1.4, clean=True).win(p[k] - w, .44, p[k] + w, .48, [0], push=1.6)
    h.nose().mouth(lip=[12], wide=.24, tall=.09, v=.82)
    h.win(-.66, -.02, -.26, 1.3, [4], frame=True, shadow=True, marks=LINES).win(.46, .0, .74, 1.3, [4], frame=True, shadow=True, marks=LINES)
    return h.win(-.56, -.14, .62, .1, [4], frame=True, bar=[14], shadow=True, marks=LINES).L


def recipe(name, seed, **k):
    paint = P[name](np.random.default_rng(seed * 7919 + sum(map(ord, name))))
    r = np.random.default_rng(seed * 104729 + 7)
    if seed % 2 == 0 and seed > 2:                              # even seeds change clothes: new colours, light for light and dark for dark
        swap = {}
        for g in ([7, 10, 11, 12, 13, 14, 15], [2, 3, 5, 6, 9], [0, 1, 4, 8]):
            swap |= dict(zip(g, map(int, r.permutation(g))))
        swap |= {0: 0, 15: 15} if r.random() < .5 else {}
        for q in paint:
            for f in ("papers", "bar"):
                if q.get(f):
                    q[f] = [swap[v] for v in q[f]]
    if seed > 2:
        k = {"feat": float(r.uniform(1.6, 2.3)), "face": float(r.uniform(1.2, 1.6))} | k
    feat, face = k.pop("feat", 1.6), k.pop("face", 1.3)        # small windows are asked for more firmly than big ones
    for q in paint:
        x0, y0, x1, y1 = q["at"]
        big = (x1 - x0) * (y1 - y0)
        q["push"] = round(float(q["push"] * (1. if big > 2500 else feat if big < 130 else face)), 3)
        if q.get("marks") is None:
            q.pop("marks", None)
    return dict(paint=paint)


def nobody(s, push=None):
    """A head from a seed alone, as rough boxes in shares of the screen: [left, top, right, bottom, papers, shadow, push]."""
    g=np.random.default_rng(s); u=lambda a,b:float(g.uniform(a,b)); pick=lambda q:[int(v) for v in [q[g.integers(len(q))]]]
    P=push or u(.4,.95)
    cx=u(.45,.55); w=u(.4,.56); top=u(.14,.24); bot=u(.68,.78); L,R=cx-w/2,cx+w/2; H=bot-top
    skin=pick([14,12,13,7,15,11,6,10]); dark=pick([0,1,4,5,8]); hair=pick([0,1,4,5,6,8,9]); 
    while hair==skin: hair=pick([0,1,4,5,8])
    B=[]
    def box(x0,y0,x1,y1,p,sh=False,k=1.): B.append([max(0,x0),max(.03,y0),min(.97,x1),min(.96,y1),p,sh,P*k])
    coat=pick([1,4,2,5,3,9]); box(L-u(.12,.2),bot+u(.02,.06),R+u(.12,.2),.96,coat,False)
    box(cx-w*.2,bot-.02,cx+w*.2,bot+.1,skin)
    h=g.integers(4)
    if h==0: box(L-.05,top-.1,R+.05,top+.12,hair)
    if h==1: box(L-.08,top-.09,R+.08,bot-.1,hair)
    if h==2: box(L-.02,top-.12,R+.1,top+.08,hair,True)
    box(L,top,R,bot,skin,True)
    if h==3: box(L-.06,top-.03,L+w*.45,top+.12,hair)
    ey=top+H*u(.3,.42); eh=u(.07,.13); ew=w*u(.22,.34); eye=pick([15,15,0,11,7,1,14]); 
    while eye==skin: eye=pick([15,0,1,11])
    pup=pick([0,0,1,4]) if eye[0] not in(0,1) else pick([15,11,14])
    for side in(-1,1):
        ex=cx+side*w*u(.2,.27); dy=u(-.025,.025); a=u(.85,1.25)
        box(ex-ew*a/2,ey+dy-eh*a/2,ex+ew*a/2,ey+dy+eh*a/2,eye,True,1.2)
        if g.random()<.8: box(ex-ew*.17,ey+dy-eh*.22,ex+ew*.17,ey+dy+eh*.28,pup,False,1.2)
    if g.random()<.75:
        nw=w*u(.09,.17); nx=cx+u(-.03,.03); box(nx-nw/2,ey+.02,nx+nw/2,top+H*u(.6,.68),pick([4,6,12,8,5,2]),True,.9)
    my=top+H*u(.76,.84); mw=w*u(.35,.6); mh=u(.05,.1); box(cx-mw/2,my-mh/2,cx+mw/2,my+mh/2,pick([4,4,12,0,5,13]) if skin!=[12] else pick([4,0,5]),True,1.2)
    return B
