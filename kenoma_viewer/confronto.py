# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Da due a quattro foto affiancate, con lo stesso ingrandimento e lo stesso punto."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QGridLayout, QVBoxLayout, QWidget

from . import immagini
from .pezzi import Avviso, Riquadro, Stelle, Tasto, Titolo, riga, scritta


def colonne(misure, w, h):
    """Il numero di colonne che rende le foto più grandi possibile."""
    def resa(c):
        r = (len(misure) + c - 1) // c
        return sum(min(w / c / a, h / r / b) ** 2 * a * b for a, b in misure)
    return max(range(1, len(misure) + 1), key=resa) if misure else 1


class Vista(QWidget):
    def __init__(self, c, cella):
        super().__init__(cella)
        self.c, self.cella, self.pix, self.ridotta, self.presa = c, cella, None, None, None
        self.setMinimumSize(80, 80)

    def prendi(self):
        x = self.cella.foto
        self.pix = self.ridotta = None

        def poi(r, e):
            if self.cella.foto is x and not self.c.chiuso:
                self.pix = QPixmap.fromImage(r[0]) if r and not r[0].isNull() else QPixmap()
                self.update()
        immagini.fuori(lambda: immagini.leggi(x.percorso, 8000), poi)
        self.update()

    def adatta(self):
        k = self.devicePixelRatioF()
        return min(self.width() * k / self.pix.width(), self.height() * k / self.pix.height())

    def area(self):
        z, k = self.adatta() * self.c.zoom, self.devicePixelRatioF()
        w, h = self.pix.width() * z / k, self.pix.height() * z / k
        asse = lambda q, lungo, spazio: (spazio - lungo) / 2 if lungo <= spazio else min(0, max(spazio - lungo, spazio / 2 - q * lungo))
        return QRectF(asse(self.c.centro.x(), w, self.width()), asse(self.c.centro.y(), h, self.height()), w, h)

    def buona(self):
        return self.pix is not None and not self.pix.isNull()

    def dentro(self, q):
        if not self.buona():
            return QPointF(0.5, 0.5)
        a = self.area()
        return QPointF(min(1, max(0, (q.x() - a.x()) / a.width())), min(1, max(0, (q.y() - a.y()) / a.height())))

    def paintEvent(self, e):
        p, t = QPainter(self), self.c.tema
        r = t.r * 0.7
        s = QPainterPath()
        s.addRoundedRect(QRectF(self.rect()), r, r)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.setClipPath(s)
        if self.pix is None:
            m = self.c.f.lettore.miniatura(self.cella.foto, 512)
            if m:
                q = m.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
                p.drawPixmap(QRectF((self.width() - q.width()) / 2, (self.height() - q.height()) / 2, q.width(), q.height()), m, QRectF(m.rect()))
        elif self.pix.isNull():
            p.setPen(QColor(t.dim))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Questa immagine non si può leggere.")
        else:
            a, k = self.area(), self.devicePixelRatioF()
            if self.c.zoom == 1 and self.adatta() < 1:
                w, h = max(1, round(a.width() * k)), max(1, round(a.height() * k))
                if self.ridotta is None or (self.ridotta.width(), self.ridotta.height()) != (w, h):
                    self.ridotta = self.pix.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(a, self.ridotta, QRectF(self.ridotta.rect()))
            else:
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.adatta() * self.c.zoom < 4)
                p.drawPixmap(a, self.pix, QRectF(self.pix.rect()))

    def mousePressEvent(self, e):
        self.c.accendi(self.cella)
        self.presa = e.position() if e.button() == Qt.MouseButton.LeftButton else None

    def mouseMoveEvent(self, e):
        if self.presa is not None and self.buona() and self.c.zoom > 1:
            a, d = self.area(), e.position() - self.presa
            self.presa = e.position()
            self.c.sposta(-d.x() / a.width(), -d.y() / a.height())

    def mouseReleaseEvent(self, e):
        self.presa = None

    def mouseDoubleClickEvent(self, e):
        self.c.reale(self.dentro(e.position()))

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            self.c.ingrandisci(1.0015 ** d, self.dentro(e.position()))


class Cella(Riquadro):
    def __init__(self, c, foto):
        super().__init__(c, c, pieno=True)
        self.c, self.foto, self.misura = c, foto, (0, 0)
        self.vista, self.nome, self.dati, self.stelle = Vista(c, self), Titolo(), scritta("", "dim"), Stelle()
        self.nome.setMinimumWidth(40)
        self.stelle.scelto.connect(self.vota)
        self.via = Tasto("chiudi", None, "Togli dal confronto (X)", lambda: c.togli(self))
        g = riga(self.nome, self.dati, self.stelle, self.via, stacco=8)
        g.setStretch(0, 1)
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 6)
        v.setSpacing(4)
        v.addWidget(self.vista, 1)
        v.addLayout(g)
        self.metti(foto)

    def metti(self, foto):
        self.foto = foto
        self.misura = immagini.misura(foto.percorso) or (3, 2)
        self.nome.setText(foto.nome)
        self.dati.setText(f"{self.misura[0]} × {self.misura[1]}")
        self.vista.setAccessibleName(foto.nome)
        self.vista.prendi()
        self.voto()

    def voto(self):
        self.stelle.mostra(self.c.f.voti.get(self.foto.percorso, 0))

    def vota(self, n):
        self.c.accendi(self)
        self.c.f.vota(n)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.c.attiva is self and len(self.c.celle) > 1:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(self.c.tema.acc), 2))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), self.c.tema.r, self.c.tema.r)


