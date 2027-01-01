# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""I colori di Kenoma Viewer: gli stessi temi della versione Mac. Qui niente Qt, così si prova da solo."""
import math
from dataclasses import asdict, dataclass, replace
from typing import Optional


@dataclass(frozen=True)
class Colori:
    nome: str = "Pesca"
    tinta: float = 35
    intensita: float = 45
    luce: str = "scuro"
    accento: str = "#ff9d76"
    angoli: float = 18
    sfondo: Optional[str] = None
    trasparenza: float = 0.45

    def dizionario(self):
        return asdict(self)

    @staticmethod
    def da(d):
        """Dalle impostazioni salvate: ciò che non va bene torna al valore normale."""
        base, r = Colori(), {}
        if not isinstance(d, dict):
            return base
        for k, v in asdict(base).items():
            x = d.get(k, v)
            if isinstance(v, (int, float)):
                x = float(x) if isinstance(x, (int, float)) and math.isfinite(x) else v
            elif k != "sfondo" and not isinstance(x, str):
                x = v
            r[k] = x
        r["tinta"] %= 360
        r["intensita"] = min(100, max(0, r["intensita"]))
        r["angoli"] = min(30, max(0, r["angoli"]))
        r["trasparenza"] = min(0.8, max(0, r["trasparenza"]))
        if r["luce"] not in LUCI:
            r["luce"] = "scuro"
        if esadecimale(r["accento"]) is None:
            r["accento"] = base.accento
        if r["sfondo"] not in [c.sfondo for c in KENOMA]:
            r["sfondo"] = None
        return Colori(**r)

    def con(self, **k):
        return replace(self, **k)

    def gemello(self, luce):
        """Lo stesso sfondo nell'altra luce."""
        for i, c in enumerate(KENOMA):
            if self.sfondo and c.sfondo == self.sfondo:
                return next((x for x in (c, KENOMA[(i + 3) % 6]) if x.luce == luce), None)
        return None


LUCI = {
    "scuro": (0.215, 0.265, 0.325, 0.42, 0.96, 0.77, 0.82),
    "medio": (0.38, 0.43, 0.485, 0.58, 0.985, 0.87, 0.93),
    "chiaro": (0.935, 0.98, 0.925, 0.8, 0.27, 0.48, 0.5),
}
KENOMA = [
    Colori("Fenice notte", 288, 62, "scuro", "#ff9a3c", sfondo="A-fenice-scuro"),
    Colori("Alba notte", 300, 58, "scuro", "#ffb347", sfondo="B-alba-scuro"),
    Colori("Luce notte", 280, 66, "scuro", "#f0a07c", sfondo="C-luce-scuro"),
    Colori("Fenice giorno", 62, 45, "chiaro", "#f0641f", sfondo="A-fenice-chiaro"),
    Colori("Alba giorno", 285, 32, "chiaro", "#f07a2c", sfondo="B-alba-chiaro"),
    Colori("Luce giorno", 55, 60, "chiaro", "#e8925c", sfondo="C-luce-chiaro"),
]
PRONTE = [
    Colori(),
    Colori("Lavanda", 300, 60, "scuro", "#c3a6ff"),
    Colori("Laguna", 215, 60, "scuro", "#6fd3e3"),
    Colori("Bosco", 155, 45, "scuro", "#93d6a2"),
    Colori("Petalo", 5, 55, "chiaro", "#ee7f9f"),
    Colori("Crema", 80, 55, "chiaro", "#e79a4b"),
    Colori("Cielo", 240, 50, "chiaro", "#5c9df0"),
    Colori("Grafite", 260, 0, "medio", "#e8e4dc"),
]


