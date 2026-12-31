"""Lettura delle immagini, sempre fuori dal filo principale. Niente viene scritto su disco: le miniature stanno solo in memoria."""
from collections import OrderedDict

from PyQt6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColorSpace, QImage, QImageReader, QPixmap

QImageReader.setAllocationLimit(2048)
ESCLUSI = {"svg", "svgz", "pdf"}   # non sono fotografie


def estensioni():
    return {bytes(f).decode().lower() for f in QImageReader.supportedImageFormats()} - ESCLUSI


def leggi(percorso, lato=0):
    """L'immagine diritta, nei colori dello schermo. Con `lato` si riduce già in lettura. Restituisce anche la misura vera."""
    r = QImageReader(percorso)
    r.setDecideFormatFromContent(True)
    r.setAutoTransform(True)
    m = r.size()
    if lato and m.isValid() and max(m.width(), m.height()) > lato:
        r.setScaledSize(m.scaled(lato, lato, Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1)))
    i = r.read()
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


class _Ponte(QObject):
    """Riporta i risultati sul filo principale. Vive quanto il programma, così nessuna risposta si perde."""
    fatto = pyqtSignal(object, object, object)

    def __init__(self):
        super().__init__()
        self.fatto.connect(self.consegna)

    @pyqtSlot(object, object, object)
    def consegna(self, poi, r, e):
        poi(r, e)


_ponte = None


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
    QThreadPool.globalInstance().start(Lavoro(f, poi))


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
