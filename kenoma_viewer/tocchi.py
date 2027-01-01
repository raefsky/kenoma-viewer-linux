# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Timbro e occhi rossi."""
import math
from dataclasses import replace

import numpy as np
from PIL import Image

from .ritocco import Tocco


def applica(v, a):
    """Una nuova immagine con le correzioni; quella data non cambia."""
    if not v:
        return a
    a = a.copy()
    for t in v:
        if t.punti:
            _occhio(a, t) if t.tipo == "occhio" else _timbro(a, t)
    return a


def _liscio(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _maschera(a, t):
    """Quanto conta ogni punto: pieno al centro del tratto, sfumato al bordo. Nullo se il tratto è fuori dalla foto."""
    H, W = a.shape[:2]
    r = max(1.0, t.raggio * max(W, H))
    q = [(x * W - 0.5, y * H - 0.5) for x, y in t.punti]
    X, Y = [p[0] for p in q], [p[1] for p in q]
    x0, x1, y0, y1 = max(0, math.floor(min(X) - r)), min(W - 1, math.ceil(max(X) + r)), max(0, math.floor(min(Y) - r)), min(H - 1, math.ceil(max(Y) + r))
    if x0 > x1 or y0 > y1:
        return None
    m = np.zeros((y1 - y0 + 1, x1 - x0 + 1), np.float32)
    for i in range(max(1, len(q) - 1)):
        (ax, ay), (bx, by) = q[i], q[min(i + 1, len(q) - 1)]
        dx, dy = bx - ax, by - ay
        l = dx * dx + dy * dy
        sx, dd = max(x0, int(min(ax, bx) - r)), min(x1, int(max(ax, bx) + r) + 1)
        sy, gg = max(y0, int(min(ay, by) - r)), min(y1, int(max(ay, by) + r) + 1)
        if sx > dd or sy > gg:
            continue
        uy, ux = np.ogrid[sy:gg + 1, sx:dd + 1]
        ux, uy = ux - ax, uy - ay
        k = np.clip((ux * dx + uy * dy) / l, 0, 1) if l > 0 else 0
        d = np.hypot(ux - k * dx, uy - k * dy)
        f = np.where(d < r, 1 - _liscio((0.88 if t.tipo == "occhio" else 0.6) * r, r, d), 0)
        z = m[sy - y0:gg - y0 + 1, sx - x0:dd - x0 + 1]
        np.maximum(z, f, out=z, casting="same_kind")
    return m, x0, y0, r, q


def _timbro(a, t):
    H, W = a.shape[:2]
    ox, oy, k = round(t.scarto[0] * W), round(t.scarto[1] * H), _maschera(a, t)
    if k is None or not (ox or oy):
        return
    m, x0, y0, _, _ = k
    h, w = m.shape
    M = np.float32(65535 if a.dtype == np.uint16 else 255)
    # Si legge tutto prima di scrivere: il tratto non copia mai sé stesso.
    ys, xs = np.arange(h) + y0 + oy, np.arange(w) + x0 + ox
    dentro = ((ys >= 0) & (ys < H))[:, None] & ((xs >= 0) & (xs < W))
    m = np.where(dentro, m, 0)
    s = a[np.clip(ys, 0, H - 1)[:, None], np.clip(xs, 0, W - 1)[None]].astype(np.float32)
    v = a[y0:y0 + h, x0:x0 + w]
    c = np.zeros(3, np.float32)
    if t.adatta:
        orlo = (m > 0) & (m <= 0.35)
        if orlo.any():   # il valore centrale, non la media: un bordo netto lì accanto non deve sporcare la tinta
            c = np.median(v[orlo][:, :3].astype(np.float32) - s[orlo][:, :3], 0)
    f = m[..., None]
    n = v + (np.clip(s[..., :3] + c, 0, M) - v[..., :3]) * f if a.shape[2] == 3 else np.concatenate([v[..., :3] + (np.clip(s[..., :3] + c, 0, M) - v[..., :3]) * f, v[..., 3:] + (s[..., 3:] - v[..., 3:]) * f], 2)
    v[m > 0] = np.clip(n + 0.5, 0, M)[m > 0]


def _intorno(m):
    """La macchia allargata di un punto nei quattro versi."""
    r = m.copy()
    r[1:] |= m[:-1]
    r[:-1] |= m[1:]
    r[:, 1:] |= m[:, :-1]
    r[:, :-1] |= m[:, 1:]
    return r


def _pupilla(a, t):
    """La macchia rossa al centro del cerchio, oppure nullo: un occhio marrone sano non si tocca."""
    k = _maschera(a, t)
    if k is None:
        return None
    m, x0, y0, r, q = k
    h, w = m.shape
    v = a[y0:y0 + h, x0:x0 + w, :3].astype(np.float64) / (65535 if a.dtype == np.uint16 else 255)
    R, alto = v[..., 0], v[..., 1:].max(2)
    rosso = np.where((m > 0) & (R > 0.1), np.maximum(0, R - alto) / np.maximum(R, 1e-9), 0)
    yy, xx = np.ogrid[y0:y0 + h, x0:x0 + w]
    lontano = np.hypot(xx - q[0][0], yy - q[0][1])
    vicini = (rosso > 0.3) & (lontano <= max(1.5, 0.6 * r))
    if not vicini.any():
        return None
    semi = vicini & (lontano <= lontano[vicini].min() + max(1.5, 0.1 * r))
    forza, luce = np.median(rosso[semi]), np.median(R[semi])
    if not (forza > 0.5 or forza * luce > 0.25):
        return None
    buona = (rosso > 0.6 * forza) & (R > 0.55 * luce)
    macchia = semi & buona
    while True:
        n = _intorno(macchia) & buona
        if (n == macchia).all():
            break
        macchia = n
    return (m, x0, y0, r, v, rosso, macchia) if macchia.any() else None


def _occhio(a, t):
    k = _pupilla(a, t)
    if k is None:
        return
    m, x0, y0, r, v, rosso, centro = k
    buio, tutto = v[..., 1:].mean(2), centro
    passo = 2 + int(r * 0.05)
    for _ in range(passo):
        tutto = _intorno(tutto) & ((m > 0) | tutto)
    oltre = tutto
    for _ in range(passo):
        oltre = _intorno(oltre) & ((m > 0) | oltre)
    iride = oltre & ~tutto & (buio < 0.5)   # senza riflessi né bianco dell'occhio
    poca = iride.sum() < 8
    # Una pupilla è scura, più dell'iride che ha intorno.
    meta = 0.16 if poca else min(0.16, max(0.05, 0.75 * np.median(buio[iride])))
    scala = min(1, meta / max(0.001, np.median(buio[centro])))
    normale = 0.05 if poca else min(0.45, max(0.05, np.median(rosso[iride])))
    c = np.pad(centro.astype(np.float64), 1)
    u = np.pad(np.ones_like(centro, np.float64), 1)
    somma = lambda z: sum(z[1 + dy:z.shape[0] - 1 + dy, 1 + dx:z.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    k = (m * somma(c) / somma(u))[..., None]
    n, R, tetto = v.copy(), v[..., 0], v[..., 1:].max(2) / (1 - normale)
    n[..., 0] = np.where(R > tetto, R + (tetto - R) * m, R)   # sull'orlo resta solo il rosso che ha anche l'iride
    n += ((buio * scala)[..., None] - n) * k
    M = 65535 if a.dtype == np.uint16 else 255
    a[y0:y0 + m.shape[0], x0:x0 + m.shape[1], :3][tutto] = np.clip(n[tutto] * M + 0.5, 0, M)


def ce_pupilla_rossa(a, p, raggio):
    """Se in quel punto c'è davvero un occhio rosso da correggere."""
    return _pupilla(a, Tocco("occhio", (p,), raggio)) is not None


def vicino(a, p, raggio):
    """Cerca lì vicino la zona che somiglia di più a ciò che circonda il difetto. Restituisce lo scarto, in frazioni, o nullo."""
    H, W = a.shape[:2]
    r = max(1.0, raggio * max(W, H))
    k = min(1.0, 7 / r)
    u, cx, cy, mezzo = r * k, p[0] * W, p[1] * H, 7 * r + 2
    x0, y0, x1, y1 = (math.floor(cx - mezzo), math.floor(cy - mezzo), math.ceil(cx + mezzo), math.ceil(cy + mezzo))
    q = a[max(0, y0):max(0, min(H, y1)), max(0, x0):max(0, min(W, x1))]
    if not q.size:
        return None
    q = (q >> 8).astype(np.uint8) if q.dtype == np.uint16 else q
    i = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))   # fuori dalla foto è trasparente
    i.paste(Image.fromarray(np.ascontiguousarray(q)).convert("RGBA"), (max(0, -x0), max(0, -y0)))
    if k < 1:
        i = i.resize((max(1, round(i.width * k)), max(1, round(i.height * k))), Image.Resampling.BOX)
    v = np.asarray(i).astype(np.float64)
    mx, my = (cx - x0) * k, (cy - y0) * k

    def col(x, y):
        x, y = np.floor(x).astype(int), np.floor(y).astype(int)
        si = (x >= 0) & (y >= 0) & (x < v.shape[1]) & (y < v.shape[0])
        z = v[np.clip(y, 0, v.shape[0] - 1), np.clip(x, 0, v.shape[1] - 1)]
        return z[:, :3], si & (z[:, 3] >= 250)

    def giri(n, raggi):
        g = np.arange(n) * 2 * np.pi / n
        return np.concatenate([np.cos(g) * u * z for z in raggi]), np.concatenate([np.sin(g) * u * z for z in raggi])
    # Anelli intorno al difetto, e punti dentro il cerchio da copiare.
    ax, ay = giri(24, (1.05, 1.25, 1.45))
    dx, dy = giri(12, (0.2, 0.55, 0.85))
    intorno, ce = col(mx + ax, my + ay)
    if ce.sum() <= 6:
        return None
    media, meglio = np.median(intorno[ce], 0), None
    for d in (2.1, 2.8, 3.6, 4.6):
        for n in range(16):
            sx, sy = math.cos(n * math.pi / 8) * d * u, math.sin(n * math.pi / 8) * d * u
            fx, fy = cx + sx / k, cy + sy / k
            if fx - r < 0 or fy - r < 0 or fx + r > W or fy + r > H:
                continue
            z, si = col(mx + sx + ax, my + sy + ay)
            dentro, tutti = col(mx + sx + dx, my + sy + dy)
            buoni = si & ce
            if not tutti.all() or not buoni.any():
                continue
            voto = ((z - intorno)[buoni] ** 2).sum(1).mean() + 0.7 * ((dentro - media) ** 2).sum(1).mean() + d * 2
            if meglio is None or voto < meglio[0]:
                meglio = voto, (sx / k / W, sy / k / H)
    return meglio and meglio[1]


def prosegui(t, p):
    return replace(t, punti=t.punti + (p,))
