# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Le regolazioni di una foto. Si parte sempre dall'originale, che non viene mai toccato; qui niente finestre, solo calcoli.

Le immagini sono tabelle di punti (righe, colonne, 3 o 4 colori) da 8 o 16 bit."""
import math
import os
from dataclasses import asdict, dataclass, replace
from typing import Optional

import numpy as np
from PIL import Image, ImageFilter
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QColorSpace, QFont, QFontMetricsF, QImage, QPainter, QTransform

from . import immagini

INTERO = (0.0, 0.0, 1.0, 1.0)
COLORI = ("luce", "contrasto", "ombre", "luci", "calore", "saturazione", "nitidezza")


def numero(x, a, b, normale):
    return min(b, max(a, float(x))) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else normale


@dataclass(frozen=True)
class Tocco:
    """Una correzione locale. Le posizioni sono in frazioni della foto intera e diritta: restano giuste anche se poi si gira o si ritaglia."""
    tipo: str            # «timbro» oppure «occhio»
    punti: tuple
    raggio: float        # in frazioni del lato lungo
    scarto: tuple = (0.0, 0.0)   # da dove copia il timbro, rispetto a dove dipinge
    adatta: bool = False         # avvicina la tinta di ciò che copia a quella che c'è intorno


@dataclass(frozen=True)
class Filigrana:
    testo: str = ""
    logo: str = ""
    usa_logo: bool = False
    posto: int = 8       # da 0 (alto a sinistra) a 8 (basso a destra), per righe; 9 = ripetuta su tutta la foto
    grandezza: float = 0.25
    forza: float = 0.7
    scura: bool = False

    @staticmethod
    def da(d):
        b = Filigrana()
        if not isinstance(d, dict):
            return b
        s = lambda k: d[k] if isinstance(d.get(k), str) else ""
        return Filigrana(s("testo"), s("logo"), d.get("usa_logo") is True, d["posto"] if d.get("posto") in range(10) else 8, numero(d.get("grandezza"), 0.05, 1, 0.25), numero(d.get("forza"), 0.05, 1, 0.7), d.get("scura") is True)

    def dizionario(self):
        return asdict(self)

    @property
    def vuota(self):
        return not (self.logo if self.usa_logo else self.testo.strip())

    @property
    def pronta(self):
        """Falso se il logo scelto non c'è più."""
        return self.vuota or not self.usa_logo or not _logo(self.logo).isNull()


@dataclass(frozen=True)
class Ritocco:
    # Forma. Ordine: quarti di giro, specchio, raddrizzamento, ritaglio.
    quarti: int = 0
    specchio: bool = False
    angolo: float = 0.0
    taglio: tuple = INTERO     # x, y, larghezza, altezza in frazioni
    rapporto: float = 0.0      # larghezza / altezza; 0 = libero
    # Colori, da -1 a 1 (nitidezza da 0 a 1)
    luce: float = 0.0
    contrasto: float = 0.0
    ombre: float = 0.0
    luci: float = 0.0
    calore: float = 0.0
    saturazione: float = 0.0
    nitidezza: float = 0.0
    tocchi: tuple = ()
    firma: Optional[Filigrana] = None

    def con(self, **k):
        return replace(self, **k)

    @property
    def solo_colori(self):
        return Ritocco(**{k: getattr(self, k) for k in COLORI})

    @property
    def ha_toni(self):
        return any(getattr(self, k) for k in COLORI[:-1])

    @property
    def neutro(self):
        """L'immagine resta uguale? (Il solo rapporto scelto non cambia nulla.)"""
        return self.con(rapporto=0.0, firma=None if self.firma and self.firma.vuota else self.firma) == Ritocco()

    def ruota(self, orario):
        x, y, w, h = self.taglio
        return self.con(quarti=(self.quarti + (1 if orario != self.specchio else 3)) % 4, taglio=(1 - y - h, x, h, w) if orario else (y, 1 - x - w, h, w), rapporto=1 / self.rapporto if self.rapporto else 0.0)

    def rifletti(self):
        x, y, w, h = self.taglio
        return self.con(specchio=not self.specchio, angolo=-self.angolo, taglio=(1 - x - w, y, w, h))


# --- Il riquadro di ritaglio: calcoli puri

MINIMO = 0.03