def lineare(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def gamma(v):
    return v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def oklch(L, c, h):
    """Riduce la saturazione finché il colore esiste sullo schermo."""
    while True:
        a, b = c * math.cos(math.radians(h)), c * math.sin(math.radians(h))
        l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
        v = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
             -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
             -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if c < 0.002 or all(-0.002 < x < 1.002 for x in v):
            return tuple(gamma(min(1, max(0, x))) for x in v)
        c *= 0.94


def in_oklch(rgb):
    r, g, b = (lineare(x) for x in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def esadecimale(s):
    try:
        n = int(s[1:], 16) if isinstance(s, str) and len(s) == 7 and s[0] == "#" else None
    except ValueError:
        n = None
    return None if n is None else ((n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255)


def testo(v):
    return "#" + "".join("%02x" % round(x * 255) for x in v)


def luminanza(v):
    return 0.2126 * lineare(v[0]) + 0.7152 * lineare(v[1]) + 0.0722 * lineare(v[2])


def contrasto(a, b):
    x, y = sorted((luminanza(a), luminanza(b)))
    return (y + 0.05) / (x + 0.05)


class Tema:
    """Tutti i colori dell'interfaccia, ricavati dalle scelte di chi usa il programma."""

    def __init__(self, c: Colori):
        v, k = LUCI[c.luce], c.intensita / 100
        self.colori, self.chiaro, self.r = c, c.luce == "chiaro", c.angoli

        def fondo(L):
            return oklch(L, k * (0.05 if self.chiaro else 0.075), c.tinta)
        a = esadecimale(c.accento) or (1, 0.6, 0.45)
        q, pan = in_oklch(a), fondo(v[1])
        peso = 0.2 if self.chiaro else 0.12 if c.luce == "medio" else 0.24
        self.grezzi = {
            "bg": fondo(v[0]), "pan": pan, "alto": fondo(v[2]), "riga": fondo(v[3]),
            "ink": oklch(v[4], k * 0.02, c.tinta), "dim": oklch(v[5], k * 0.03, c.tinta),
            "acc": a, "accT": oklch(v[6], q[1], q[2]), "sel": tuple(x * peso + y * (1 - peso) for x, y in zip(a, pan)),
            "accInk": (0.11, 0.08, 0.07) if luminanza(a) > 0.2 else (1, 1, 1),
        }
        for n, x in self.grezzi.items():
            setattr(self, n, testo(x))


def vetro(px, t: Tema):
    """Mescola lo sfondo (righe × colonne × 3, 0-255) al colore dei riquadri, senza mai rendere il testo poco leggibile."""
    import numpy as np
    k = min(0.85, max(0, t.colori.trasparenza))
    lin = np.array([lineare(i / 255) for i in range(256)])
    pan = t.grezzi["pan"]
    p = np.array(pan) * 255
    testi, base = [luminanza(t.grezzi[n]) for n in ("ink", "dim", "accT")], luminanza(pan)
    limite = min(base, (max(testi) + 0.05) * 4.6 - 0.05) if t.chiaro else max(base, (min(testi) + 0.05) / 4.6 - 0.05)
    x = px.reshape(-1, 3).astype(np.float64)
    if not t.chiaro:   # l'arancio scurito diventerebbe marrone: meglio il rosso della brace
        m = (x[:, 0] > x[:, 1]) & (x[:, 1] > x[:, 2])
        x[m, 1] -= (x[m, 1] - x[m, 2]) * 0.55
    d = (x - p) * k

    def lum(y):
        i = np.clip(y + 0.5, 0, 255).astype(np.uint8)
        return 0.2126 * lin[i[:, 0]] + 0.7152 * lin[i[:, 1]] + 0.0722 * lin[i[:, 2]]
    v, s, spazio = lum(p + d), np.ones(len(d)), abs(limite - base)
    m = v < base if t.chiaro else v > base
    if spazio < 0.0005:
        s[m] = 0
    elif m.any():
        meta, dm = spazio * (1 - np.exp(-np.abs(v[m] - base) / spazio)), d[m]
        giu, su = np.zeros(len(dm)), np.ones(len(dm))
        for _ in range(8):
            n = (giu + su) / 2
            oltre = np.abs(lum(p + dm * n[:, None]) - base) > meta
            su, giu = np.where(oltre, n, su), np.where(oltre, giu, n)
        s[m] = giu
    return np.clip(p + d * s[:, None] + 0.5, 0, 255).astype(np.uint8).reshape(px.shape)
