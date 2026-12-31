"""A picture finer than the screen, for the dreaming nets. Every cell of it holds a few dots (160 x 100: 2 x 2 a cell). A cell drawn as some character in
some ink on some paper looks more or less like those dots; that likeness is multiplied into the net's own odds. So the net still chooses, but among
what looks like the picture: an edge that crosses a cell gets a half block, a slash or a letter with its weight on the right side.
"""
import json
from pathlib import Path
import numpy as np

EGA = np.array([(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170), (170, 85, 0), (170, 170, 170), (85, 85, 85), (85, 85, 255),
                (85, 255, 85), (85, 255, 255), (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)], "u1")
QUARTERS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
_A = {}


def lab(c):
    c = np.asarray(c, float) / 255
    c = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
    x = c @ np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]).T / np.array([.9505, 1, 1.089])
    f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


EL = lab(EGA)
FAR = np.minimum(6, (((EL[:, None] - EL[None]) * np.array([1.1, .8, .8])) ** 2).sum(-1) / 1000).astype("f4")      # how unlike two colours are


def dots(chars):
    """[character, 16 x 8 dots], from the studio's letters."""
    if not _A:
        f = Path(__file__).resolve().parent.parent / "page/atlas.json"
        _A.update({int(k): np.unpackbits(np.frombuffer(bytes.fromhex(v), "u1")).reshape(16, 8) for k, v in json.loads(f.read_text()).items()})
    return np.stack([_A.get(int(c), _A[32]) for c in chars]).astype("f4")


def numbers(rows):
    """Rows of hex digits as numbers, -1 for a dot not asked for."""
    return np.array([[-1 if c == "." else int(c, 16) for c in row] for row in rows], "i1")


class Eye:
    def __init__(s, fine, chars, push, H=50, W=80):
        f = fine if isinstance(fine, np.ndarray) else numbers(fine)
        h, w = f.shape[0] // H, f.shape[1] // W
        q = f.reshape(H, h, W, w).transpose(0, 2, 1, 3).reshape(H * W, h * w)
        s.H, s.W, s.push = H, W, push
        far = np.where((q >= 0)[..., None], FAR[np.maximum(0, q)], 0) / (h * w)
        cover = dots(chars).reshape(len(chars), h, 16 // h, w, 8 // w).mean((2, 4)).reshape(len(chars), -1)
        s.ink = np.einsum("gn,cnk->cgk", cover, far, optimize=True).astype("f4")
        s.paper = far.sum(1)[:, None].astype("f4") - s.ink

    def colours(s):
        """[256 colours, rows, columns]: what each ink and paper is worth, whatever the character."""
        a, b = (s.push * v.astype("f8") for v in (s.ink, s.paper))                      # [cells, characters, 16]; ink and paper add up, so their odds multiply
        la, lb = a.min(1), b.min(1)
        odds = np.exp(lb[:, None] - b).transpose(0, 2, 1) @ np.exp(la[:, None] - a)      # [cells, papers, inks]
        out = np.log(np.maximum(odds / a.shape[1], 1e-300)) - lb[:, :, None] - la[:, None]
        return out.reshape(-1, 256).T.reshape(256, s.H, s.W).astype("f4")

    def letters(s, k, at):
        """[characters, cells]: what each character is worth in the cells `at` once the colours k are chosen."""
        k = k.ravel()[at]
        return (-s.push * (s.ink[at, :, k & 15] + s.paper[at, :, k >> 4])).T

    def best(s, chars):
        """The nearest screen to the picture with no net at all: (ch, ink, paper)."""
        g = (s.ink.min(2) + s.paper.min(2)).argmin(1)
        at = np.arange(s.H * s.W)
        return tuple(v.reshape(s.H, s.W) for v in (np.asarray(chars, "u4")[g], s.ink[at, g].argmin(1).astype("u1"), s.paper[at, g].argmin(1).astype("u1")))
