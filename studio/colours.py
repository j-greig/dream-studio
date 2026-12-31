"""Other colours for a screen: one number out of sixteen for each of the sixteen. Nothing is dreamt here, so it is instant; the net can dream in them after.

The sixteen are four greys and six hues in two strengths, so they can be turned like a wheel. A look is a few colours taken from a dream; the darkest thing in
the picture gets its darkest, the lightest its lightest, so a face stays a face.
"""
import numpy as np
from fit import EL, FAR

GREYS, DEEP, LIT = [0, 8, 7, 15], [4, 6, 2, 3, 1, 5], [12, 14, 10, 11, 9, 13]      # red, yellow, green, cyan, blue, pink round the wheel
AS_IS = "as it is"
LOOKS = {                                                         # the first is what a new picture starts with
    "melt": [5, 13, 3, 11, 15],                                   # hot pink on teal
    "asleep": [1, 9, 13, 11, 14],
    "fall": [0, 4, 12, 13, 14],
    "limes": [5, 2, 10, 14, 15],
    "shelves": [1, 6, 9, 12, 11, 15],
    "alert": [4, 12, 13, 14, 15],
    "under": [1, 3, 9, 10, 11],
    "office": [1, 8, 3, 7, 13, 15],                                # sober, with one odd bright
}
TURNS = {"hue": (-3, 3, "turn every colour round the wheel"), "heat": (-3, 3, "colder, or hotter"), "loud": (-4, 4, "greys and black become colours, or colours become greys"),
         "light": (-2, 2, "darker, or lighter: less black")}
START = dict(look=None, hue=0, heat=0, loud=0, light=0, swaps={}, own=[])
COLD, HOT = {0: 5, 1: 2, 2: 3, 3: 4, 5: 4}, {4: 5, 5: 0, 3: 2, 2: 1, 0: 1}        # one step of the wheel towards blue, towards yellow
SPOKEN = {0: 5, 8: 4, 7: 13, 15: 11}                              # what black and the greys say when they are made to speak


def amounts(paper):
    p = np.asarray(paper).ravel()
    return np.bincount(p[p >= 0], minlength=16) / max(1, (p >= 0).sum())


def fitted(palette, share):
    """Each colour of the picture to one of the palette: dark to dark, light to light, big areas apart from each other."""
    L, order = EL[:, 0], np.argsort(-share, kind="stable")
    have = [c for c in range(16) if share[c] > .004] or list(range(16))
    lo, hi = min(L[c] for c in have), max(L[c] for c in have)
    pal = sorted(set(palette), key=lambda c: L[c])
    # half by lightness, half by rank, so that a dark picture uses the whole palette too
    rank = {c: i / max(1, len(have) - 1) for i, c in enumerate(sorted(have, key=lambda c: L[c]))}
    where = lambda c: .5 * min(1, max(0, (L[c] - lo) / max(1, hi - lo))) + .5 * rank.get(c, min(1, max(0, (L[c] - lo) / max(1, hi - lo))))
    spot = {c: i / max(1, len(pal) - 1) for i, c in enumerate(pal)}
    out, used = np.arange(16), dict.fromkeys(pal, 0.)
    for c in order:
        t = min(pal, key=lambda p: 3 * (spot[p] - where(c)) ** 2 + .9 * used[p] + .01 * FAR[c, p])
        out[c] = t
        used[t] += share[c]
    return out


def turned(c, hue=0, heat=0, loud=0, light=0):
    """One colour after the four dials."""
    for _ in range(abs(light)):
        c = ({0: 8, 8: 7, 7: 15} | dict(zip(DEEP, LIT)) if light > 0 else {15: 7, 7: 8, 8: 0} | dict(zip(LIT, DEEP))).get(c, c)
    if c in GREYS and loud > GREYS.index(c):
        c = SPOKEN[c]
    elif c not in GREYS and loud < 0:                             # reds and pinks go last
        if -loud > [3, 2, 1, 0, 0, 3][(DEEP + LIT).index(c) % 6]:
            c = 8 if c in DEEP else 7
    if c in GREYS:
        return c
    row, h = (DEEP, DEEP.index(c)) if c in DEEP else (LIT, LIT.index(c))
    for _ in range(abs(heat)):
        h = (HOT if heat > 0 else COLD).get(h, h)
    return row[(h + hue) % 6]


def table(t, share):
    """[16]: what each colour becomes, for the settings t and a picture with this much of each."""
    look = t["look"]
    m = fitted(t["own"] if look == "own" else LOOKS[look], share) if look in LOOKS or look == "own" and t["own"] else np.arange(16)
    m = np.array([turned(int(c), t["hue"], t["heat"], t["loud"], t["light"]) for c in m])
    for a, b in t["swaps"].items():
        m[int(a)] = b
    return m


def between(old, new, share):
    """From a screen already coloured by one table to another."""
    out, there = np.arange(16), set(int(v) for v in new)
    if (old == new).all():
        return out
    for c in range(16):
        back = [q for q in range(16) if old[q] == c]
        out[c] = new[max(back, key=lambda q: share[q])] if back else c if c in there else min(there, key=lambda q: abs(EL[q, 0] - EL[c, 0]))
    return out


def recolour(cells, m):
    """The same letters in other colours. A letter that would sink into its paper takes the nearest colour that shows."""
    if (m == np.arange(16)).all():
        return cells
    pair = np.empty(256, "u1")
    for p in range(16):
        for i in range(16):
            a, b = int(m[i]), int(m[p])
            if i != p and FAR[a, b] < .5:
                up = EL[i, 0] > EL[p, 0]
                ok = [q for q in range(16) if FAR[q, b] > .9 and (EL[q, 0] > EL[b, 0]) == up] or [q for q in range(16) if FAR[q, b] > .9]
                a = min(ok, key=lambda q: FAR[q, b] + .5 * (q in GREYS))
            pair[p * 16 + i] = b * 16 + a
    v = pair[cells["paper"].astype(int) * 16 + cells["ink"]]
    return dict(ch=cells["ch"], ink=v & 15, paper=v >> 4)


def surprise(g, share):
    """Settings nobody chose: a look or a wheel turned, never what is there now, and never mostly black."""
    for _ in range(40):
        t = START | dict(look=[AS_IS, *LOOKS][g.integers(len(LOOKS) + 1)], hue=int(g.integers(-3, 4)), heat=int(g.choice([-1, 0, 0, 1])), loud=int(g.choice([0, 1, 2])), swaps={}, own=[])
        now = np.bincount(table(t, share), share, minlength=16)
        if now[0] < .2 and (now > .03).sum() >= min(4, (share > .03).sum()) and now.max() < max(.6, share.max() + .1):
            break
    return t
