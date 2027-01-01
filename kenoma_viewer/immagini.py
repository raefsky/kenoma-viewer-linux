# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lettura delle immagini, sempre fuori dal filo principale. Niente viene scritto su disco: le miniature stanno solo in memoria."""
import os
from collections import OrderedDict
from functools import lru_cache

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QRunnable, QSize, Qt, QThreadPool, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColorSpace, QImage, QImageIOHandler, QImageReader, QPainter, QPixmap

from . import sorgente

QImageReader.setAllocationLimit(2048)
ESCLUSI = {"svg", "svgz", "pdf"}   # non sono fotografie


def estensioni():
    return ({bytes(f).decode().lower() for f in QImageReader.supportedImageFormats()} | set(_altri())) - ESCLUSI


@lru_cache(maxsize=1)
def _altri():
    """HEIC e AVIF, dove Qt non li legge ancora, passano dalla libreria usata da XFCE e GNOME."""
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        return tuple(e for f in GdkPixbuf.Pixbuf.get_formats() for e in f.get_extensions() if e in ("heic", "heif", "avif"))
    except (ImportError, ValueError):
        return ()


def _con_gdk(percorso):
    if os.path.splitext(percorso)[1][1:].lower() not in _altri():
        return QImage()
    from gi.repository import GdkPixbuf, GLib
    try:
        if sorgente.in_cassa(percorso):
            c = GdkPixbuf.PixbufLoader()
            try:
                c.write(sorgente.dati(percorso))
            finally:
                c.close()
            p = c.get_pixbuf()
            if p is None:
                return QImage()
        else:
            p = GdkPixbuf.Pixbuf.new_from_file(percorso)
    except (GLib.Error, OSError):
        return QImage()
    b = p.get_pixels()
    return QImage(b, p.get_width(), p.get_height(), p.get_rowstride(), QImage.Format.Format_RGBA8888 if p.get_has_alpha() else QImage.Format.Format_RGB888).copy()


def _lettore(percorso):
    """Il lettore di Qt, dal disco oppure dalla memoria per le foto della cassaforte."""
    if sorgente.in_cassa(percorso):
        r = QImageReader()
        try:
            r.byte = QByteArray(sorgente.dati(percorso))
        except OSError:
            r.byte = QByteArray()
        r.nastro = QBuffer(r.byte)
        r.nastro.open(QIODevice.OpenModeFlag.ReadOnly)
        r.setDevice(r.nastro)
    else:
        r = QImageReader(percorso)
    r.setDecideFormatFromContent(True)
    return r


def leggi(percorso, lato=0):
    """L'immagine diritta, nei colori dello schermo. Con `lato` si riduce già in lettura. Restituisce anche la misura vera."""
    r = _lettore(percorso)
    r.setAutoTransform(True)
    m = r.size()
    if lato and m.isValid() and max(m.width(), m.height()) > lato:
        r.setScaledSize(m.scaled(lato, lato, Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1)))
    i = r.read()
    if i.isNull():
        i = _con_gdk(percorso)
        m = i.size()
    if i.isNull():
        return i, QSize()
    if not m.isValid():
        m = i.size()
    elif (i.width() > i.height()) != (m.width() > m.height()) and m.width() != m.height():
        m = m.transposed()
    if lato and max(i.width(), i.height()) > lato:
        i = i.scaled(lato, lato, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    c = i.colorSpace()
    if c.isValid() and c != QColorSpace(QColorSpace.NamedColorSpace.SRgb):
        i.convertToColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
    # Un solo formato, veloce da disegnare.
    return i.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied if i.hasAlphaChannel() else QImage.Format.Format_RGB32), m


def misura(percorso):
    """Solo la misura, senza leggere tutta la foto."""
    r = _lettore(percorso)
    m = r.size()
    if not m.isValid():
        m = leggi(percorso, 64)[1]
    elif r.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        m = m.transposed()
    return (m.width(), m.height()) if m.isValid() and m.height() > 0 else None