class Confronto(QWidget):
    def __init__(self, f, foto, padre=None):
        super().__init__(padre or f, Qt.WindowType.Window)
        self.f, self.tema, self.zoom, self.centro, self.chiuso, self.attiva = f, f.tema, 1.0, QPointF(0.5, 0.5), False, None
        self.setWindowTitle("Confronto — Kenoma Viewer")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        testa = Riquadro(self, self, pieno=True)
        t = Titolo("Lo zoom si muove insieme. Le frecce cambiano la foto nel riquadro acceso.", objectName="dim")
        t.setMinimumWidth(10)
        x = riga(scritta("Confronto", "titolo"), t, Tasto("meno", None, "Rimpicciolisci (-)", lambda: self.ingrandisci(0.8)), Tasto("piu", None, "Ingrandisci (+)", lambda: self.ingrandisci(1.25)),
                 Tasto("reale", None, "Grandezza vera o adatta (Z)", self.reale), Tasto("chiudi", "Chiudi", "Chiudi (Esc)", self.close), stacco=8)
        x.setStretch(1, 1)
        x.setContentsMargins(16, 7, 8, 7)
        testa.setLayout(x)
        self.celle, self.campo = [], QWidget()
        self.gr = QGridLayout(self.campo)
        self.gr.setContentsMargins(0, 0, 0, 0)
        self.gr.setSpacing(10)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(10)
        v.addWidget(testa)
        v.addWidget(self.campo, 1)
        self.avviso = Avviso(self)
        self.celle = [Cella(self, y) for y in foto]
        self.attiva = self.celle[0]
        for b in self.findChildren(Tasto):
            b.colora(self.tema)
        for c in self.celle:
            c.stelle.tema = self.tema
        self.resize(f.size())

    def vetro_grande(self):
        return None

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(self.tema.bg))

    def disponi(self):
        n = colonne([c.misura for c in self.celle], max(1, self.campo.width()), max(1, self.campo.height()))
        for c in self.celle:
            self.gr.removeWidget(c)
        for i in range(4):
            self.gr.setColumnStretch(i, 1 if i < n else 0)
            self.gr.setRowStretch(i, 1 if i < -(-len(self.celle) // n) else 0)
        for i, c in enumerate(self.celle):
            self.gr.addWidget(c, i // n, i % n)

    def resizeEvent(self, e):
        self.disponi()

    @property
    def scelta(self):
        return self.attiva.foto if self.attiva else None

    def di(self, s):
        self.avviso.di(s)

    def ridisegna(self):
        for c in self.celle:
            c.update()
            c.vista.update()

    def accendi(self, c):
        self.attiva = c
        self.ridisegna()

    def voti(self):
        for c in self.celle:
            c.voto()

    def ingrandisci(self, k, q=None):
        n = min(40, max(1, self.zoom * k))
        k, self.zoom = n / self.zoom, n
        q = q or self.centro
        self.centro = QPointF(0.5, 0.5) if n == 1 else QPointF(q.x() - (q.x() - self.centro.x()) / k, q.y() - (q.y() - self.centro.y()) / k)
        self.sposta(0, 0)

    def sposta(self, x, y):
        self.centro = QPointF(min(1, max(0, self.centro.x() + x)), min(1, max(0, self.centro.y() + y)))
        self.ridisegna()

    def reale(self, q=None):
        if self.zoom > 1:
            self.ingrandisci(0.0001)
        elif self.attiva and self.attiva.vista.buona():
            self.ingrandisci(max(1.01, 1 / self.attiva.vista.adatta()))
            if q:
                self.centro = q
                self.ridisegna()

    def cambia(self, d):
        """Nel riquadro acceso passa alla foto vicina che non è già in vista."""
        v, qui = self.f.foto, {c.foto.percorso for c in self.celle}
        i = next((k for k, x in enumerate(v) if x.percorso == self.scelta.percorso), None)
        if i is None:
            return
        for n in range(1, len(v)):
            x = v[(i + d * n) % len(v)]
            if x.percorso not in qui:
                self.attiva.metti(x)
                self.disponi()
                return self.ridisegna()

    def togli(self, c):
        i = self.celle.index(c)
        self.celle.remove(c)
        self.gr.removeWidget(c)
        c.hide()
        c.deleteLater()
        if len(self.celle) < 1:
            return self.close()
        self.accendi(self.celle[min(i, len(self.celle) - 1)] if self.attiva is c else self.attiva)
        self.disponi()

    def controlla(self, via):
        """Le foto spostate nel Cestino escono dal confronto."""
        for c in [c for c in self.celle if c.foto.percorso in via]:
            self.togli(c)

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if k in (K.Key_Escape, K.Key_Return, K.Key_Enter):
            self.close()
        elif k in (K.Key_Right, K.Key_Down, K.Key_Space):
            self.cambia(1)
        elif k in (K.Key_Left, K.Key_Up, K.Key_Backspace):
            self.cambia(-1)
        elif k in (K.Key_Plus, K.Key_Equal):
            self.ingrandisci(1.25)
        elif k == K.Key_Minus:
            self.ingrandisci(0.8)
        elif k == K.Key_Z:
            self.reale()
        elif k == K.Key_X:
            self.togli(self.attiva)
        elif k == K.Key_N:
            self.f.copri()
        elif k == K.Key_K:
            self.f.menu_categorie()
        elif k == K.Key_Delete:
            self.f.cestina()
        elif k == K.Key_Q and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.close()
            self.f.close()
        elif e.text() and e.text() in "012345":
            self.f.vota(int(e.text()))

    def focusNextPrevChild(self, avanti):
        """Tab passa da un riquadro all'altro."""
        self.accendi(self.celle[(self.celle.index(self.attiva) + (1 if avanti else -1)) % len(self.celle)])
        return True

    def closeEvent(self, e):
        e.accept()
        if not self.chiuso:
            self.chiuso = True
            x = self.scelta
            self.f.confronto = None
            self.f.tornato(x)
            self.deleteLater()
