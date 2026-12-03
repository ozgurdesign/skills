#!/usr/bin/env python3
"""irodori: build palettes from one colour.

Scales, harmony sets, blends, twelve-step themes, contrast checks and contrast fixes, all from
one hex. Standard library only, no network. The colour maths follows chroma.js 3.2 (OKLab and
OKLCH through its D65 matrices), and every result is in the sRGB gamut: an OKLCH colour that
falls outside it keeps its lightness and hue and loses chroma until it fits.

Run `python3 irodori.py --help` for the commands.
"""

import argparse
import html
import json
import math
import os
import struct
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal

NAN = float("nan")


# --- JavaScript number semantics the maths relies on ---------------------------------------

def js_round(x):
    """Math.round: halves go up. Python's round() is banker's rounding, which shifts hexes."""
    f = math.floor(x) if not math.isnan(x) else x
    return f + 1 if x - f >= 0.5 else f


def js_sign(x):
    return 1.0 if x > 0 else -1.0 if x < 0 else x


def js_cbrt(x):
    """Math.cbrt as V8 computes it (fdlibm). libm's cbrt differs in the last bit now and then,
    which is enough to move a step at the gamut edge."""
    b1, b2 = 715094163, 696219795
    p0, p1, p2 = 1.87595182427177009643, -1.88497979543377169875, 1.621429720105354466140
    p3, p4 = -0.758397934778766047437, 0.145996192886612446982
    bits = struct.unpack("<Q", struct.pack("<d", x))[0]
    hx, low = bits >> 32, bits & 0xFFFFFFFF
    sign = hx & 0x80000000
    hx ^= sign
    if hx >= 0x7FF00000:
        return x + x
    as_double = lambda hi: struct.unpack("<d", struct.pack("<Q", hi << 32))[0]
    if hx < 0x00100000:
        if hx | low == 0:
            return x
        t = as_double(0x43500000) * x
        high = struct.unpack("<Q", struct.pack("<d", t))[0] >> 32
        t = as_double(sign | ((high & 0x7FFFFFFF) // 3 + b2))
    else:
        t = as_double(sign | (hx // 3 + b1))
    r = (t * t) * (t / x)
    t = t * ((p0 + r * (p1 + r * p2)) + ((r * r) * r) * (p3 + r * p4))
    tb = struct.unpack("<Q", struct.pack("<d", t))[0]
    t = struct.unpack("<d", struct.pack("<Q", ((tb + 0x80000000) & 0xFFFFFFFFC0000000) & 0xFFFFFFFFFFFFFFFF))[0]
    s = t * t
    r = x / s
    w = t + t
    r = (r - t) / (w + r)
    return t + t * r


def to_fixed(x, digits):
    """Number.prototype.toFixed: rounds the exact binary value, ties away from zero."""
    sign = "-" if x < 0 else ""
    q = Decimal(abs(x)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return sign + f"{q:.{digits}f}"


def clamp(v, lo, hi):
    return v if math.isnan(v) else min(hi, max(lo, v))


def limit(x, lo, hi):
    return x if math.isnan(x) else lo if x <= lo else hi if x >= hi else x


# --- Colour (chroma.js) --------------------------------------------------------------------

XN, YN, ZN = 0.95047, 1.0, 1.08883
RGB2XYZ = [[0.4124564390896922, 0.21267285140562253, 0.0193338955823293],
           [0.357576077643909, 0.715152155287818, 0.11919202588130297],
           [0.18043748326639894, 0.07217499330655958, 0.9503040785363679]]
XYZ2RGB = [[3.2404541621141045, -0.9692660305051868, 0.055643430959114726],
           [-1.5371385127977166, 1.8760108454466942, -0.2040259135167538],
           [-0.498531409556016, 0.041556017530349834, 1.0572251882231791]]
ADAPT_AS, ADAPT_BS, ADAPT_CS = 0.9414285350000001, 1.040417467, 1.089532651
MA = [[0.8951, -0.7502, 0.0389], [0.2664, 1.7135, -0.0685], [-0.1614, 0.0367, 1.0296]]
MA_I = [[0.9869929054667123, 0.43230526972339456, -0.008528664575177328],
        [-0.14705425642099013, 0.5183602715367776, 0.04004282165408487],
        [0.15996265166373125, 0.0492912282128556, 0.9684866957875502]]
XYZ_TO_LMS = [[0.819022437996703, 0.3619062600528904, -0.1288737815209879],
              [0.0329836539323885, 0.9292868615863434, 0.0361446663506424],
              [0.0481771893596242, 0.2642395317527308, 0.6335478284694309]]
LMS_TO_OKLAB = [[0.210454268309314, 0.7936177747023054, -0.0040720430116193],
                [1.9779985324311684, -2.42859224204858, 0.450593709617411],
                [0.0259040424655478, 0.7827717124575296, -0.8086757549230774]]
LMS_TO_XYZ = [[1.2268798758459243, -0.5578149944602171, 0.2813910456659647],
              [-0.0405757452148008, 1.112286803280317, -0.0717110580655164],
              [-0.0763729366746601, -0.4214933324022432, 1.5869240198367816]]
OKLAB_TO_LMS = [[1.0, 0.3963377773761749, 0.2158037573099136],
                [1.0, -0.1055613458156586, -0.0638541728258133],
                [1.0, -0.0894841775298119, -1.2914855480194092]]
DEG2RAD = math.pi / 180
RAD2DEG = 180 / math.pi


def multiply(m, v):
    v = [0.0 if (math.isnan(x) or x == 0) else x for x in v]
    out = []
    for row in m:
        s = 0.0
        for i in range(3):
            s = s + row[i] * v[i]
        out.append(s)
    return out


def gamma_adjust(c):
    sign, a = js_sign(c), abs(c)
    return (a / 12.92 if a <= 0.04045 else math.pow((a + 0.055) / 1.055, 2.4)) * sign


def compand(lin):
    sign, a = js_sign(lin), abs(lin)
    return (a * 12.92 if a <= 0.0031308 else 1.055 * math.pow(a, 1.0 / 2.4) - 0.055) * sign


def _white_adapt(xn, yn, zn):
    return [xn * MA[0][j] + yn * MA[1][j] + zn * MA[2][j] for j in range(3)]


def rgb2xyz(r, g, b):
    r, g, b = gamma_adjust(r / 255), gamma_adjust(g / 255), gamma_adjust(b / 255)
    m = RGB2XYZ
    x = r * m[0][0] + g * m[1][0] + b * m[2][0]
    y = r * m[0][1] + g * m[1][1] + b * m[2][1]
    z = r * m[0][2] + g * m[1][2] + b * m[2][2]
    ad, bd, cd = _white_adapt(XN, YN, ZN)
    bx = x * MA[0][0] + y * MA[1][0] + z * MA[2][0]
    by = x * MA[0][1] + y * MA[1][1] + z * MA[2][1]
    bz = x * MA[0][2] + y * MA[1][2] + z * MA[2][2]
    bx *= ad / ADAPT_AS
    by *= bd / ADAPT_BS
    bz *= cd / ADAPT_CS
    mi = MA_I
    return [bx * mi[0][0] + by * mi[1][0] + bz * mi[2][0],
            bx * mi[0][1] + by * mi[1][1] + bz * mi[2][1],
            bx * mi[0][2] + by * mi[1][2] + bz * mi[2][2]]


def xyz2rgb(x, y, z):
    a_s, b_s, c_s = _white_adapt(XN, YN, ZN)
    ad, bd, cd = _white_adapt(0.95047, 1.0, 1.08883)
    x1 = (x * MA[0][0] + y * MA[1][0] + z * MA[2][0]) * (ad / a_s)
    y1 = (x * MA[0][1] + y * MA[1][1] + z * MA[2][1]) * (bd / b_s)
    z1 = (x * MA[0][2] + y * MA[1][2] + z * MA[2][2]) * (cd / c_s)
    mi = MA_I
    x2 = x1 * mi[0][0] + y1 * mi[1][0] + z1 * mi[2][0]
    y2 = x1 * mi[0][1] + y1 * mi[1][1] + z1 * mi[2][1]
    z2 = x1 * mi[0][2] + y1 * mi[1][2] + z1 * mi[2][2]
    m = XYZ2RGB
    return (compand(x2 * m[0][0] + y2 * m[1][0] + z2 * m[2][0]) * 255,
            compand(x2 * m[0][1] + y2 * m[1][1] + z2 * m[2][1]) * 255,
            compand(x2 * m[0][2] + y2 * m[1][2] + z2 * m[2][2]) * 255)


def oklab2rgb(l, a, b):
    lms = multiply(OKLAB_TO_LMS, [l, a, b])
    xyz = multiply(LMS_TO_XYZ, [math.pow(v, 3) for v in lms])
    return xyz2rgb(*xyz)


def hsl2rgb(h, s, l):
    if s == 0:
        return (l * 255, l * 255, l * 255)
    t2 = l * (1 + s) if l < 0.5 else l + s - l * s
    t1 = 2 * l - t2
    h = h / 360
    t3 = [h + 1 / 3, h, h - 1 / 3]
    c = [0.0, 0.0, 0.0]
    for i in range(3):
        if t3[i] < 0:
            t3[i] += 1
        if t3[i] > 1:
            t3[i] -= 1
        if 6 * t3[i] < 1:
            c[i] = t1 + (t2 - t1) * 6 * t3[i]
        elif 2 * t3[i] < 1:
            c[i] = t2
        elif 3 * t3[i] < 2:
            c[i] = t1 + (t2 - t1) * (2 / 3 - t3[i]) * 6
        else:
            c[i] = t1  # also where the hue is NaN
    return (c[0] * 255, c[1] * 255, c[2] * 255)


class Colour:
    """chroma's colour: channels clamped to 0 to 255 but not rounded, plus whether a clamp happened."""

    __slots__ = ("r", "g", "b", "clipped")

    def __init__(self, r, g, b, clipped=False):
        self.r, self.g, self.b, self.clipped = r, g, b, clipped

    @staticmethod
    def clamping(c):
        return Colour(limit(c[0], 0, 255), limit(c[1], 0, 255), limit(c[2], 0, 255),
                      any(v < 0 or v > 255 for v in c))

    @staticmethod
    def from_hex(h):
        u = int(h[1:], 16)
        return Colour(float(u >> 16), float((u >> 8) & 0xFF), float(u & 0xFF))

    @staticmethod
    def rgb(r, g, b):
        return Colour.clamping((r, g, b))

    @staticmethod
    def hsl_(h, s, l):
        return Colour.clamping(hsl2rgb(h, s, l))

    @staticmethod
    def oklab_(l, a, b):
        return Colour.clamping(oklab2rgb(l, a, b))

    @staticmethod
    def oklch_(l, c, h):
        rad = (0 if math.isnan(h) else h) * DEG2RAD
        return Colour.clamping(oklab2rgb(l, math.cos(rad) * c, math.sin(rad) * c))

    @property
    def hex(self):
        u = []
        for v in (self.r, self.g, self.b):
            n = js_round(v)
            u.append(0 if math.isnan(n) else int(n))
        return "#%06X" % ((u[0] << 16) | (u[1] << 8) | u[2])

    @property
    def hsl(self):
        r, g, b = self.r / 255, self.g / 255, self.b / 255
        lo, hi = min(r, g, b), max(r, g, b)
        l = (hi + lo) / 2
        h = NAN
        if hi == lo:
            s = 0.0
        else:
            s = (hi - lo) / (hi + lo) if l < 0.5 else (hi - lo) / (2 - hi - lo)
        if r == hi:
            h = (g - b) / (hi - lo) if hi != lo else NAN
        elif g == hi:
            h = 2 + (b - r) / (hi - lo)
        elif b == hi:
            h = 4 + (r - g) / (hi - lo)
        h *= 60
        if h < 0:
            h += 360
        return [h, s, l]

    @property
    def oklab(self):
        lms = multiply(XYZ_TO_LMS, rgb2xyz(self.r, self.g, self.b))
        return multiply(LMS_TO_OKLAB, [js_cbrt(v) for v in lms])

    @property
    def oklch(self):
        l, a, b = self.oklab
        c = math.sqrt(a * a + b * b)
        h = math.fmod(math.atan2(b, a) * RAD2DEG + 360, 360)
        if js_round(c * 10000) == 0:
            h = NAN
        return [l, c, h]

    @property
    def luminance(self):
        def ch(x):
            x = x / 255
            return x / 12.92 if x <= 0.03928 else math.pow((x + 0.055) / 1.055, 2.4)
        return 0.2126 * ch(self.r) + 0.7152 * ch(self.g) + 0.0722 * ch(self.b)

    @staticmethod
    def contrast(a, b):
        l1, l2 = a.luminance, b.luminance
        return (l1 + 0.05) / (l2 + 0.05) if l1 > l2 else (l2 + 0.05) / (l1 + 0.05)

    @staticmethod
    def mix(a, b, t, mode):
        if mode == "rgb":
            c = Colour.rgb(a.r + t * (b.r - a.r), a.g + t * (b.g - a.g), a.b + t * (b.b - a.b))
        elif mode == "oklab":
            x0, x1 = a.oklab, b.oklab
            c = Colour.oklab_(*[x0[i] + t * (x1[i] - x0[i]) for i in range(3)])
        else:
            c = _mix_hsl(a.hsl, b.hsl, t)
        return Colour(c.r, c.g, c.b, False)


def _mix_hsl(x0, x1, f):
    hue0, sat0, l0 = x0
    hue1, sat1, l1 = x1
    sat = None
    if not math.isnan(hue0) and not math.isnan(hue1):
        if hue1 > hue0 and hue1 - hue0 > 180:
            dh = hue1 - (hue0 + 360)
        elif hue1 < hue0 and hue0 - hue1 > 180:
            dh = hue1 + 360 - hue0
        else:
            dh = hue1 - hue0
        hue = hue0 + f * dh
    elif not math.isnan(hue0):
        hue = hue0
        if l1 == 1 or l1 == 0:
            sat = sat0
    elif not math.isnan(hue1):
        hue = hue1
        if l0 == 1 or l0 == 0:
            sat = sat1
    else:
        hue = NAN
    s = sat if sat is not None else sat0 + f * (sat1 - sat0)
    return Colour.hsl_(hue, s, l0 + f * (l1 - l0))


def colour(h):
    return Colour.from_hex(h)


def parse_colour(text):
    """#RGB or #RRGGBB, any case, hash optional. Returns uppercase #RRGGBB or None."""
    body = text.strip().lstrip("#")
    if len(body) not in (3, 6) or not all(ch in "0123456789abcdefABCDEF" for ch in body):
        return None
    if len(body) == 3:
        body = "".join(ch * 2 for ch in body)
    return "#" + body.upper()


# --- Generation ----------------------------------------------------------------------------

STEP_LIMITS = {"analogous": 3, "monochrome": 3, "diverging": 3, "neutrals": 3, "sequential": 3,
               "categorical": 3, "shades": 2, "tones": 2, "tints": 2, "lightness": 3,
               "hueshift": 3, "gradient": 3}
DEFAULT_STEPS = 8
MAX_STEPS = 16
MIX_MODE = {"oklch": "oklab", "hsl": "hsl", "rgb": "rgb"}
FIXED = {
    "complementary": ([0, 180], 0),
    "split": ([-150, 0, 150], 1),
    "triadic": ([-120, 0, 120], 1),
    "tetradic": ([0, 90, 180, 270], 0),
    "rectangle": ([0, 60, 180, 240], 0),
    "accented": ([-30, 0, 30, 180], 1),
}
SCHEMES = ["complementary", "split", "triadic", "rectangle", "tetradic", "accented",
           "analogous", "monochrome", "neutrals", "sequential", "diverging", "categorical"]
SCALES = ["shades", "tones", "tints", "lightness", "hueshift"]
TITLES = {
    "complementary": "Complementary", "split": "Split complementary", "triadic": "Triadic",
    "rectangle": "Rectangle", "tetradic": "Tetradic", "accented": "Accented analogous",
    "analogous": "Analogous", "monochrome": "Monochrome", "neutrals": "Tinted neutrals",
    "sequential": "Sequential (data)", "diverging": "Diverging (data)",
    "categorical": "Categorical (data)", "shades": "Shades", "tones": "Tones", "tints": "Tints",
    "lightness": "Lightness", "hueshift": "Hue-shifted",
}


def fit_oklch(l, c, h):
    while c > 0 and Colour.oklch_(l, c, h).clipped:
        c = max(0, c - 0.002)
    return Colour.oklch_(l, c, h)


def in_gamut(l, c, h):
    return fit_oklch(l, c, h).hex


def oklch_of(h):
    l, c, hue = colour(h).oklch
    return l, c, 0 if math.isnan(hue) else hue


def max_chroma(l, h):
    lo, hi = 0.0, 0.4
    for _ in range(12):
        mid = (lo + hi) / 2
        if Colour.oklch_(l, mid, h).clipped:
            hi = mid
        else:
            lo = mid
    return lo


def rotate_rgb(base, deg):
    r, g, b = (lambda c: (c.r, c.g, c.b))(colour(base))
    a = deg * math.pi / 180
    cs, sn = math.cos(a), math.sin(a)
    k = (1 - cs) / 3
    s = sn / math.sqrt(3)
    m = [[cs + k, k - s, k + s], [k + s, cs + k, k - s], [k - s, k + s, cs + k]]
    out = [min(255, max(0, js_round(row[0] * r + row[1] * g + row[2] * b))) for row in m]
    return Colour.rgb(*out).hex


def rotate(base, deg, space):
    if space == "hsl":
        h, s, l = colour(base).hsl
        return Colour.hsl_(math.fmod((0 if math.isnan(h) else h) + deg + 360, 360), s, l).hex
    if space == "rgb":
        return rotate_rgb(base, deg)
    l, c, h = oklch_of(base)
    return in_gamut(l, c, math.fmod(h + deg + 360, 360))


def step_count(kind, steps):
    return max(STEP_LIMITS[kind], DEFAULT_STEPS if steps is None else steps)


class Path:
    """A colour path through two or more stops, t from 0 to 1, each pair an equal share."""

    def __init__(self, stops, space="oklch", hue_way="short"):
        self.space = space
        cols = [colour(s) for s in stops]
        if space == "oklch":
            get, self.hue = (lambda c: c.oklch), 2
        elif space == "hsl":
            get, self.hue = (lambda c: c.hsl), 0
        elif space == "rgb":
            get, self.hue = (lambda c: [c.r, c.g, c.b]), -1
        else:
            get, self.hue = (lambda c: c.oklab), -1
        vals = [list(get(c)) for c in cols]
        k = self.hue
        if k >= 0:
            for i in range(len(vals)):
                if math.isnan(vals[i][k]):
                    near = next((v for v in vals[i + 1:] if not math.isnan(v[k])), None)
                    if near is None:
                        near = next((v for v in reversed(vals[:i]) if not math.isnan(v[k])), None)
                    vals[i][k] = near[k] if near is not None else 0
            for i in range(1, len(vals)):
                d = math.fmod(vals[i][k] - vals[i - 1][k] + 540, 360) - 180
                if hue_way == "long" and d != 0:
                    d -= js_sign(d) * 360
                vals[i][k] = vals[i - 1][k] + d
        self.vals, self.ends, self.segs = vals, (cols[0], cols[-1]), len(stops) - 1

    def make(self, v):
        if self.space == "oklch":
            return fit_oklch(clamp(v[0], 0, 1), max(0, v[1]), v[2])
        if self.space == "hsl":
            return Colour.hsl_(v[0], clamp(v[1], 0, 1), clamp(v[2], 0, 1))
        if self.space == "rgb":
            return Colour.rgb(clamp(v[0], 0, 255), clamp(v[1], 0, 255), clamp(v[2], 0, 255))
        return Colour.oklab_(clamp(v[0], 0, 1), v[1], v[2])

    def __call__(self, t):
        if t <= 0:
            return self.ends[0].hex
        if t >= 1:
            return self.ends[1].hex
        u = t * self.segs
        i = int(clamp(math.floor(u), 0, self.segs - 1))
        v = [self.vals[i][k] + (self.vals[i + 1][k] - self.vals[i][k]) * (u - i) for k in range(3)]
        if self.hue >= 0:
            v[self.hue] = math.fmod(math.fmod(v[self.hue], 360) + 360, 360)
        return self.make(v).hex


def scheme(base, kind, steps=None, space="oklch"):
    """Returns (colours, base_index); base_index is -1 when the base is not in the set."""
    if kind in FIXED:
        offsets, bi = FIXED[kind]
        return [base if i == bi else rotate(base, d, space) for i, d in enumerate(offsets)], bi
    n = step_count(kind, steps)
    if kind == "analogous":
        bi = n // 2
        return [base if i == bi else rotate(base, ((i - bi) * 120) / (n - 1), space) for i in range(n)], bi
    return {"diverging": diverging, "neutrals": neutrals, "sequential": sequential,
            "categorical": categorical, "monochrome": monochrome}[kind](base, n, space)


def diverging(base, n, space):
    h = oklch_of(base)[2]
    hc = math.fmod(h + 180, 360)
    L = 0.45
    c = 0.9 * min(max_chroma(L, h), max_chroma(L, hc))
    left, right = fit_oklch(L, c, h).hex, fit_oklch(L, c, hc).hex
    mid = Colour.oklch_(0.97, 0, 0).hex
    mode = MIX_MODE[space]
    out = []
    for i in range(n):
        t = i / (n - 1)
        if t <= 0.5:
            out.append(Colour.mix(colour(left), colour(mid), t * 2, mode).hex)
        else:
            out.append(Colour.mix(colour(mid), colour(right), (t - 0.5) * 2, mode).hex)
    return out, -1


def _nearest(ls, target):
    bi = 0
    for i, l in enumerate(ls):
        if abs(l - target) < abs(ls[bi] - target):
            bi = i
    return bi


def monochrome(base, n, space):
    lights = [0.97 - ((0.97 - 0.15) * i) / (n - 1) for i in range(n)]
    l0, c0, h0 = oklch_of(base)
    b = colour(base)
    bh, bs, bl = b.hsl
    base_l = bl if space == "hsl" else l0
    bi = _nearest(lights, base_l)
    mc = max_chroma(l0, h0)
    ratio = c0 / (1 if mc == 0 else mc)
    out = []
    for i, l in enumerate(lights):
        if i == bi:
            out.append(base)
        elif space == "hsl":
            out.append(Colour.hsl_(0 if math.isnan(bh) else bh, bs, l).hex)
        elif space == "rgb":
            u = l - base_l
            out.append(Colour.mix(b, colour("#FFFFFF"), u / (1 - base_l), "rgb").hex if u >= 0
                       else Colour.mix(b, colour("#000000"), -u / base_l, "rgb").hex)
        else:
            out.append(in_gamut(l, ratio * max_chroma(l, h0), h0))
    return out, bi


def neutrals(base, n, space):
    h = oklch_of(base)[2]
    b = colour(base)
    bh = b.hsl[0]
    out = []
    for i in range(n):
        l = 0.97 - ((0.97 - 0.15) * i) / (n - 1)
        if space == "hsl":
            out.append(Colour.hsl_(0 if math.isnan(bh) else bh, 0.08, l).hex)
        elif space == "rgb":
            out.append(Colour.mix(Colour.oklch_(l, 0, 0), b, 0.06, "rgb").hex)
        else:
            out.append(in_gamut(l, 0.015, h))
    return out, -1


def sequential(base, n, space):
    h = oklch_of(base)[2]
    at = lambda l: in_gamut(l, 0.85 * max_chroma(l, h), h)
    out = []
    for i in range(n):
        t = i / (n - 1)
        if space == "oklch":
            out.append(at(0.95 - 0.7 * t))
        else:
            out.append(Colour.mix(colour(at(0.95)), colour(at(0.25)), t, MIX_MODE[space]).hex)
    return out, -1


def categorical(base, n, space):
    h = oklch_of(base)[2]
    hues = [math.fmod(h + (360 * i) / n, 360) for i in range(n)]
    L = 0.68
    c = 0.85 * min(max_chroma(L, hue) for hue in hues)
    out = []
    for i, hue in enumerate(hues):
        if space == "hsl":
            bh = colour(base).hsl[0]
            out.append(Colour.hsl_(math.fmod((0 if math.isnan(bh) else bh) + (360 * i) / n, 360), 0.6, 0.55).hex)
        elif space == "rgb":
            out.append(rotate_rgb(in_gamut(L, c, h), (360 * i) / n))
        else:
            out.append(in_gamut(L, c, hue))
    return out, -1


def scale(base, kind, steps=None, space="oklch"):
    n = step_count(kind, steps)
    if kind == "lightness":
        return lightness(base, n, space)
    if kind == "hueshift":
        return hue_shift(base, n)
    target = {"shades": "#000000", "tints": "#FFFFFF"}.get(kind) or Colour.oklch_(oklch_of(base)[0], 0, 0).hex
    at = Path([base, target], space)
    return [base if i == 0 else at(i / (n - 1)) for i in range(n)], 0


def _ladder(n, base_l):
    ls = [clamp(0.97 - 0.82 * (i / (n - 1)), 0, 1) for i in range(n)]
    return ls, _nearest(ls, base_l)


def lightness(base, n, space):
    l0, c0, h0 = oklch_of(base)
    b = colour(base)
    bh, bs, bl = b.hsl
    ls, bi = _ladder(n, bl if space == "hsl" else l0)
    out = []
    for i, l in enumerate(ls):
        if i == bi:
            out.append(base)
        elif space == "hsl":
            out.append(Colour.hsl_(0 if math.isnan(bh) else bh, bs, l).hex)
        elif space == "rgb":
            u = l - l0
            out.append(Colour.mix(b, colour("#FFFFFF"), u / (1 - l0), "rgb").hex if u >= 0
                       else Colour.mix(b, colour("#000000"), -u / l0, "rgb").hex)
        else:
            out.append(in_gamut(l, c0, h0))
    return out, bi


def _turn_toward(h, target, deg):
    d = math.fmod(target - h + 540, 360) - 180
    return math.fmod(h + js_sign(d) * min(abs(d), deg) + 360, 360)


def hue_shift(base, n):
    """Highlights lean warm (85°) and shadows cool (265°), by up to 30°."""
    l0, c0, h0 = oklch_of(base)
    ls, bi = _ladder(n, l0)
    or_one = lambda x: 1 if (x == 0 or math.isnan(x)) else x
    out = []
    for i, l in enumerate(ls):
        if i == bi:
            out.append(base)
            continue
        amount = (l - l0) / or_one(0.97 - l0) if l > l0 else (l0 - l) / or_one(l0 - 0.15)
        h = _turn_toward(h0, 85.0 if l > l0 else 265.0, 30.0 * min(1, amount))
        out.append(in_gamut(l, c0, h))
    return out, bi


# --- Mix -----------------------------------------------------------------------------------

BLENDS = {"straight": ("oklab", "short"), "short": ("oklch", "short"), "long": ("oklch", "long")}
MIX_STEPS = (3, 12)


def _segment(a, b, count, blend):
    space, way = BLENDS[blend]
    at = Path([a, b], space, way)
    n = count - 1
    return [a if i == 0 else b if i == n else at(i / n) for i in range(n + 1)]


def mix(start, end, steps=12, blend="straight", via=None):
    """A row from start to end, ends included. `via` pins a middle colour at the centre swatch."""
    steps = min(MIX_STEPS[1], max(MIX_STEPS[0], steps))
    if via is None:
        return _segment(start, end, steps, blend)
    m = (steps - 1) // 2
    return _segment(start, via, m + 1, blend) + _segment(via, end, steps - m, blend)[1:]


# --- Theme ---------------------------------------------------------------------------------

THEME_STEPS = list(range(1, 13))
ROLES = ["primary", "secondary", "accent", "neutral", "success", "warning", "danger", "info"]
STEP_L = [0.97, 0.934, 0.889, 0.829, 0.753, 0.671, 0.594, 0.521, 0.451, 0.387, 0.324, 0.26]


def _theme_oklch(h):
    l, c, hue = colour(h).oklch
    return l, (0 if math.isnan(c) else c), (0 if math.isnan(hue) else hue)


def auto_step(src):
    return THEME_STEPS[_nearest(STEP_L, _theme_oklch(src)[0])]


def ramp(seed, anchor=7):
    """Twelve steps, light to dark, with the seed untouched at the anchor step."""
    anchor = anchor if anchor in THEME_STEPS else 7
    seed = colour(seed).hex
    lb, cb, h = _theme_oklch(seed)
    k = THEME_STEPS.index(anchor)
    n_light, n_dark = k, len(THEME_STEPS) - 1 - k
    lhi = min(0.995, max(0.97, lb + 0.024 * n_light))
    if n_light > 0 and (lhi - lb) / n_light < 0.012:
        lhi = min(1, lb + 0.012 * n_light)
    llo = max(0.08, min(0.2, lb - 0.03 * n_dark))
    if n_dark > 0 and (lb - llo) / n_dark < 0.025:
        llo = max(0, lb - 0.025 * n_dark)
    lhi, llo = max(lb, lhi), min(lb, llo)
    out = {anchor: seed}
    for i in range(1, n_light + 1):
        f = i / n_light
        out[THEME_STEPS[k - i]] = in_gamut(lb + (lhi - lb) * f, cb * (1 - 0.7 * f), h)
    for i in range(1, n_dark + 1):
        f = i / n_dark
        out[THEME_STEPS[k + i]] = in_gamut(lb + (llo - lb) * f, cb * (1 - 0.4 * f), h)
    return out


def _towards(frm, to, t):
    d = math.fmod(to - frm + 540, 360) - 180
    return math.fmod(frm + d * t + 360, 360)


def theme_ramps(source, anchor=None):
    """Eight roles of twelve steps. Secondary, accent and neutral follow the primary's step."""
    step = anchor if anchor in THEME_STEPS else auto_step(source)
    l, c, h = _theme_oklch(source)
    status = lambda sh: in_gamut(0.65, 0.15, _towards(sh, h, 0.1))
    seeds = {
        "primary": colour(source).hex,
        "secondary": in_gamut(l, c, math.fmod(h - 40 + 360, 360)),
        "accent": in_gamut(l, c, math.fmod(h + 150, 360)),
        "neutral": in_gamut(l, c * 0.12, h),
        "success": status(150), "warning": status(75), "danger": status(25), "info": status(240),
    }
    follows = {"primary", "secondary", "accent", "neutral"}
    return {r: ramp(seeds[r], step if r in follows else auto_step(seeds[r])) for r in ROLES}


TOKENS_LIGHT = [
    ("background", "neutral", 1), ("foreground", "neutral", 12),
    ("card", "neutral", 1), ("card-foreground", "neutral", 12),
    ("popover", "neutral", 1), ("popover-foreground", "neutral", 12),
    ("primary", "primary", 8), ("primary-foreground", "primary", 1),
    ("secondary", "secondary", 2), ("secondary-foreground", "secondary", 11),
    ("muted", "neutral", 2), ("muted-foreground", "neutral", 8),
    ("accent", "accent", 2), ("accent-foreground", "accent", 11),
    ("destructive", "danger", 8),
    ("border", "neutral", 3), ("input", "neutral", 3), ("ring", "primary", 5),
    ("chart-1", "primary", 7), ("chart-2", "accent", 7), ("chart-3", "secondary", 7),
    ("chart-4", "success", 7), ("chart-5", "warning", 7),
    ("sidebar", "neutral", 2), ("sidebar-foreground", "neutral", 12),
    ("sidebar-primary", "primary", 8), ("sidebar-primary-foreground", "primary", 1),
    ("sidebar-accent", "neutral", 3), ("sidebar-accent-foreground", "neutral", 11),
    ("sidebar-border", "neutral", 3), ("sidebar-ring", "primary", 5),
]
TOKENS_DARK = [
    ("background", "neutral", 12), ("foreground", "neutral", 1),
    ("card", "neutral", 11), ("card-foreground", "neutral", 1),
    ("popover", "neutral", 11), ("popover-foreground", "neutral", 1),
    ("primary", "primary", 5), ("primary-foreground", "primary", 12),
    ("secondary", "secondary", 10), ("secondary-foreground", "secondary", 2),
    ("muted", "neutral", 10), ("muted-foreground", "neutral", 5),
    ("accent", "accent", 10), ("accent-foreground", "accent", 2),
    ("destructive", "danger", 5),
    ("border", "neutral", 10), ("input", "neutral", 10), ("ring", "primary", 7),
    ("chart-1", "primary", 5), ("chart-2", "accent", 5), ("chart-3", "secondary", 5),
    ("chart-4", "success", 5), ("chart-5", "warning", 5),
    ("sidebar", "neutral", 11), ("sidebar-foreground", "neutral", 1),
    ("sidebar-primary", "primary", 5), ("sidebar-primary-foreground", "primary", 12),
    ("sidebar-accent", "neutral", 10), ("sidebar-accent-foreground", "neutral", 2),
    ("sidebar-border", "neutral", 10), ("sidebar-ring", "primary", 7),
]
RADIUS = [("sm", "0.6"), ("md", "0.8"), ("lg", "1"), ("xl", "1.4"), ("2xl", "1.8"), ("3xl", "2.2"), ("4xl", "2.6")]
TOKEN_CHECKS = [
    ("Body text", "foreground", "background"),
    ("Muted text", "muted-foreground", "background"),
    ("Card text", "card-foreground", "card"),
    ("Primary button", "primary-foreground", "primary"),
    ("Secondary button", "secondary-foreground", "secondary"),
    ("Accent", "accent-foreground", "accent"),
]


def resolve_tokens(ramps):
    return ({n: ramps[r][s] for n, r, s in TOKENS_LIGHT}, {n: ramps[r][s] for n, r, s in TOKENS_DARK})


def oklch_value(h):
    l, c, hue = _theme_oklch(h)
    return f"oklch({to_fixed(l, 3)} {to_fixed(c, 3)} {to_fixed(0 if c == 0 else hue, 1)})"


def theme_tailwind(ramps):
    """Tailwind CSS v4 with shadcn/ui tokens: @theme ramps, :root and .dark tokens, @theme inline."""
    vars_ = [f"  --color-{r}-{s}: {oklch_value(ramps[r][s])};" for r in ROLES for s in THEME_STEPS]
    tok = lambda ts: [f"  --{n}: var(--color-{r}-{s});" for n, r, s in ts]
    inline = [f"  --color-{n}: var(--{n});" for n, _, _ in TOKENS_LIGHT] + \
             [f"  --radius-{k}: calc(var(--radius) * {v});" for k, v in RADIUS]
    lines = (["@theme {"] + vars_ + ["}", ""]
             + [":root {"] + vars_ + ["  --radius: 0.625rem;"] + tok(TOKENS_LIGHT) + ["}", ""]
             + [".dark {"] + tok(TOKENS_DARK) + ["}", ""]
             + ["@theme inline {"] + inline + ["}", ""])
    return "\n".join(lines)


def theme_css(ramps):
    """Plain CSS custom properties in hex, with light and dark tokens. No framework needed."""
    light, dark = resolve_tokens(ramps)
    lines = [":root {"] + [f"  --{r}-{s}: {ramps[r][s]};" for r in ROLES for s in THEME_STEPS]
    lines += [f"  --{n}: var(--{r}-{s});" for n, r, s in TOKENS_LIGHT] + ["}", ""]
    lines += ["@media (prefers-color-scheme: dark) {", "  :root {"]
    lines += [f"    --{n}: var(--{r}-{s});" for n, r, s in TOKENS_DARK] + ["  }", "}", ""]
    return "\n".join(lines)


def theme_tailwind3(ramps):
    """A tailwind.config.js colours block (Tailwind v3), hex, steps 1 to 12."""
    lines = ["module.exports = {", "  theme: {", "    extend: {", "      colors: {"]
    for r in ROLES:
        body = ", ".join(f"{s}: '{ramps[r][s]}'" for s in THEME_STEPS)
        lines.append(f"        {r}: {{ {body} }},")
    lines += ["      },", "    },", "  },", "};", ""]
    return "\n".join(lines)


# --- Contrast ------------------------------------------------------------------------------

def _apca_y(c):
    v = [math.pow(x / 255, 2.4) for x in (c.r, c.g, c.b)]
    lum = 0.2126729 * v[0] + 0.7151522 * v[1] + 0.072175 * v[2]
    return lum if lum > 0.022 else lum + math.pow(0.022 - lum, 1.414)


def apca_signed(text, background):
    """APCA Lc. Positive means dark text on a light background."""
    txt, back = _apca_y(text), _apca_y(background)
    if abs(back - txt) < 0.0005:
        return 0.0
    if back > txt:
        s = (math.pow(back, 0.56) - math.pow(txt, 0.57)) * 1.14
        return 0.0 if s < 0.1 else (s - 0.027) * 100
    s = (math.pow(back, 0.65) - math.pow(txt, 0.62)) * 1.14
    return 0.0 if s > -0.1 else (s + 0.027) * 100


def score(text, background, g):
    if g == "wcag2":
        return Colour.contrast(text, background)
    return abs(apca_signed(text, background))


def shown_score(raw, g):
    """Cut, never rounded, so a pair never passes by rounding up."""
    return math.floor(raw * 100 + 1e-9) / 100 if g == "wcag2" else math.floor(raw + 1e-9)


def format_score(raw, g):
    shown = shown_score(raw, g)
    if g == "apca":
        return f"Lc {int(shown)}"
    s = "%.2f" % shown
    return s.rstrip("0").rstrip(".") + ":1"


def passes(raw, threshold, g):
    return shown_score(raw, g) >= threshold


PASS_MARKS = {
    "wcag2": [("AA text", 4.5), ("AA large text", 3), ("AAA text", 7), ("AAA large text", 4.5),
              ("UI components", 3)],
    "apca": [("Preferred body text", 90), ("Body text", 75), ("Other text", 60),
             ("Large text and headlines", 45), ("Spot text and UI", 30), ("Non-text minimum", 15)],
}
ALL_GREEN = {"wcag2": 7, "apca": 90}


def adjusted(hex_, other, is_text, g):
    """hex_ at the OKLCH lightness nearest its own that passes every mark against `other`,
    keeping hue and as much chroma as the gamut allows. When none does, the best-scoring one."""
    start, fixed = colour(hex_), colour(other)
    l0, c, h = start.oklch
    c = 0 if math.isnan(c) else c
    h = 0 if math.isnan(h) else h
    sc = (lambda cand: score(cand, fixed, g)) if is_text else (lambda cand: score(fixed, cand, g))
    if passes(sc(start), ALL_GREEN[g], g):
        return start.hex, True
    best = nearest = None
    for i in range(401):
        l = i / 400
        cand = colour(in_gamut(l, c, h))
        s = sc(cand)
        if best is None or s > best[1]:
            best = (cand.hex, s)
        if passes(s, ALL_GREEN[g], g) and (nearest is None or abs(l - l0) < nearest[1]):
            nearest = (cand.hex, abs(l - l0))
    if nearest:
        return nearest[0], True
    return (best[0] if best else start.hex), False


# --- Reports ---------------------------------------------------------------------------------
# Each command builds a list of sections. The text and HTML renderers read the same sections,
# so the terminal and the page always show the same colours.

INFO = {
    "complementary": "Your colour and the hue opposite it on the wheel. Strong contrast.",
    "split": "Your colour and the two hues either side of its opposite. Contrast with less tension.",
    "triadic": "Three hues evenly spaced round the wheel. Lively and balanced.",
    "rectangle": "Two complementary pairs 60° apart. Rich, and easier to balance than a square.",
    "tetradic": "Four hues 90° apart. Works best when one colour leads.",
    "accented": "Neighbours of your colour, plus its opposite as a highlight.",
    "analogous": "Neighbouring hues either side of your colour. Calm and cohesive.",
    "monochrome": "One hue from light to dark.",
    "neutrals": "Greys warmed or cooled toward your colour's hue.",
    "sequential": "For data that only rises. One hue in even steps from light to dark.",
    "diverging": "For data around a midpoint. Two deep ends meet at a light neutral.",
    "categorical": "For data categories. Distinct hues of equal weight, so none stands out.",
    "shades": "Your colour mixed toward black.",
    "tones": "Your colour mixed toward grey of the same lightness.",
    "tints": "Your colour mixed toward white.",
    "lightness": "Hue and colourfulness kept. Only lightness changes, in even steps.",
    "hueshift": "Highlights lean warm and shadows lean cool, the way light behaves.",
    "straight": "Straight through OKLab. Stays clean, with no detour through other hues.",
    "short": "The short way round the hue wheel, in OKLCH.",
    "long": "The long way round the hue wheel, in OKLCH. Passes through more hues.",
}
BLEND_TITLES = {"straight": "Straight", "short": "Short way round", "long": "Long way round"}
GUIDE_NAMES = {"wcag2": "WCAG 2", "apca": "APCA"}


def rows_section(title, rows, note=""):
    """rows: (title, info, colours, base_index)."""
    return {"type": "rows", "title": title, "note": note, "rows": rows}


def scale_section(base, kinds, steps=None, space="oklch"):
    rows = [(TITLES[k], INFO[k], *scale(base, k, steps, space)) for k in kinds]
    return rows_section("Scale", rows, f"{space.upper()}.")


def pair_section(base, kinds, steps=None, space="oklch"):
    rows = [(TITLES[k], INFO[k], *scheme(base, k, steps, space)) for k in kinds]
    return rows_section("Pair", rows, f"{space.upper()}.")


def mix_section(x, y, steps=12, blends=("straight",), via=None):
    rows = [(BLEND_TITLES[b], INFO[b], mix(x, y, steps, b, via), -1) for b in blends]
    return rows_section("Mix", rows, f"{x} to {y}" + (f" through {via}" if via else "") + ".")


def theme_section(base, anchor=None):
    ramps = theme_ramps(base, anchor)
    step = anchor if anchor in THEME_STEPS else auto_step(base)
    light, dark = resolve_tokens(ramps)
    return {"type": "theme", "title": "Theme", "base": base, "ramps": ramps, "anchor": step,
            "tokens": {"light": light, "dark": dark}}


def pair_scores(fg, bg):
    out = {}
    for g in ("wcag2", "apca"):
        raw = score(colour(fg), colour(bg), g)
        out[g] = (format_score(raw, g), [(label, passes(raw, t, g)) for label, t in PASS_MARKS[g]])
    return out


def contrast_section(pairs):
    return {"type": "contrast", "title": "Contrast", "pairs": [(fg, bg, pair_scores(fg, bg)) for fg, bg in pairs]}


def adjust_section(fg, bg, guidelines):
    fixes = []
    for g in guidelines:
        for side, h, other, is_text in (("text", fg, bg, True), ("background", bg, fg, False)):
            new, ok = adjusted(h, other, is_text, g)
            t, b = (new, bg) if is_text else (fg, new)
            fixes.append({"guideline": g, "side": side, "from": h, "to": new, "passes": ok,
                          "text": t, "background": b, "score": format_score(score(colour(t), colour(b), g), g)})
    return {"type": "adjust", "title": "Adjust", "fg": fg, "bg": bg, "fixes": fixes}


def token_checks(tokens):
    out = []
    for mode in ("light", "dark"):
        for label, t, b in TOKEN_CHECKS:
            fg, bg = tokens[mode][t], tokens[mode][b]
            w = score(colour(fg), colour(bg), "wcag2")
            a = score(colour(fg), colour(bg), "apca")
            out.append((mode, label, fg, bg, format_score(w, "wcag2"), passes(w, 4.5, "wcag2"), format_score(a, "apca")))
    return out


# --- Text ------------------------------------------------------------------------------------

def text_rows(sec):
    out = [f"== {sec['title']} ==  {sec['note']}  [ ] marks your colour."]
    for title, _, colours, bi in sec["rows"]:
        out.append(f"\n{title}\n  " + " ".join(f"[{c}]" if i == bi else c for i, c in enumerate(colours)))
    return "\n".join(out)


def text_theme(sec):
    # Steps down the side and roles across, so the table stays narrow enough for a terminal.
    ramps, anchor = sec["ramps"], sec["anchor"]
    out = [f"== Theme ==  Your colour is primary step {anchor}, marked *.", "",
           "step " + "".join(r.ljust(10) for r in ROLES).rstrip()]
    for s in THEME_STEPS:
        cells = [(ramps[r][s] + ("*" if r == "primary" and s == anchor else "")).ljust(10) for r in ROLES]
        out.append(f"{s:>4} " + "".join(cells).rstrip())
    out.append("\nToken checks, text on surface:")
    for mode, label, fg, bg, w, ok, a in token_checks(sec["tokens"]):
        out.append(f"  {mode:5} {label:17} {fg} on {bg} {w:>8} AA {'pass' if ok else 'FAIL'}, {a}")
    return "\n".join(out)


def text_contrast(sec):
    out = ["== Contrast =="]
    for fg, bg, sc in sec["pairs"]:
        out.append(f"\n{fg} text on {bg}")
        for g in ("wcag2", "apca"):
            shown, marks = sc[g]
            out.append(f"  {GUIDE_NAMES[g]}: {shown}  (" + ", ".join(f"{l} {'pass' if p else 'fail'}" for l, p in marks) + ")")
    return "\n".join(out)


def text_adjust(sec):
    out = ["== Adjust ==  Lightness only, until every pass mark is met (7:1 for WCAG 2, Lc 90 for APCA)."]
    for f in sec["fixes"]:
        note = "" if f["passes"] else "  (no lightness passes every mark; this is the best one)"
        out.append(f"  {GUIDE_NAMES[f['guideline']]:6} {f['side']:10} {f['from']} -> {f['to']}, "
                   f"{f['text']} on {f['background']} scores {f['score']}{note}")
    return "\n".join(out)


def render_text(sections):
    fns = {"rows": text_rows, "theme": text_theme, "contrast": text_contrast, "adjust": text_adjust}
    return "\n\n".join(fns[s["type"]](s) for s in sections)


# --- HTML ------------------------------------------------------------------------------------

def ink(h):
    """Black or white, whichever reads better on h."""
    c = colour(h)
    return "#000000" if Colour.contrast(colour("#000000"), c) >= Colour.contrast(colour("#FFFFFF"), c) else "#FFFFFF"


def esc(s):
    return html.escape(str(s), quote=True)


def swatch(h, mine=False, size=""):
    label = f"{h}, your colour" if mine else h
    return (f'<button type="button" class="sw{" mine" if mine else ""}{size}" style="background:{h};color:{ink(h)}" '
            f'data-copy="{h}" aria-label="Copy {esc(label)}"><span>{h}</span></button>')


def html_rows(sec):
    rows = []
    for title, info, colours, bi in sec["rows"]:
        strip = "".join(swatch(c, i == bi) for i, c in enumerate(colours))
        rows.append(f'<div class="row"><div class="row-head"><h3>{esc(title)}</h3><p>{esc(info)}</p></div>'
                    f'<div class="strip" style="--n:{len(colours)}">{strip}</div></div>')
    return "".join(rows)


def html_theme(sec):
    ramps, anchor, tokens = sec["ramps"], sec["anchor"], sec["tokens"]
    head = "".join(f'<th scope="col"{" class=at" if s == anchor else ""}>{s}</th>' for s in THEME_STEPS)
    body = "".join(
        f'<tr><th scope="row">{r}</th>' + "".join(
            f"<td>{swatch(ramps[r][s], r == 'primary' and s == anchor, ' sm')}</td>" for s in THEME_STEPS) + "</tr>"
        for r in ROLES)
    grid = (f'<p class="lede">Eight roles in twelve steps, from background (1) to text (12). '
            f'Your colour sits at primary step {anchor}.</p>'
            f'<div class="scroll"><table class="grid"><thead><tr><td></td>{head}</tr></thead><tbody>{body}</tbody></table></div>')

    def preview(mode):
        t = tokens[mode]
        style = ";".join(f"--{k}:{v}" for k, v in t.items())
        dots = "".join(f'<i style="background:var(--chart-{i})"></i>' for i in range(1, 6))
        return (f'<div class="pv" style="{style}"><p class="pv-mode">{mode.capitalize()}</p>'
                f'<div class="pv-card"><h4>Card title</h4><p>Body text in the foreground colour reads on the card.</p>'
                f'<p class="pv-muted">Muted text for captions and help.</p>'
                f'<div class="pv-actions"><span class="pv-btn">Primary</span><span class="pv-btn2">Secondary</span>'
                f'<span class="pv-badge">Accent</span></div>'
                f'<p class="pv-danger">Destructive message</p><div class="pv-chart">{dots}</div></div></div>')

    checks = "".join(
        f'<tr><td>{mode}</td><td>{esc(label)}</td><td><span class="chip" style="background:{bg};color:{fg}">Aa</span> '
        f'<code>{fg}</code> on <code>{bg}</code></td><td>{w}</td><td class="{"ok" if ok else "no"}">{"AA pass" if ok else "AA fail"}</td><td>{a}</td></tr>'
        for mode, label, fg, bg, w, ok, a in token_checks(tokens))
    code = "".join(
        f'<details><summary>{label}</summary><div class="code"><button type="button" class="copy" data-copy-from="code-{key}">Copy</button>'
        f'<pre id="code-{key}" tabindex="0">{esc(fn(ramps))}</pre></div></details>'
        for key, label, fn in (("tw4", "Tailwind CSS v4 with shadcn/ui tokens", theme_tailwind),
                               ("tw3", "Tailwind v3 config", theme_tailwind3), ("css", "Plain CSS variables", theme_css)))
    return (grid + f'<h3 class="sub">Tokens in use</h3><div class="pvs">{preview("light")}{preview("dark")}</div>'
            f'<div class="scroll"><table class="checks"><thead><tr><th>Mode</th><th>Pair</th><th>Colours</th><th>WCAG 2</th><th>AA</th><th>APCA</th></tr></thead>'
            f'<tbody>{checks}</tbody></table></div><h3 class="sub">Export</h3>{code}')


def marks_html(marks):
    return "".join(f'<li class="{"ok" if p else "no"}">{esc(l)}<span class="sr">, {"passes" if p else "fails"}</span></li>' for l, p in marks)


def html_contrast(sec):
    out = []
    for fg, bg, sc in sec["pairs"]:
        out.append(
            f'<div class="pair"><div class="sample" style="background:{bg};color:{fg}"><span class="big">Aa</span>'
            f'<span>The quick brown fox jumps over the lazy dog.</span></div><div class="scores">'
            f'<p class="pair-name"><code>{fg}</code> text on <code>{bg}</code></p>'
            + "".join(f'<p class="score"><b>{sc[g][0]}</b> {GUIDE_NAMES[g]}</p><ul class="marks">{marks_html(sc[g][1])}</ul>'
                      for g in ("wcag2", "apca"))
            + "</div></div>")
    return '<div class="pairs">' + "".join(out) + "</div>"


def html_adjust(sec):
    fg, bg = sec["fg"], sec["bg"]
    tiles = [f'<figure class="fix"><div class="sample sm" style="background:{bg};color:{fg}"><span class="big">Aa</span></div>'
             f'<figcaption><b>Now</b><br><code>{fg}</code> on <code>{bg}</code></figcaption></figure>']
    for f in sec["fixes"]:
        verdict = f["score"] if f["passes"] else f'{f["score"]}, best possible'
        tiles.append(
            f'<figure class="fix"><div class="sample sm" style="background:{f["background"]};color:{f["text"]}"><span class="big">Aa</span></div>'
            f'<figcaption><b>{GUIDE_NAMES[f["guideline"]]}, change the {f["side"]}</b><br>'
            f'<code>{f["from"]}</code> to <code>{f["to"]}</code> {swatch(f["to"], size=" dot")}<br>{verdict}</figcaption></figure>')
    return ('<p class="lede">Lightness only, keeping the hue, until every pass mark is met '
            '(7:1 for WCAG 2, Lc 90 for APCA).</p><div class="fixes">' + "".join(tiles) + "</div>")


CSS = """
:root{color-scheme:light dark;--bg:#f7f7f5;--fg:#17181b;--soft:#5d626b;--rule:#e2e2de;--card:#fff;--ok:#16794a;--no:#b3261e;
--sans:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#121315;--fg:#ececea;--soft:#9b9fa6;--rule:#2b2d31;--card:#1a1b1e;--ok:#5fcf8f;--no:#ff8a80}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 var(--sans)}
main{max-width:1180px;margin:0 auto;padding:40px 28px 96px}
header.top{display:flex;gap:24px;align-items:center;margin-bottom:28px}
.hero{width:112px;height:112px;border-radius:20px;flex:none;box-shadow:inset 0 0 0 1px rgb(0 0 0/.08)}
h1{font-size:30px;line-height:1.15;margin:0 0 6px;letter-spacing:-.01em}
h1 code{font:inherit}
.meta{margin:0;color:var(--soft);font-family:var(--mono);font-size:13px}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px;position:sticky;top:0;padding:10px 0;background:var(--bg);z-index:2}
nav a{color:var(--fg);text-decoration:none;font-size:13px;padding:5px 12px;border:1px solid var(--rule);border-radius:999px}
nav a:hover{border-color:var(--soft)}
section{padding-top:36px;scroll-margin-top:48px}
h2{font-size:22px;margin:0 0 4px;letter-spacing:-.01em}
h2+.note{margin:0 0 18px;color:var(--soft)}
.lede{color:var(--soft);margin:0 0 16px}
.row{display:grid;grid-template-columns:220px 1fr;gap:20px;align-items:center;padding:12px 0;border-top:1px solid var(--rule)}
.row-head h3{font-size:15px;margin:0}
.row-head p{margin:2px 0 0;color:var(--soft);font-size:13px;line-height:1.4}
.strip{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:4px}
.sw{position:relative;display:flex;align-items:flex-end;height:76px;width:100%;padding:8px;border:0;border-radius:8px;
font:500 11px/1 var(--mono);cursor:copy;box-shadow:inset 0 0 0 1px rgb(0 0 0/.07);transition:transform .12s}
.sw:hover{transform:translateY(-2px)}
.sw:focus-visible{outline:2px solid var(--fg);outline-offset:2px}
.sw span{white-space:nowrap;overflow:hidden;text-overflow:clip}
.sw.mine::after{content:"";position:absolute;top:8px;right:8px;width:9px;height:9px;border-radius:50%;background:currentColor}
.sw.sm{height:48px;padding:6px;font-size:10px}
.sw.sm.mine::after{top:6px;right:6px;width:7px;height:7px}
.sw.dot{display:inline-block;width:14px;height:14px;padding:0;border-radius:50%;vertical-align:-2px;margin-left:4px}
.sw.dot span{display:none}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%}
.grid{min-width:760px;table-layout:fixed}
.grid th{font:500 12px var(--mono);color:var(--soft);text-align:left;padding:4px 2px}
.grid thead th{text-align:center}
.grid tbody th{width:88px;font-family:var(--sans);font-size:13px;color:var(--fg)}
.grid th.at{color:var(--fg)}
.grid td{padding:2px}
h3.sub{font-size:16px;margin:32px 0 12px}
.pvs{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.pv{background:var(--background);color:var(--foreground);border:1px solid var(--border);border-radius:14px;padding:20px}
.pv-mode{margin:0 0 12px;font:500 12px var(--mono);color:var(--muted-foreground)}
.pv-card{background:var(--card);color:var(--card-foreground);border:1px solid var(--border);border-radius:10px;padding:18px}
.pv-card h4{margin:0 0 6px;font-size:17px}
.pv-card p{margin:0 0 6px}
.pv-muted{color:var(--muted-foreground);font-size:13px}
.pv-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:14px 0}
.pv-btn,.pv-btn2,.pv-badge{border-radius:8px;padding:7px 14px;font-size:13px;font-weight:500}
.pv-btn{background:var(--primary);color:var(--primary-foreground)}
.pv-btn2{background:var(--secondary);color:var(--secondary-foreground)}
.pv-badge{background:var(--accent);color:var(--accent-foreground);border-radius:999px;padding:4px 10px;font-size:12px}
.pv-danger{color:var(--destructive);font-size:13px}
.pv-chart{display:flex;gap:6px;margin-top:12px}
.pv-chart i{width:28px;height:28px;border-radius:6px}
.checks{margin-top:16px;font-size:13px;min-width:620px}
.checks th{text-align:left;color:var(--soft);font-weight:500;padding:6px 8px;border-bottom:1px solid var(--rule)}
.checks td{padding:6px 8px;border-bottom:1px solid var(--rule)}
code{font:12px var(--mono)}
.chip{display:inline-block;padding:2px 7px;border-radius:5px;font-weight:600;font-size:12px;box-shadow:inset 0 0 0 1px rgb(0 0 0/.08)}
.ok{color:var(--ok)} .no{color:var(--no)}
td.ok,td.no{font-weight:600}
details{border:1px solid var(--rule);border-radius:10px;margin:8px 0;background:var(--card)}
summary{cursor:pointer;padding:12px 16px;font-weight:500}
.code{position:relative;border-top:1px solid var(--rule)}
pre{margin:0;padding:16px;max-height:360px;overflow:auto;font:12px/1.5 var(--mono)}
.copy{position:absolute;top:10px;right:18px;font:500 12px var(--sans);padding:5px 12px;border-radius:6px;border:1px solid var(--rule);background:var(--bg);color:var(--fg);cursor:pointer}
.pairs{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.pair{border:1px solid var(--rule);border-radius:14px;overflow:hidden;background:var(--card)}
.sample{display:flex;flex-direction:column;gap:6px;padding:22px;box-shadow:inset 0 -1px 0 rgb(0 0 0/.06)}
.sample .big{font-size:44px;font-weight:600;line-height:1}
.sample.sm{padding:16px;align-items:center;justify-content:center;height:96px;border-radius:10px}
.scores{padding:14px 18px 18px}
.pair-name{margin:0 0 10px}
.score{margin:12px 0 6px}
.score b{font-size:20px;margin-right:4px}
.marks{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px}
.marks li{font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid currentColor}
.marks li.ok::before{content:"✓ "} .marks li.no::before{content:"✗ "}
.fixes{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px}
.fix{margin:0}
.fix figcaption{font-size:13px;margin-top:8px;color:var(--soft);line-height:1.6}
.fix figcaption b{color:var(--fg);font-weight:600}
pre:focus-visible{outline:2px solid var(--fg);outline-offset:-2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
footer{margin-top:64px;color:var(--soft);font-size:12px}
#status{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--fg);color:var(--bg);padding:8px 16px;border-radius:999px;font-size:13px;opacity:0;transition:opacity .2s;pointer-events:none}
#status.on{opacity:1}
@media (max-width:760px){main{padding:24px 16px 64px}nav{flex-wrap:nowrap;overflow-x:auto}nav a{flex:none}.row{grid-template-columns:1fr;gap:8px}.strip{grid-template-columns:repeat(4,minmax(0,1fr))}.pvs,.pairs{grid-template-columns:1fr}.hero{width:72px;height:72px;border-radius:14px}h1{font-size:24px}}
@media (prefers-reduced-motion:reduce){.sw{transition:none}}
"""

JS = """
const st=document.getElementById('status');let tm;
function say(t){st.textContent=t;st.classList.add('on');clearTimeout(tm);tm=setTimeout(()=>st.classList.remove('on'),1400)}
async function put(t){try{await navigator.clipboard.writeText(t)}catch(e){const a=document.createElement('textarea');a.value=t;document.body.append(a);a.select();document.execCommand('copy');a.remove()}}
document.addEventListener('click',async e=>{const b=e.target.closest('[data-copy],[data-copy-from]');if(!b)return;
const t=b.dataset.copy||document.getElementById(b.dataset.copyFrom).textContent;await put(t);say(b.dataset.copy?'Copied '+t:'Copied')});
"""


def render_html(title, base, sections):
    fns = {"rows": html_rows, "theme": html_theme, "contrast": html_contrast, "adjust": html_adjust}
    nav = "".join(f'<a href="#{s["title"].lower()}">{esc(s["title"])}</a>' for s in sections)
    body = "".join(
        f'<section id="{s["title"].lower()}"><h2>{esc(s["title"])}</h2>'
        + (f'<p class="note">{esc(s["note"])} The dot marks your colour. Click any swatch to copy its hex.</p>' if s["type"] == "rows" else "")
        + fns[s["type"]](s) + "</section>" for s in sections)
    hero = f'<div class="hero" style="background:{base}"></div>' if base else ""
    meta = f'<p class="meta">{oklch_value(base)}</p>' if base else ""
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title)}</title><style>{CSS}</style></head><body><main>'
            f'<header class="top">{hero}<div><h1>{esc(title)}</h1>{meta}</div></header><nav aria-label="Sections">{nav}</nav>{body}'
            f'<footer>Made with irodori. Every colour is in sRGB.</footer></main>'
            f'<div id="status" role="status" aria-live="polite"></div><script>{JS}</script></body></html>')


def write_html(page, name, out=None):
    path = out or os.path.join(tempfile.gettempdir(), "irodori", name)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return os.path.abspath(path)


# --- Command line ----------------------------------------------------------------------------

def need(hex_text):
    h = parse_colour(hex_text)
    if h is None:
        sys.exit(f"error: {hex_text!r} is not a hex colour. Use #RGB or #RRGGBB.")
    return h


def main(argv=None):
    p = argparse.ArgumentParser(prog="irodori", description="Build palettes from one colour.")
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.add_argument("--html", action="store_true", help="also write a page of swatches and print its path")
    p.add_argument("--out", help="where to write the page (default: a file in the system temp folder)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scale", help="shades, tones, tints, lightness and hue-shifted steps")
    s.add_argument("colour")
    s.add_argument("--kind", choices=SCALES + ["all"], default="all")
    s.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    s.add_argument("--space", choices=["oklch", "hsl", "rgb"], default="oklch")

    s = sub.add_parser("pair", help="harmony sets and data palettes")
    s.add_argument("colour")
    s.add_argument("--kind", choices=SCHEMES + ["all"], default="all")
    s.add_argument("--steps", type=int, default=DEFAULT_STEPS, help="for the sets that take a count")
    s.add_argument("--space", choices=["oklch", "hsl", "rgb"], default="oklch")

    s = sub.add_parser("mix", help="blend from one colour to another")
    s.add_argument("colour")
    s.add_argument("other")
    s.add_argument("--steps", type=int, default=12, help="3 to 12, ends included")
    s.add_argument("--blend", choices=list(BLENDS) + ["all"], default="all")
    s.add_argument("--via", help="a middle colour, pinned at the centre swatch")

    s = sub.add_parser("theme", help="eight roles in twelve steps, with tokens")
    s.add_argument("colour")
    s.add_argument("--anchor", default="auto", help="step 1 to 12 for the primary, or auto")
    s.add_argument("--format", choices=["table", "tailwind", "tailwind3", "css", "json"], default="table")

    s = sub.add_parser("contrast", help="WCAG 2 and APCA scores for text on a background")
    s.add_argument("text")
    s.add_argument("background")

    s = sub.add_parser("adjust", help="fix a failing pair by changing lightness only")
    s.add_argument("text")
    s.add_argument("background")
    s.add_argument("--guideline", choices=["wcag2", "apca", "both"], default="both")

    s = sub.add_parser("all", help="scales, pairs, theme and contrast in one go")
    s.add_argument("colour")
    s.add_argument("--with", dest="other", help="a second colour, to add a mix")

    a = p.parse_args(argv)
    guidelines = ["wcag2", "apca"] if getattr(a, "guideline", "both") == "both" else [a.guideline]

    # JSON and the theme's code formats print data, not a report.
    if a.cmd in ("scale", "pair") and a.json:
        fn, kinds = (scale, SCALES) if a.cmd == "scale" else (scheme, SCHEMES)
        res = {k: fn(need(a.colour), k, min(MAX_STEPS, a.steps), a.space) for k in (kinds if a.kind == "all" else [a.kind])}
        return print(json.dumps({k: {"colours": c, "baseIndex": bi} for k, (c, bi) in res.items()}, indent=2))
    if a.cmd == "mix" and a.json:
        blends = list(BLENDS) if a.blend == "all" else [a.blend]
        x, y, via = need(a.colour), need(a.other), (need(a.via) if a.via else None)
        return print(json.dumps({b: mix(x, y, a.steps, b, via) for b in blends}, indent=2))
    if a.cmd == "theme" and (a.json or a.format == "json"):
        sec = theme_section(need(a.colour), None if a.anchor == "auto" else int(a.anchor))
        return print(json.dumps({"anchor": sec["anchor"], "ramps": sec["ramps"], "tokens": sec["tokens"]}, indent=2))
    if a.cmd == "contrast" and a.json:
        fg, bg = colour(need(a.text)), colour(need(a.background))
        return print(json.dumps({g: {"score": shown_score(score(fg, bg, g), g),
                                     "marks": {l: passes(score(fg, bg, g), t, g) for l, t in PASS_MARKS[g]}}
                                 for g in ("wcag2", "apca")}, indent=2))
    if a.cmd == "adjust" and a.json:
        fg, bg = need(a.text), need(a.background)
        return print(json.dumps({g: {"fg": adjusted(fg, bg, True, g), "bg": adjusted(bg, fg, False, g)} for g in guidelines}, indent=2))

    base = None
    if a.cmd == "scale":
        base = need(a.colour)
        sections = [scale_section(base, SCALES if a.kind == "all" else [a.kind], min(MAX_STEPS, a.steps), a.space)]
    elif a.cmd == "pair":
        base = need(a.colour)
        sections = [pair_section(base, SCHEMES if a.kind == "all" else [a.kind], min(MAX_STEPS, a.steps), a.space)]
    elif a.cmd == "mix":
        base = need(a.colour)
        sections = [mix_section(base, need(a.other), a.steps, list(BLENDS) if a.blend == "all" else [a.blend],
                                need(a.via) if a.via else None)]
    elif a.cmd == "theme":
        base = need(a.colour)
        sec = theme_section(base, None if a.anchor == "auto" else int(a.anchor))
        if a.format != "table":
            fn = {"tailwind": theme_tailwind, "tailwind3": theme_tailwind3, "css": theme_css}[a.format]
            print(fn(sec["ramps"]))
        sections = [sec]
    elif a.cmd == "contrast":
        sections = [contrast_section([(need(a.text), need(a.background))])]
    elif a.cmd == "adjust":
        fg, bg = need(a.text), need(a.background)
        sections = [contrast_section([(fg, bg)]), adjust_section(fg, bg, guidelines)]
    else:
        base = need(a.colour)
        sections = [scale_section(base, SCALES), pair_section(base, SCHEMES)]
        if a.other:
            sections.append(mix_section(base, need(a.other)))
        sections += [theme_section(base), contrast_section([(base, "#FFFFFF"), (base, "#000000")])]
        if not passes(score(colour(base), colour("#FFFFFF"), "wcag2"), 4.5, "wcag2"):
            sections.append(adjust_section(base, "#FFFFFF", ["wcag2", "apca"]))

    if not (a.cmd == "theme" and a.format != "table"):
        print(render_text(sections))
    if a.html:
        subject = base or f"{need(a.text)} on {need(a.background)}"
        title = {"all": f"Everything from {subject}", "contrast": f"Contrast of {subject}",
                 "adjust": f"Fixing {subject}"}.get(a.cmd, f"{a.cmd.capitalize()} from {subject}")
        name = "irodori-" + "-".join(x.lstrip("#") for x in subject.split(" on ")) + f"-{a.cmd}.html"
        print("\nHTML: " + write_html(render_html(title, base, sections), name, a.out))


if __name__ == "__main__":
    main()