def muovi(r, lato, p, k):
    """`k` è larghezza/altezza in frazioni dell'immagine, 0 = libero. `lato` è la maniglia: (-1, -1) è l'angolo in alto a sinistra."""
    x, y, w, h = r
    px, py = (min(1, max(0, q)) for q in p)
    if k <= 0:
        l, d, s, g = x, x + w, y, y + h
        if lato[0] < 0:
            l = min(px, d - MINIMO)
        elif lato[0] > 0:
            d = max(px, l + MINIMO)
        if lato[1] < 0:
            s = min(py, g - MINIMO)
        elif lato[1] > 0:
            g = max(py, s + MINIMO)
        l, s = max(0, l), max(0, s)
        return l, s, min(1, d) - l, min(1, g) - s
    ax = x + w if lato[0] < 0 else x if lato[0] > 0 else x + w / 2
    ay = y + h if lato[1] < 0 else y if lato[1] > 0 else y + h / 2
    sx = ax if lato[0] < 0 else 1 - ax if lato[0] > 0 else 2 * min(ax, 1 - ax)
    sy = ay if lato[1] < 0 else 1 - ay if lato[1] > 0 else 2 * min(ay, 1 - ay)
    n = max(abs(px - ax) if lato[0] else 0, abs(py - ay) * k if lato[1] else 0)
    n = min(max(n, MINIMO, MINIMO * k), sx, sy * k)
    a = n / k
    return (ax - n if lato[0] < 0 else ax if lato[0] > 0 else ax - n / 2), (ay - a if lato[1] < 0 else ay if lato[1] > 0 else ay - a / 2), n, a


def sposta(r, dx, dy):
    return min(1 - r[2], max(0, r[0] + dx)), min(1 - r[3], max(0, r[1] + dy)), r[2], r[3]


def centrato(k):
    """Il riquadro più grande possibile, al centro."""
    if k <= 0:
        return INTERO
    w, h = min(1, k), min(1, 1 / k)
    return (1 - w) / 2, (1 - h) / 2, w, h


# --- Dai file ai punti e ritorno

class Illeggibile(Exception):
    pass


