#!/usr/bin/env python3
"""A dream as a Monodraw drawing (.monojson) of named layers: python3 monodraw.py DREAM.npz [OUT.monojson] [texture]

Every patch of one colour becomes a group: its words, its lines, its texture (all the other characters) and, behind them, its colour as solid blocks,
whole even under the letters. So a window can be moved and nothing is torn. Monodraw paints its own grey behind every character, never the cell's
colour: that is the app's rule. So the texture layers are there but switched off, or the colours would drown; texture=True switches them on.
The file format is as wibwob's tools/monodraw/monotext.py writes it; that tool reads, edits and draws these files.
"""
import json, re, sys, uuid
from pathlib import Path
import numpy as np

EGA = "000000 0000AA 00AA00 00AAAA AA0000 AA00AA AA5500 AAAAAA 555555 5555FF 55FF55 55FFFF FF5555 FF55FF FFFF55 FFFFFF".split()
NAMES = "black blue green teal red purple brown grey darkgrey periwinkle lime cyan salmon pink yellow white".split()
LINES = set("─│┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬╒╓╕╖╘╙╛╜╞╟╡╢╤╥╧╨╪╫╭╮╯╰╱╲╳━┃┏┓┗┛")
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'.,:!?&-]*(?: [A-Za-z0-9'.,:!?&-]+)*")
SPACE = uuid.UUID("5f0b7c1e-0000-4000-8000-77696277f062")


def patches(paper, least=24):
    """A number for each cell: joined cells of one colour share one, and scraps go to the neighbour they touch most."""
    H, W = paper.shape
    while True:
        at, n = np.full((H, W), -1), 0
        size, edges = [], []
        for y in range(H):
            for x in range(W):
                if at[y, x] >= 0:
                    continue
                todo, at[y, x], count, touch = [(y, x)], n, 0, {}
                while todo:
                    v, u = todo.pop()
                    count += 1
                    for q in ((v + 1, u), (v - 1, u), (v, u + 1), (v, u - 1)):
                        if 0 <= q[0] < H and 0 <= q[1] < W:
                            if paper[q] == paper[y, x]:
                                if at[q] < 0:
                                    at[q] = n
                                    todo.append(q)
                            else:
                                touch[int(paper[q])] = touch.get(int(paper[q]), 0) + 1
                size.append(count)
                edges.append(touch)
                n += 1
        small = [i for i in range(n) if size[i] < least and edges[i]]
        if not small:
            return at
        paper = paper.copy()                                      # the smallest first, a few at a time, so scraps do not swap places for ever
        s = min(size[i] for i in small)
        for i in small:
            if size[i] == s:
                paper[at == i] = max(edges[i], key=edges[i].get)


def curls(kind, ch):
    """Joined lines full of round corners are wallpaper, not frames."""
    left = {(int(y), int(x)) for y, x in zip(*np.nonzero(kind == "lines"))}
    while left:
        todo, got = [left.pop()], []
        while todo:
            y, x = todo.pop()
            got.append((y, x))
            for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if q in left:
                    left.remove(q)
                    todo.append(q)
        if len(got) < 4 or sum(chr(ch[p]) in "╭╮╰╯╱╲╳" for p in got) > .12 * len(got):
            for p in got:
                kind[p] = "texture"


