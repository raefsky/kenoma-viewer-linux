# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""La foto a schermo intero, con lo zoom."""
from collections import OrderedDict

from PyQt6.QtCore import QPointF, QRectF, QSizeF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from . import immagini
from .pezzi import Avviso, Riquadro, Stelle, Tasto, riga, scritta


class Intero(QWidget):
    def __init__(self, f):
        super().__init__(None, Qt.WindowType.Window)
        self.f, self.tema = f, f.tema
        self.setWindowTitle("Kenoma Viewer")
        self.setWindowIcon(f.windowIcon())
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.pronte, self.attese = OrderedDict(), set()
        self.pix = self.ridotta = None
        self.foto, self.zoom, self.centro, self.presa = None, None, QPointF(0.5, 0.5), None
        self.barra = Riquadro(self, self, pieno=True)
        self.stelle = Stelle(self.barra)
        self.stelle.scelto.connect(f.vota)
        self.quante = scritta("", "dim")
        self.tasti = [Tasto("sinistra", None, "Precedente (←)", lambda: f.vai(-1)), Tasto("destra", None, "Successiva (→)", lambda: f.vai(1)),
                      Tasto("meno", None, "Rimpicciolisci (-)", lambda: self.ingrandisci(0.8)), Tasto("piu", None, "Ingrandisci (+)", lambda: self.ingrandisci(1.25)),
                      Tasto("reale", "Adatta", "Adatta allo schermo o grandezza vera (Z)", self.reale), Tasto("info", None, "Informazioni (I)", self.informa), Tasto("ritocca", None, "Ritocca (R)", f.apri_ritocco),
                      Tasto("cestino", None, "Sposta nel Cestino (Canc)", f.cestina), Tasto("chiudi", "Esci", "Torna alle miniature (Esc)", self.close)]
        x = riga(*self.tasti[:5], self.stelle, *self.tasti[5:], self.quante, stacco=2)
        x.setContentsMargins(10, 8, 14, 8)
        self.barra.setLayout(x)
        self.nome = scritta("")
        self.nome.setParent(self)
        self.nome.setObjectName("avviso")
        self.avviso = Avviso(self)
        self.riposo = QTimer(self, singleShot=True, timeout=self.nascondi, interval=2200)
        self.dettagli = False
        self.vesti()

    def vetro_grande(self):
        return None

    def vesti(self):
        self.tema = self.stelle.tema = self.f.tema
        for t in self.tasti:
            t.colora(self.tema)

    def di(self, s):
        self.avviso.di(s)

    def mostra(self, foto):
        stessa = self.foto is not None and foto.percorso == self.foto.percorso
        self.foto = foto
        if not stessa:
            self.zoom, self.centro = None, QPointF(0.5, 0.5)
        self.stelle.mostra(self.f.voti.get(foto.percorso, 0))
        self.quante.setText(f"{self.f.corrente + 1} di {len(self.f.foto)}")
        self.posa_barra()
        self.scrivi_nome()
        self.prendi()
        i = self.f.corrente
        for v in (i + 1, i - 1):   # le vicine si preparano prima
            if 0 <= v < len(self.f.foto):
                self.chiedi(self.f.foto[v])
        self.update()

    def scrivi_nome(self):
        s, m = self.foto.nome, self.f.lettore.misura(self.foto)
        if self.dettagli:
            if m:
                s += f"\n{m[0]} × {m[1]}"
            s += "\n" + self.f.peso(self.foto.peso)
            if self.f.categorie_di(self.foto):
                s += "\n" + ", ".join(self.f.categorie_di(self.foto))
        self.nome.setText(s)
        self.nome.adjustSize()
        self.nome.move(18, 18)
        self.nome.setVisible(self.dettagli or self.barra.isVisible())

    def informa(self):
        self.dettagli = not self.dettagli
        self.scrivi_nome()

    def _chiave(self, f):
        return f.percorso, f.data, f.peso

    def prendi(self):
        i = self.pronte.get(self._chiave(self.foto))
        self.pix, self.ridotta = None, None
        if i is None:
            self.chiedi(self.foto)
        elif i.isNull():
            self.pix = QPixmap()
        else:
            self.pix = QPixmap.fromImage(i)

    def chiedi(self, f):
        k = self._chiave(f)
        if k in self.pronte or k in self.attese:
            return
        self.attese.add(k)

        def poi(r, e):
            self.attese.discard(k)
            if not self.isVisible():
                return
            self.pronte[k] = r[0] if r else QImage()
            if r and not r[0].isNull():
                self.f.lettore.misure[k] = (r[1].width(), r[1].height())
            while len(self.pronte) > 4:
                v = next((q for q in self.pronte if not self.foto or q != self._chiave(self.foto)), None)
                self.pronte.pop(v)
            if self.foto and k == self._chiave(self.foto):
                self.prendi()
                self.scrivi_nome()
                self.update()
        immagini.fuori(lambda: immagini.leggi(f.percorso), poi)

    # Zoom: `zoom` nullo vuol dire «adatta»; altrimenti punti dello schermo per punto della foto.
    def adatta(self):
        if not self.pix or self.pix.isNull():
            return 1
        k = self.devicePixelRatioF()
        return min(1, self.width() * k / self.pix.width(), self.height() * k / self.pix.height())

    def area(self):
        z, k = self.zoom or self.adatta(), self.devicePixelRatioF()
        w, h = self.pix.width() * z / k, self.pix.height() * z / k
        c = QPointF(0.5 if w <= self.width() else min(1 - self.width() / 2 / w, max(self.width() / 2 / w, self.centro.x())),
                    0.5 if h <= self.height() else min(1 - self.height() / 2 / h, max(self.height() / 2 / h, self.centro.y())))
        self.centro = c
        return QRectF(self.width() / 2 - c.x() * w, self.height() / 2 - c.y() * h, w, h)

    def porta(self, z, punto=None):
        if not self.pix or self.pix.isNull():
            return
        a, minimo = self.area(), self.adatta()
        q = punto or QPointF(self.width() / 2, self.height() / 2)
        u, v = (q.x() - a.x()) / a.width(), (q.y() - a.y()) / a.height()
        z = min(max(16, minimo), z)
        self.zoom = None if z <= minimo * 1.001 else z
        w, h = self.pix.width() * (self.zoom or minimo) / self.devicePixelRatioF(), self.pix.height() * (self.zoom or minimo) / self.devicePixelRatioF()
        self.centro = QPointF(u + (self.width() / 2 - q.x()) / w, v + (self.height() / 2 - q.y()) / h)   # il punto sotto il mouse resta fermo
        self.update()

    def ingrandisci(self, k, punto=None):
        self.porta((self.zoom or self.adatta()) * k, punto)

    def reale(self, punto=None):
        if self.zoom:
            self.zoom = None
            self.update()
        else:
            self.porta(1 if self.adatta() < 0.999 else 2, punto)

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("black"))
        if self.pix is None:
            m = self.f.lettore.miniatura(self.foto, 512) if self.foto else None   # intanto si vede la miniatura
            if m:
                q = QSizeF(m.size()).scaled(QSizeF(self.size()), Qt.AspectRatioMode.KeepAspectRatio)
                vera = self.f.lettore.misura(self.foto)
                if vera and vera[0] / self.devicePixelRatioF() < q.width():
                    q = QSizeF(*vera) / self.devicePixelRatioF()
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                p.drawPixmap(QRectF((self.width() - q.width()) / 2, (self.height() - q.height()) / 2, q.width(), q.height()), m, QRectF(m.rect()))
        elif self.pix.isNull():
            p.setPen(QColor("#cccccc"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Questa immagine non si può leggere.")
        else:
            a, k = self.area(), self.devicePixelRatioF()
            if self.zoom is None and self.adatta() < 1:   # ridotta una volta sola, con cura
                w, h = max(1, round(a.width() * k)), max(1, round(a.height() * k))
                if self.ridotta is None or (self.ridotta.width(), self.ridotta.height()) != (w, h):
                    self.ridotta = self.pix.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(a, self.ridotta, QRectF(self.ridotta.rect()))
            else:
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, (self.zoom or 1) < 4)
                p.drawPixmap(a, self.pix, QRectF(self.pix.rect()))

    def resizeEvent(self, e):
        self.posa_barra()

    def posa_barra(self):
        """Larga quanto serve al suo contenuto: cambia con il numero delle foto."""
        self.barra.layout().activate()
        self.barra.adjustSize()
        self.barra.move((self.width() - self.barra.width()) // 2, self.height() - self.barra.height() - 22)

    def nascondi(self):
        if self.barra.underMouse():
            return self.riposo.start()
        self.barra.hide()
        self.nome.setVisible(self.dettagli)
        if self.isVisible():
            self.setCursor(Qt.CursorShape.BlankCursor)

    def svegliati(self):
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if not self.barra.isVisible():
            self.barra.show()
            self.nome.show()
        self.riposo.start()

    def mouseMoveEvent(self, e):
        if self.presa is not None and self.pix and not self.pix.isNull():
            a, d = self.area(), e.position() - self.presa
            self.presa = e.position()
            self.centro = QPointF(self.centro.x() - d.x() / a.width(), self.centro.y() - d.y() / a.height())
            self.update()
        else:
            self.svegliati()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.zoom:
            self.presa = e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        self.presa = None
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseDoubleClickEvent(self, e):
        self.reale(e.position())

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            self.ingrandisci(1.0015 ** d, e.position())

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if k in (K.Key_Escape, K.Key_Return, K.Key_Enter, K.Key_F11):
            self.close()
        elif k in (K.Key_Right, K.Key_Down, K.Key_Space, K.Key_PageDown):
            self.f.vai(1)
        elif k in (K.Key_Left, K.Key_Up, K.Key_Backspace, K.Key_PageUp):
            self.f.vai(-1)
        elif k == K.Key_Home:
            self.f.scegli(0)
        elif k == K.Key_End:
            self.f.scegli(len(self.f.foto) - 1)
        elif k in (K.Key_Plus, K.Key_Equal):
            self.ingrandisci(1.25)
        elif k == K.Key_Minus:
            self.ingrandisci(0.8)
        elif k == K.Key_Z:
            self.reale()
        elif k == K.Key_I:
            self.informa()
        elif k == K.Key_N:
            self.f.copri()
        elif k == K.Key_K:
            self.f.menu_categorie()
        elif k == K.Key_S:
            self.f.avvia_slideshow()
        elif k == K.Key_Delete:
            self.f.cestina()
        elif k == K.Key_R:
            self.f.apri_ritocco()
        elif k == K.Key_P and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.f.apri_stampa()
        elif k == K.Key_Q and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.close()
            self.f.close()
        elif e.text() in tuple("012345") and e.text():
            self.f.vota(int(e.text()))

    def closeEvent(self, e):
        self.riposo.stop()
        self.foto = self.pix = self.ridotta = None
        self.pronte.clear()
        e.accept()
        self.f.tornato()