def apri(percorso, lato=0):
    """I punti della foto diritta, nei suoi colori originali, e il profilo dei colori (nullo se è quello normale)."""
    from PyQt6.QtCore import QSize
    r = immagini._lettore(percorso)
    r.setAutoTransform(True)
    m = r.size()
    if lato and m.isValid() and max(m.width(), m.height()) > lato:
        r.setScaledSize(m.scaled(lato, lato, Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1)))
    i = r.read()
    if i.isNull():
        i = immagini._con_gdk(percorso)
    if i.isNull():
        raise Illeggibile(percorso)
    if lato and max(i.width(), i.height()) > lato:
        i = i.scaled(lato, lato, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    c, icc = i.colorSpace(), None
    if c.isValid() and c != QColorSpace(QColorSpace.NamedColorSpace.SRgb):
        icc = bytes(c.iccProfile())
        if icc[16:20] != b"RGB ":   # grigi o quadricromia: si passa ai colori normali
            i.convertToColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
            icc = None
    return punti(i), icc or None


def punti(i):
    """Dall'immagine di Qt alla tabella."""
    F, fine, alfa = QImage.Format, i.depth() >= 48 or i.format() == QImage.Format.Format_Grayscale16, i.hasAlphaChannel()
    i = i.convertToFormat((F.Format_RGBA64 if alfa else F.Format_RGBX64) if fine else F.Format_RGBA8888 if alfa else F.Format_RGB888)
    if i.isNull():
        raise MemoryError
    b = i.constBits()
    b.setsize(i.sizeInBytes())
    n = 4 if fine or alfa else 3
    a = np.frombuffer(b, np.uint16 if fine else np.uint8).reshape(i.height(), -1)[:, :i.width() * n].reshape(i.height(), i.width(), n)
    return np.array(a if alfa else a[..., :3])


def immagine(a, icc=None, schermo=False):
    """Dalla tabella all'immagine di Qt; con `schermo` i colori diventano quelli normali."""
    F, (h, w, n) = QImage.Format, a.shape
    if a.dtype == np.uint16:
        if n == 3:
            a = np.concatenate([a, np.full((h, w, 1), 65535, np.uint16)], 2)
        q = QImage(a.tobytes(), w, h, w * 8, F.Format_RGBA64 if n == 4 else F.Format_RGBX64).copy()
    else:
        q = QImage(np.ascontiguousarray(a).tobytes(), w, h, w * n, F.Format_RGBA8888 if n == 4 else F.Format_RGB888).copy()
    if icc:
        q.setColorSpace(QColorSpace.fromIccProfile(icc))
        if schermo:
            q.convertToColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
    return q


def _con_pillow(a, f):
    """Applica `f`, che lavora con un'immagine di Pillow. A 16 bit Pillow sa fare solo un colore per volta."""
    if a.dtype == np.uint8:
        return np.array(f(Image.fromarray(a)))
    v = [np.asarray(f(Image.fromarray(a[..., c].astype(np.float32)))) for c in range(a.shape[2])]
    return np.clip(np.stack(v, 2) + 0.5, 0, 65535).astype(np.uint16)


def riduci(a, lato):
    h, w = a.shape[:2]
    if not lato or max(w, h) <= lato:
        return a
    k = lato / max(w, h)
    return _con_pillow(a, lambda i: i.resize((max(1, round(w * k)), max(1, round(h * k))), Image.Resampling.LANCZOS))


# --- Forma

def _raddrizza(W, H, angolo):
    """Quanto resta dopo aver raddrizzato, senza angoli vuoti."""
    a = math.radians(angolo)
    c, s = abs(math.cos(a)), abs(math.sin(a))
    k = min(W / (W * c + H * s), H / (W * s + H * c))
    return max(1, int(W * k)), max(1, int(H * k))


def _bordi(t, W, H):
    x0, y0 = min(W - 1, round(t[0] * W)), min(H - 1, round(t[1] * H))
    return x0, y0, max(x0 + 1, min(W, round((t[0] + t[2]) * W))), max(y0 + 1, min(H, round((t[1] + t[3]) * H)))


def mappa(r, W, H, ritaglia=True):
    """Come si passa da un punto della foto intera e diritta a uno dell'immagine finita. Gli stessi passi di `forma`. Restituisce (matrice 3×3, misura)."""
    M = np.eye(3)
    for _ in range(r.quarti % 4):
        M = np.array([[0, -1, H], [1, 0, 0], [0, 0, 1]], float) @ M
        W, H = H, W
    if r.specchio:
        M = np.array([[-1, 0, W], [0, 1, 0], [0, 0, 1]], float) @ M
    if r.angolo:
        a = math.radians(r.angolo)
        c, s = math.cos(a), math.sin(a)
        w, h = _raddrizza(W, H, r.angolo)
        M = np.array([[c, -s, W / 2 - c * W / 2 + s * H / 2 - (W - w) // 2], [s, c, H / 2 - s * W / 2 - c * H / 2 - (H - h) // 2], [0, 0, 1]]) @ M
        W, H = w, h
    if ritaglia and r.taglio != INTERO:
        x0, y0, x1, y1 = _bordi(r.taglio, W, H)
        M = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], float) @ M
        W, H = x1 - x0, y1 - y0
    return M, (W, H)


def forma(a, r, ritaglia=True):
    a = np.rot90(a, -(r.quarti % 4))
    if r.specchio:
        a = a[:, ::-1]
    if r.angolo:
        H, W = a.shape[:2]
        M, (w, h) = mappa(Ritocco(angolo=r.angolo), W, H)
        d = tuple(np.linalg.inv(M)[:2].ravel())
        # Un punto di cornice ripetuto, così il bordo non si sporca di nero.
        b = np.pad(np.ascontiguousarray(a), ((2, 2), (2, 2), (0, 0)), "edge")
        d = (d[0], d[1], d[2] + 2, d[3], d[4], d[5] + 2)
        a = _con_pillow(b, lambda i: i.transform((w, h), Image.Transform.AFFINE, d, Image.Resampling.BICUBIC))
    if ritaglia and r.taglio != INTERO:
        x0, y0, x1, y1 = _bordi(r.taglio, a.shape[1], a.shape[0])
        a = a[y0:y1, x0:x1]
    return np.ascontiguousarray(a)


# --- Colore

PESI = np.array([0.2126, 0.7152, 0.0722], np.float32)


def _lineare(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def _gamma(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 0) ** (1 / 2.4) - 0.055)


def colore(r, v):
    """I colori (valori da 0 a 1, come sullo schermo) dopo le regolazioni."""
    v = np.asarray(v, np.float32)
    if r.calore:
        l = _lineare(v)
        prima = l @ PESI
        l = l * np.array([1 + 0.3 * r.calore, 1, 1 - 0.3 * r.calore], np.float32)
        dopo = l @ PESI
        l *= np.where(dopo > 0, prima / np.maximum(dopo, 1e-9), 1)[..., None]
        v = np.clip(_gamma(l), 0, 1)
    e = 2 ** (abs(r.luce) * 1.2)
    if r.luce:
        v = 1 - (1 - v) ** e if r.luce > 0 else v ** e
    if r.ombre or r.luci:
        v = v + r.ombre * 0.9 * v * (1 - v) ** 3 + r.luci * 0.9 * v ** 3 * (1 - v)
    if r.contrasto:
        v = v + r.contrasto * (v * v * (3 - 2 * v) - v if r.contrasto > 0 else 0.6 * (v - 0.5))
    if r.saturazione:
        g = (v @ PESI)[..., None]
        v = g + (v - g) * (1 + r.saturazione)
    return np.clip(v, 0, 1)


PASSI = 48


def tinte(a, r):
    if r.ha_toni:
        if a.dtype == np.uint8:
            q = np.linspace(0, 1, PASSI, dtype=np.float32)
            z, y, x = np.meshgrid(q, q, q, indexing="ij")   # il rosso cambia per primo
            f = ImageFilter.Color3DLUT(PASSI, colore(r, np.stack([x, y, z], -1)).ravel())
            a = np.array(Image.fromarray(a).filter(f))
        else:
            a = a.copy()
            for y in range(0, a.shape[0], 256):
                s = a[y:y + 256, :, :3]
                s[:] = colore(r, s / np.float32(65535)) * 65535 + 0.5
    return a


def nitida(a, quanto, scala):
    if quanto <= 0:
        return a
    raggio, k = max(0.3, 1.6 * scala), quanto * 1.2
    fine = a.dtype == np.uint16
    b = (a[..., :3] >> 8).astype(np.uint8) if fine else a[..., :3]
    i = Image.fromarray(np.ascontiguousarray(b))
    if not fine:
        b = np.asarray(i.filter(ImageFilter.UnsharpMask(raggio, round(k * 100), 0)))
        return b if a.shape[2] == 3 else np.concatenate([b, a[..., 3:]], 2)
    d = (b.astype(np.int32) - np.asarray(i.filter(ImageFilter.GaussianBlur(raggio)))) * 257 * k
    a = a.copy()
    a[..., :3] = np.clip(a[..., :3] + d, 0, 65535)
    return a


def automatico(r, a):
    """Propone luce e contrasto guardando come sono distribuiti i toni."""
    b = (a[..., :3] >> 8).astype(np.uint8) if a.dtype == np.uint16 else a[..., :3]
    o = np.sort(np.asarray(Image.fromarray(np.ascontiguousarray(b)).convert("L").resize((96, 96), Image.Resampling.BOX)).ravel()) / 255
    n = len(o)
    basso, alto, m = o[n // 50], o[n * 49 // 50], min(0.97, max(0.03, o[n // 2]))
    t = m + 0.5 * (0.46 - m)
    l = math.log2(math.log(1 - t) / math.log(1 - m)) / 1.2 if t >= m else -math.log2(math.log(t) / math.log(m)) / 1.2
    return r.con(luce=round(min(0.5, max(-0.5, l)), 2) + 0.0, contrasto=round(float(min(0.4, max(0, (0.9 - (alto - basso)) * 0.7))), 2))


def applica(a, r, scala=1.0, ritaglia=True):
    """Tutto insieme, sull'immagine intera. `scala` è quanto è più piccola dell'originale: serve alla nitidezza."""
    from . import tocchi
    a = forma(tocchi.applica(r.tocchi, a), r, ritaglia)
    return rifinisci(a, r, scala, ritaglia)


def rifinisci(a, r, scala=1.0, ritaglia=True):
    a = nitida(tinte(a, r), r.nitidezza, scala)
    return firma(a, r.firma) if ritaglia and r.firma and not r.firma.vuota else a


# --- Filigrana

_memoria = {}


def _logo(p):
    try:
        s = os.stat(p)
    except OSError:
        return QImage()
    k = (p, s.st_size, s.st_mtime_ns)
    if k not in _memoria:
        _memoria.clear()
        _memoria[k] = immagini.leggi(p, 2000)[0]
    return _memoria[k]


def _premoltiplicata(i):
    i = i.convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
    b = i.constBits()
    b.setsize(i.sizeInBytes())
    return np.frombuffer(b, np.uint8).reshape(i.height(), i.width(), 4).copy()


def _trasparente(w, h):
    i = QImage(w, h, QImage.Format.Format_RGBA8888_Premultiplied)
    i.fill(Qt.GlobalColor.transparent)
    return i


def _disegno(f, W, H):
    """Il disegno, già della misura giusta per una foto W × H. Nullo se non si può fare."""
    corto, tetto = min(W, H), W * (0.5 if f.posto == 9 else 0.94)
    if f.usa_logo:
        i = _logo(f.logo)
        if i.isNull():
            return None
        k = min(corto * f.grandezza / max(i.width(), i.height()), tetto / i.width())
        return i.scaled(max(1, round(i.width() * k)), max(1, round(i.height() * k)), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    s, n, largo = f.testo.strip(), max(4.0, corto * f.grandezza * 0.25), 1e6
    A = Qt.AlignmentFlag
    come = (A.AlignLeft, A.AlignHCenter, A.AlignRight)[1 if f.posto == 9 else f.posto % 3] | A.AlignTop
    come = int(come.value) | int(Qt.TextFlag.TextWrapAnywhere.value if len(max(s.split(), key=len)) > 40 else Qt.TextFlag.TextWordWrap.value)

    def carattere(n):
        q = QFont()
        q.setWeight(QFont.Weight.DemiBold)
        q.setPixelSize(max(1, round(n)))
        return q

    def misura(n):
        m = QFontMetricsF(carattere(n)).boundingRect(QRectF(0, 0, largo, 1e6), come, s)
        return m.width(), m.height()
    w, h = misura(n)
    if w > tetto:   # troppo lungo: prima si rimpicciolisce, poi va a capo, e in ultimo si rimpicciolisce finché ci sta
        n, largo = max(n * tetto / w, min(n, corto * 0.03)), tetto
        w, h = misura(n)
        while (h > H * 0.9 or w > tetto + 1) and n > 1:
            n *= 0.92
            w, h = misura(n)
    b = math.ceil(n * 0.35)
    i = _trasparente(math.ceil(w) + 2 * b, math.ceil(h) + 2 * b)
    if i.isNull():
        return None
    p = QPainter(i)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.setFont(carattere(n))
    p.setPen(QColor("black" if f.scura else "white"))
    p.drawText(QRectF(b, b, math.ceil(w) + 1, math.ceil(h) + 1), come, s)
    p.end()
    # L'ombra intorno al testo, così si legge su ogni sfondo.
    t = _premoltiplicata(i).astype(np.float32) / 255
    o = np.asarray(Image.fromarray((t[..., 3] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(n * 0.08)), np.float32) / 255 * 0.55
    o = (o * (1 - t[..., 3]))[..., None]
    q = (t + o * np.array([1, 1, 1, 1] if f.scura else [0, 0, 0, 1], np.float32)) * 255 + 0.5
    return QImage(np.clip(q, 0, 255).astype(np.uint8).tobytes(), i.width(), i.height(), i.width() * 4, QImage.Format.Format_RGBA8888_Premultiplied).copy()


def firma(a, f):
    H, W = a.shape[:2]
    d = _disegno(f, W, H)
    if d is None:
        return a
    w, h, m = d.width(), d.height(), min(W, H) * 0.025
    if f.posto == 9:
        passo = _trasparente(math.ceil(w * 1.35), math.ceil(h * 1.35 + w * 0.25))
        p = QPainter(passo)
        p.drawImage(QPointF(0, 0), d)
        p.end()
        t, d = QBrush(passo), _trasparente(W, H)
        t.setTransform(QTransform().rotate(-180 / 7))
        p = QPainter(d)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(QRectF(0, 0, W, H), t)
        p.end()
        x = y = 0
    else:
        x, y = round((m, (W - w) / 2, W - w - m)[f.posto % 3]), round((m, (H - h) / 2, H - h - m)[f.posto // 3])
    o = _premoltiplicata(d)
    sx, sy = max(0, -x), max(0, -y)
    o = o[sy:sy + H - max(0, y), sx:sx + W - max(0, x)]
    x, y = max(0, x), max(0, y)
    a, pieno = a.copy(), 65535 if a.dtype == np.uint16 else 255
    k = np.float32(min(1, max(0, f.forza)) / 255)
    for r in range(0, o.shape[0], 256):
        s = o[r:r + 256].astype(np.float32) * k
        v = a[y + r:y + r + s.shape[0], x:x + s.shape[1]]
        sa = s[..., 3:]
        if a.shape[2] == 3:
            v[:] = np.clip(v * (1 - sa) + s[..., :3] * pieno + 0.5, 0, pieno)
        else:
            A = v[..., 3:] / np.float32(pieno)
            tot = sa + A * (1 - sa)
            v[..., :3] = np.clip((v[..., :3] * A * (1 - sa) + s[..., :3] * pieno) / np.maximum(tot, 1e-6) + 0.5, 0, pieno)
            v[..., 3:] = np.clip(tot * pieno + 0.5, 0, pieno)
    return a