def drawing(cells, texture=False):
    """The .monojson document."""
    ch, ink, paper = (np.asarray(cells[k]).astype(int) for k in ("ch", "ink", "paper"))
    H, W = ch.shape
    kind = np.full((H, W), "texture", object)
    kind[(ch <= 32) | (ch == 160) | ((ink == paper) & (ch != 32))] = ""
    said = []                                                     # (row, first, last, words)
    for y in range(H):
        row = "".join(chr(c) if c > 31 and ink[y, x] != paper[y, x] else " " for x, c in enumerate(ch[y]))
        for x, c in enumerate(row):
            if c in LINES:
                kind[y, x] = "lines"
        for m in WORD.finditer(row):
            if re.search(r"[A-Za-z]{2}|\d{2}", m[0]):
                a, b = m.span()
                kind[y, a:b] = np.where(kind[y, a:b] != "", "words", "")
                said.append((y, a, b, m[0].strip(" .,:-")))
    curls(kind, ch)
    at = patches(paper)
    doc, canvas, objs, refs = "document", "canvas", [], []
    key = lambda *a: str(uuid.uuid5(SPACE, "/".join(map(str, ("dream", *a))))).upper()
    native = lambda c: 0xFF000000 | int(EGA[c][4:] + EGA[c][2:4] + EGA[c][:2], 16)

    def shape(path, name, got, k):
        x0, y0, x1, y1 = min(x for x, _ in got), min(y for _, y in got), max(x for x, _ in got), max(y for _, y in got)
        o, a, c, b, t = (key(path, name, q) for q in ("shape", "anchor", "content", "border", "text"))
        pts = sorted(got, key=lambda p: (p[1], p[0]))
        objs.extend([dict(border_tixels=b, content_tixels=c, doc_ref=key(doc), frame_anchor_ref=a, frame_size=f"{x1 - x0 + 1},{y1 - y0 + 1}", model_text=t, name=name, name_edited=True, object_id=o,
                          origin=f"{x0},{y0}", position_refs=[a], rectangular_border_enabled=False, type_id=20, shape_type=5, content_color=native(k), ww_fg=EGA[k], background_enabled=False),
                     dict(doc_ref=key(doc), object_id=a, point="0,0", type_id=11), dict(doc_ref=key(doc), object_id=b, type_id=18),
                     dict(doc_ref=key(doc), object_id=c, type_id=18, tixels=dict(text_content=[got[p] for p in pts], text_points=[f"{x - x0},{y - y0}" for x, y in pts])),
                     dict(alignment=0, doc_ref=key(doc), object_id=t, position=0, text="", type_id=27, enabled=False)])
        return o

    def group(path, name, kids):
        g, a = key(path, name, "group"), key(path, name, "group anchor")
        objs.extend([dict(doc_ref=key(doc), name=name, name_edited=True, object_id=g, origin="0,0", frame_anchor_ref=a, position_refs=[a], subshape_refs=kids, type_id=3),
                     dict(doc_ref=key(doc), object_id=a, point="0,0", type_id=11)])
        return g

    def by_colour(path, name, mask, char, tint):
        """One shape for each colour (a Monodraw shape has one), in a group when there are several."""
        tints = sorted(set(tint[mask].tolist()), key=lambda c: -int((tint[mask] == c).sum()))
        got = [shape(f"{path}/{name}", f"{name}, {NAMES[c]}" if len(tints) > 1 else name, {(int(x), int(y)): char(y, x) for y, x in zip(*np.nonzero(mask & (tint == c)))}, c) for c in tints]
        return [group(path, name, got)] if len(got) > 1 else got
    used = {}
    for i in sorted(range(at.max() + 1), key=lambda i: int((at == i).sum())):       # small things in front
        m = at == i
        main = int(np.bincount(paper[m]).argmax())
        words = max((w for y, a, b, w in said if m[y, a:b].mean() > .5), key=len, default="")
        name = NAMES[main] + (f" {words[:24]}" if words else "")
        used[name] = used.get(name, 0) + 1
        name += f" {used[name]}" if used[name] > 1 else ""
        kids = []
        for part in ("words", "lines", "texture"):
            p = m & (kind == part)
            if p.any():
                got = by_colour(name, part, p, lambda y, x: chr(ch[y, x]), ink)
                if part == "texture" and not texture:
                    next(o for o in objs if o["object_id"] == got[0])["hidden"] = True
                kids += got
        kids += by_colour(name, "colour", m, lambda y, x: "█", paper)
        refs.append(group("", name, kids))
    objs += [dict(canvas_refs=[key(canvas)], object_id=key(doc), shape_seq_numbers={"4": len(objs)}, type_id=0),
             dict(doc_ref=key(doc), name="Dream", object_id=key(canvas), subshape_refs=refs, type_id=1)]
    return dict(header=dict(v=5), object_list=sorted(objs, key=lambda o: o["object_id"]))


def write(cells, out, texture=False):
    Path(out).write_text(json.dumps(drawing(cells, texture), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    src = Path(sys.argv[1])
    to = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".monojson")
    write(np.load(src), to, "texture" in sys.argv[3:])
    print(to)