def copia_pulita(origine, destinazione):
    """Ridisegna i soli punti dell'immagine in un file nuovo: luogo, data, fotocamera e prompt non passano."""
    import tempfile
    i, _ = leggi(origine)
    if i.isNull() or os.path.exists(destinazione) and not sorgente.in_cassa(origine) and os.path.samefile(origine, destinazione):
        return False
    jpg = os.path.splitext(destinazione)[1].lower() in (".jpg", ".jpeg")
    n = QImage(i.size(), QImage.Format.Format_RGB32 if jpg or not i.hasAlphaChannel() else QImage.Format.Format_ARGB32_Premultiplied)
    n.fill(Qt.GlobalColor.white if jpg else Qt.GlobalColor.transparent)
    p = QPainter(n)
    p.drawImage(0, 0, i)
    p.end()
    b = QByteArray()
    q = QBuffer(b)
    q.open(QIODevice.OpenModeFlag.WriteOnly)
    if not n.save(q, "JPEG" if jpg else "PNG", 95 if jpg else -1):
        return False
    fd, t = tempfile.mkstemp(dir=os.path.dirname(destinazione), prefix=".kenoma-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(bytes(b))
        os.chmod(t, 0o644)
        os.replace(t, destinazione)
    except OSError:
        os.unlink(t)
        return False
    return True


class _Ponte(QObject):
    """Riporta i risultati sul filo principale. Vive quanto il programma, così nessuna risposta si perde."""
    fatto = pyqtSignal(object, object, object)

    def __init__(self):
        super().__init__()
        self.fatto.connect(self.consegna)

    @pyqtSlot(object, object, object)
    def consegna(self, poi, r, e):
        poi(r, e)


_ponte = _coda = None


class Lavoro(QRunnable):
    def __init__(self, f, poi):
        global _ponte
        super().__init__()
        _ponte = _ponte or _Ponte()
        self.f, self.poi = f, poi

    def run(self):
        try:
            r, e = self.f(), None
        except Exception as x:
            r, e = None, x
        try:
            _ponte.fatto.emit(self.poi, r, e)
        except RuntimeError:   # il programma si sta chiudendo
            pass


def fuori(f, poi):
    """Esegue `f` fuori dal filo principale e consegna (risultato, errore) a `poi`."""
    global _coda
    if _coda is None:
        # Mai la coda comune di Qt: per disegnare la usa anche la finestra, e con Python le due attese si bloccherebbero a vicenda.
        _coda = QThreadPool()
        _coda.setMaxThreadCount(3)
    _coda.start(Lavoro(f, poi))


class Lettore(QObject):
    """Miniature: le ultime chieste sono le prime a essere lette, e quelle non più in vista si saltano."""
    pronta = pyqtSignal(str)

    def __init__(self, padre=None):
        super().__init__(padre)
        self.coda = QThreadPool(self)
        self.coda.setMaxThreadCount(max(2, min(6, QThreadPool.globalInstance().maxThreadCount())))
        self.mini, self.misure, self.attese, self.rotte = OrderedDict(), {}, {}, set()
        self.giro, self.n, self.peso = 0, 0, 0

    def svuota(self):
        self.giro += 1
        self.coda.clear()
        self.attese.clear()
        self.rotte.clear()

    def dimentica(self):
        """Toglie dalla memoria ogni foto già letta."""
        self.svuota()
        self.mini.clear()
        self.misure.clear()
        self.peso = 0

    def miniatura(self, f, lato):
        k = (f.percorso, f.data, f.peso, lato)
        if k in self.mini:
            self.mini.move_to_end(k)
            return self.mini[k]
        if k in self.attese or k[:3] in self.rotte:
            return None
        self.n += 1
        g, n = self.giro, self.n
        self.attese[k] = n

        def lavora():
            if g != self.giro or self.n - n > 400:
                return None
            return leggi(f.percorso, lato)

        def poi(r, e):
            if g != self.giro:
                return
            self.attese.pop(k, None)
            if r is None:
                if e is None:
                    self.pronta.emit(f.percorso)
                return
            i, m = r
            if i.isNull():
                if not sorgente.esiste(f.percorso):
                    return   # spostata, non rotta: se torna si rilegge
                self.rotte.add(k[:3])
            else:
                self.misure[k[:3]] = (m.width(), m.height())
                self.mini[k] = QPixmap.fromImage(i)
                self.peso += i.sizeInBytes()
                while self.peso > 350_000_000 and len(self.mini) > 1:
                    v = self.mini.popitem(last=False)[1]
                    self.peso -= v.width() * v.height() * 4
            self.pronta.emit(f.percorso)
        w = Lavoro(lavora, poi)
        self.coda.start(w, n)
        return None

    def misura(self, f):
        return self.misure.get((f.percorso, f.data, f.peso))

    def rotta(self, f):
        return (f.percorso, f.data, f.peso) in self.rotte
