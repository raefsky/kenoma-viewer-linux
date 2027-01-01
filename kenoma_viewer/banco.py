# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""La finestra del ritocco: una foto, le sue regolazioni, l'anteprima."""
import math
import os
import time

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PyQt6.QtWidgets import QButtonGroup, QComboBox, QFileDialog, QGridLayout, QLabel, QLineEdit, QScrollArea, QSlider, QVBoxLayout, QWidget

from . import immagini, ritocco, sorgente, tocchi, uscita
from .pezzi import Avviso, Riquadro, Scelta, Tasto, Titolo, riga, scritta
from .ritocco import INTERO, Filigrana, Ritocco, Tocco

LATO = 2600
RAPPORTI = (("Libero", 0), ("1:1", 1), ("5:4", 1.25), ("4:3", 4 / 3), ("3:2", 1.5), ("16:9", 16 / 9))
POSTI = ("In alto a sinistra", "In alto", "In alto a destra", "A sinistra", "Al centro", "A destra", "In basso a sinistra", "In basso", "In basso a destra")
LATI = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))


class Nome(QLabel):
    """Il nome di una regolazione: con un doppio clic torna a zero."""
    azzera = pyqtSignal()

    def __init__(self, s):
        super().__init__(s)
        self.setToolTip("Doppio clic per azzerare")

    def mouseDoubleClickEvent(self, e):
        self.azzera.emit()


class Regola(QWidget):
    """Nome, valore e cursore. I valori del cursore sono interi: `q` per ogni unità."""
    mossa = pyqtSignal(float)

    def __init__(self, nome, a, b, q, testo=None, zero=True):
        super().__init__()
        self.q, self.testo = q, testo or (lambda v: f"{round(v * 100)}")
        n, self.v = Nome(nome) if zero else scritta(nome), scritta("", "dim")
        self.c = QSlider(Qt.Orientation.Horizontal, minimum=round(a * q), maximum=round(b * q), accessibleName=nome)
        self.c.setFixedWidth(138)
        self.c.setPageStep(max(1, round((b - a) * q / 10)))
        self.c.valueChanged.connect(self._mossa)
        if zero:
            n.azzera.connect(lambda: self.c.setValue(0))
        self.setLayout(riga(n, None, self.v, self.c))

    def _mossa(self, n):
        self.v.setText(self.testo(n / self.q))
        self.mossa.emit(n / self.q)

    def metti(self, x):
        self.c.blockSignals(True)
        self.c.setValue(round(x * self.q))
        self.c.blockSignals(False)
        self.v.setText(self.testo(x))


class SceltaFiligrana(QWidget):
    """Testo o logo, posizione, grandezza e forza. La usano il ritocco e i lavori in serie."""
    cambiata = pyqtSignal(object)

    def __init__(self, finestra):
        super().__init__()
        self.f, self.x = finestra, Filigrana()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.t_testo = Tasto(None, "Testo", None, lambda: self.metti(usa_logo=False))
        self.t_logo = Tasto(None, "Logo", None, lambda: self.metti(usa_logo=True) if self.x.logo else self.scegli())
        self.t_scura = Tasto(None, "Chiaro", "Testo chiaro o scuro", lambda: self.metti(scura=not self.x.scura))
        self.t_altro = Tasto(None, "Cambia…", "Scegli un altro logo", self.scegli)
        for t in (self.t_testo, self.t_logo):
            t.setCheckable(True)
        v.addLayout(riga(self.t_testo, self.t_logo, None, self.t_scura, self.t_altro))
        self.campo = QLineEdit(placeholderText="Per esempio © Il tuo nome", accessibleName="Testo della filigrana", maxLength=200)
        self.campo.textEdited.connect(lambda s: self.metti(testo=s))
        self.nota = scritta("", "dim", True)
        v.addWidget(self.campo)
        v.addWidget(self.nota)
        g, self.posti = QGridLayout(), QButtonGroup(self)
        g.setSpacing(3)
        for i, n in enumerate(POSTI):
            t = Tasto(None, None, n, lambda i=i: self.metti(posto=i))
            t.setObjectName("posto")
            t.setCheckable(True)
            t.setFixedSize(30, 22)
            self.posti.addButton(t, i)
            g.addWidget(t, i // 3, i % 3)
        r = Tasto(None, "Ripetuta", "Su tutta la foto, in diagonale", lambda: self.metti(posto=9))
        r.setCheckable(True)
        self.posti.addButton(r, 9)
        q = QWidget()
        q.setLayout(g)
        v.addLayout(riga(q, r, None, stacco=14))
        self.grandezza, self.forza = Regola("Grandezza", 0.05, 1, 100, zero=False), Regola("Forza", 0.05, 1, 100, zero=False)
        self.grandezza.mossa.connect(lambda n: self.metti(grandezza=n))
        self.forza.mossa.connect(lambda n: self.metti(forza=n))
        v.addWidget(self.grandezza)
        v.addWidget(self.forza)

    def metti(self, **k):
        from dataclasses import replace
        self.mostra(replace(self.x, **k))
        self.cambiata.emit(self.x)

    def mostra(self, x):
        self.x = x
        self.t_testo.setChecked(not x.usa_logo)
        self.t_logo.setChecked(x.usa_logo)
        self.t_scura.setVisible(not x.usa_logo)
        self.t_scura.setText("Scuro" if x.scura else "Chiaro")
        self.t_altro.setVisible(x.usa_logo)
        self.campo.setVisible(not x.usa_logo)
        self.nota.setVisible(x.usa_logo)
        self.nota.setText(os.path.basename(x.logo) if x.pronta else "Non trovo più questo file: sceglilo di nuovo.")
        if self.campo.text() != x.testo:
            self.campo.setText(x.testo)
        self.posti.button(x.posto).setChecked(True)
        self.grandezza.metti(x.grandezza)
        self.forza.metti(x.forza)

    def scegli(self):
        p, _ = self.f.dialogo(QFileDialog.getOpenFileName, self, "Scegli il logo. L'ideale è un PNG con lo sfondo trasparente", os.path.dirname(self.x.logo) or os.path.expanduser("~"), "Immagini (*.png *.PNG *.webp *.jpg *.jpeg *.JPG)")
        self.metti(logo=p, usa_logo=True) if p else self.mostra(self.x)


class Tela(QWidget):
    """L'anteprima, con il riquadro di ritaglio o il cerchio del pennello quando servono."""

    def __init__(self, b):
        super().__init__()
        self.b, self.area, self.presa, self.ultimo, self.dove, self.topo, self.dipinge, self.pronta = b, QRectF(), None, QPointF(), QPointF(), None, False, None
        self.setMouseTracking(True)
        self.setMinimumSize(200, 200)
        self.setAccessibleName(f"Anteprima di {b.foto.nome}")

    def nuova(self):
        self.pronta = None
        self.disponi()
        self.update()

    def disponi(self):
        i = self.b.immagine
        if i is None:
            return
        m, k = 16, self.devicePixelRatioF()
        s = min((self.width() - 2 * m) / i.width(), (self.height() - 2 * m) / i.height(), 4 / k) * self.b.zoom
        w, h = i.width() * s, i.height() * s
        # Ingrandita si può spostare, ma non fino a perderla di vista.
        mx, my = max(0, (w - self.width()) / 2 + m), max(0, (h - self.height()) / 2 + m)
        self.dove = QPointF() if self.b.zoom == 1 else QPointF(min(mx, max(-mx, self.dove.x())), min(my, max(-my, self.dove.y())))
        self.area = QRectF((self.width() - w) / 2 + self.dove.x(), (self.height() - h) / 2 + self.dove.y(), w, h)

    def resizeEvent(self, e):
        self.nuova()

    def ingrandisci(self, z, q=None):
        if self.b.ritaglia or self.area.width() <= 0:
            return
        z, q = min(8, max(1, z)), q or QPointF(self.width() / 2, self.height() / 2)
        k, x, y = z / self.b.zoom, q.x() - self.width() / 2, q.y() - self.height() / 2
        self.dove = QPointF(x * (1 - k) + self.dove.x() * k, y * (1 - k) + self.dove.y() * k)
        self.b.zoom = z
        self.nuova()
        self.b.segna()

    def foto(self, q):
        """Dalla vista alla foto intera, in frazioni. Nullo fuori dall'immagine."""
        if self.area.width() <= 0 or not self.area.contains(q):
            return None
        W, H = self.b.misura
        M, (w, h) = ritocco.mappa(self.b.r, W, H, not self.b.ritaglia)
        x, y, _ = np.linalg.inv(M) @ ((q.x() - self.area.x()) / self.area.width() * w, (q.y() - self.area.y()) / self.area.height() * h, 1)
        return float(x / W), float(y / H)

    def vista(self, p):
        W, H = self.b.misura
        M, (w, h) = ritocco.mappa(self.b.r, W, H, not self.b.ritaglia)
        x, y, _ = M @ (p[0] * W, p[1] * H, 1)
        return QPointF(self.area.x() + x / w * self.area.width(), self.area.y() + y / h * self.area.height())

    def riquadro(self):
        x, y, w, h = self.b.r.taglio
        a = self.area
        return QRectF(a.x() + x * a.width(), a.y() + y * a.height(), w * a.width(), h * a.height())

    def maniglia(self, l):
        t = self.riquadro()
        return QPointF((t.left(), t.center().x(), t.right())[l[0] + 1], (t.top(), t.center().y(), t.bottom())[l[1] + 1])

    def paintEvent(self, e):
        p, b, t = QPainter(self), self.b, self.b.tema
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        if b.immagine is None:
            p.setPen(QColor(t.dim))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Questa immagine non si può ritoccare." if b.rovinata else "Apro la foto…")
            return
        r = QPainterPath()
        r.addRoundedRect(QRectF(self.rect()), t.r, t.r)
        p.setClipPath(r)
        a, k = self.area, self.devicePixelRatioF()
        w, h = max(1, round(a.width() * k)), max(1, round(a.height() * k))
        if b.zoom == 1 and w < b.immagine.width():
            if self.pronta is None:
                self.pronta = QPixmap.fromImage(b.immagine.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
            p.drawPixmap(a, self.pronta, QRectF(self.pronta.rect()))
        else:
            p.drawImage(a, b.immagine, QRectF(b.immagine.rect()))
        if b.originale:
            return
        if b.ritaglia:
            q, o = self.riquadro(), QPainterPath()
            o.addRect(a)
            o.addRect(q)
            p.fillPath(o, QColor(0, 0, 0, 153))
            p.setPen(QPen(QColor(255, 255, 255, 190), 1))
            p.drawRect(q)
            for n in (1, 2):
                p.drawLine(QPointF(q.x() + q.width() * n / 3, q.top()), QPointF(q.x() + q.width() * n / 3, q.bottom()))
                p.drawLine(QPointF(q.left(), q.y() + q.height() * n / 3), QPointF(q.right(), q.y() + q.height() * n / 3))
            p.setPen(QPen(QColor(0, 0, 0, 110), 1))
            p.setBrush(QColor("white"))
            for l in LATI:
                p.drawEllipse(self.maniglia(l), 6, 6)
        elif b.strumento:
            W, H = b.misura
            g = b.raggio * max(W, H) * a.width() / ritocco.mappa(b.r, W, H)[1][0]
            da, u = b.fonte and self.vista(b.fonte), b.r.tocchi[-1] if b.r.tocchi else None
            if self.dipinge and u and u.tipo == "timbro":
                da = self.vista((u.punti[-1][0] + u.scarto[0], u.punti[-1][1] + u.scarto[1]))
            for c, tratti in ((self.topo, False), (da if b.strumento == "timbro" else None, True)):
                if c is not None:
                    for colore, largo in ((QColor(0, 0, 0, 150), 3.5), (QColor("white"), 1.5)):
                        n = QPen(colore, largo)
                        if tratti:
                            n.setDashPattern([6 / largo, 4.5 / largo])
                        p.setPen(n)
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.drawEllipse(c, g, g)

    def mousePressEvent(self, e):
        b, q = self.b, e.position()
        self.presa, self.dipinge, self.topo, self.ultimo = None, False, q, q
        if e.button() != Qt.MouseButton.LeftButton or b.immagine is None:
            return
        self.setFocus()
        if b.strumento and not b.originale:
            p = self.foto(q)
            if p is None:
                return
            if e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier) and b.strumento == "timbro":
                b.scegli_fonte(p)
            elif b.comincia(p):
                self.dipinge = True
            else:
                b.di("Qui non trovo rosso da togliere: clicca sulla pupilla rossa." if b.strumento == "occhio" else "Qui intorno non c'è spazio da copiare: scegli tu il punto con Ctrl-clic.")
            return self.update()
        if b.ritaglia and not b.originale:
            d, l = min((math.hypot(self.maniglia(l).x() - q.x(), self.maniglia(l).y() - q.y()), l) for l in LATI)
            self.presa = l if d < 18 else (0, 0) if self.riquadro().contains(q) else None
        elif b.zoom > 1:
            self.presa = (0, 0)

    def mouseMoveEvent(self, e):
        b, q = self.b, e.position()
        self.topo = q
        if b.strumento and not b.originale:
            self.setCursor(Qt.CursorShape.CrossCursor)
            p = self.foto(q)
            if self.dipinge and p:
                b.prosegui(p)
            return self.update()
        if self.presa is None:
            vicina = b.ritaglia and any(math.hypot(self.maniglia(l).x() - q.x(), self.maniglia(l).y() - q.y()) < 18 for l in LATI)
            self.setCursor(Qt.CursorShape.CrossCursor if vicina else Qt.CursorShape.OpenHandCursor if b.zoom > 1 or b.ritaglia and self.riquadro().contains(q) else Qt.CursorShape.ArrowCursor)
            return
        d, self.ultimo, a = q - self.ultimo, q, self.area
        if not b.ritaglia:
            self.dove += d
            self.disponi()
            return self.update()
        if self.presa == (0, 0):
            b.cambia("sposta", b.r.con(taglio=ritocco.sposta(b.r.taglio, d.x() / a.width(), d.y() / a.height())))
        else:
            b.cambia("maniglia", b.r.con(taglio=ritocco.muovi(b.r.taglio, self.presa, ((q.x() - a.x()) / a.width(), (q.y() - a.y()) / a.height()), b.k)))
        self.update()

    def mouseReleaseEvent(self, e):
        self.presa = None
        if self.dipinge:
            self.dipinge = False
            self.b.chiave = ""
            self.update()

    def leaveEvent(self, e):
        self.topo = None
        self.update()

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            self.ingrandisci(self.b.zoom * 1.0012 ** d, e.position())


class Banco(QWidget):
    def __init__(self, f, foto):
        super().__init__(f, Qt.WindowType.Window)
        self.f, self.foto, self.tema, self.misura = f, foto, f.tema, (1, 1)
        self.r = self.salvato = Ritocco()
        self.indietro, self.avanti, self.chiave, self.quando = [], [], "", 0
        self.strumento, self.raggio, self.zoom, self.fonte, self.scarto = None, 0.015, 1.0, None, None
        self.ritaglia = self.originale = self.rovinata = self.salvando = self.in_corso = self.da_rifare = self.chiuso = self.subito = False
        self.immagine = self.base = self.icc = self.ultima = None
        self.scala, self.cotte = 1.0, {}
        o = uscita.Opzioni.da(f.imp.leggi("copia", {}))
        self.opzioni = o
        self.setWindowTitle(f"Ritocco — {foto.nome}")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.costruisci()
        self.resize(f.size())
        self.segna()

        def fai():
            m = immagini.misura(foto.percorso)
            a, icc = ritocco.apri(foto.percorso, LATO)
            return m, a, icc

        def poi(x, e):
            if self.chiuso:
                return
            if e or not x[0]:
                self.rovinata = True
                self.segna()
                return self.tela.update()
            self.misura, self.base, self.icc = x
            self.scala = min(1, max(self.base.shape[:2]) / max(self.misura))
            self.segna()
            self.rifai()
        immagini.fuori(fai, poi)

    # --- Costruzione

    def costruisci(self):
        t = self
        self.t_annulla, self.t_ripeti = Tasto("annulla", None, "Annulla (Ctrl+Z)", self.annulla), Tasto("ripeti", None, "Ripeti (Ctrl+Maiusc+Z)", self.ripeti)
        self.t_lente = Tasto("piu", "Ingrandisci", "Ingrandisci o torna intera (Z). Anche con la rotella", self.lente)
        self.t_prima = Tasto("mezzo", "Vedi l'originale", "Prima e dopo (Spazio)", self.vedi_originale)
        nome = Titolo(self.foto.nome, objectName="dim")
        nome.setMinimumWidth(20)
        testa = Riquadro(self, self, pieno=True)
        x = riga(scritta("Ritocco", "titolo"), nome, self.t_annulla, self.t_ripeti, self.t_lente, self.t_prima, Tasto("nascondi", None, "Copri tutto (N)", self.f.copri), Tasto("chiudi", "Chiudi", "Chiudi (Esc)", self.close))
        x.setStretch(1, 1)
        x.setContentsMargins(16, 7, 8, 7)
        testa.setLayout(x)
        self.tela = Tela(self)

        corpo = QWidget()
        v = QVBoxLayout(corpo)
        v.setContentsMargins(0, 0, 12, 0)
        v.setSpacing(9)
        self.t_ritaglia = Tasto("ritaglia", "Ritaglia", "Ritaglia (T)", self.apri_ritaglio)
        v.addWidget(scritta("Forma", "capo"))
        v.addLayout(riga(Tasto("gira_s", None, "Ruota a sinistra", lambda: t.cambia("giro", t.r.ruota(False), True)), Tasto("gira_d", None, "Ruota a destra (R)", self.ruota), Tasto("specchia", None, "Specchia", lambda: t.cambia("specchio", t.r.rifletti(), True)), None, self.t_ritaglia))
        self.r_taglio, g = QWidget(), QGridLayout()
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(3)
        self.t_rapporti = []
        for i, (n, k) in enumerate(RAPPORTI):
            b = Tasto(None, n, None, lambda k=k: self.scegli_rapporto(1 / k if 0 < self.r.rapporto < 1 and k else k))
            b.setCheckable(True)
            b.setSizePolicy(b.sizePolicy().horizontalPolicy().Expanding, b.sizePolicy().verticalPolicy())
            self.t_rapporti.append((b, k))
            g.addWidget(b, i // 3, i % 3)
        self.t_verso = Tasto(None, "Orizzontale o verticale", None, lambda: self.scegli_rapporto(1 / self.r.rapporto))
        self.t_tutto = Tasto(None, "Tutto", "Toglie il ritaglio", lambda: self.scegli_rapporto(0))
        g.addLayout(riga(self.t_verso, None, self.t_tutto), 2, 0, 1, 3)
        self.r_taglio.setLayout(g)
        v.addWidget(self.r_taglio)
        self.r_angolo = Regola("Raddrizza", -15, 15, 10, lambda x: f"{round(x, 1) + 0:.1f}°".replace(".", ","))
        self.r_angolo.mossa.connect(lambda x: self.cambia("angolo", self.r.con(angolo=x)))
        v.addWidget(self.r_angolo)
        v.addWidget(scritta("Correggi", "capo"))
        self.t_timbro, self.t_occhi = Tasto("timbro", "Timbro", "Cancella piccoli difetti (S)", lambda: self.usa("timbro")), Tasto("occhio", "Occhi rossi", "Toglie il rosso del flash (O)", lambda: self.usa("occhio"))
        v.addLayout(riga(self.t_timbro, self.t_occhi, None))
        self.r_raggio = Regola("Grandezza", 0.003, 0.08, 1000, lambda x: str(round(x * 1000)), zero=False)
        self.r_raggio.mossa.connect(self.cambia_raggio)
        self.n_tocco = scritta("", "dim", True)
        v.addWidget(self.r_raggio)
        v.addWidget(self.n_tocco)
        v.addLayout(riga(scritta("Luce e colore", "capo"), None, Tasto("bacchetta", "Automatico", "Propone luce e contrasto", self.automatico)))
        self.regole = {}
        for n, k, a in (("Luminosità", "luce", -1), ("Contrasto", "contrasto", -1), ("Ombre", "ombre", -1), ("Luci", "luci", -1), ("Calore", "calore", -1), ("Saturazione", "saturazione", -1), ("Nitidezza", "nitidezza", 0)):
            q = self.regole[k] = Regola(n, a, 1, 100)
            q.mossa.connect(lambda x, k=k: self.cambia(k, self.r.con(**{k: x})))
            v.addWidget(q)
        self.t_bn = Tasto("mezzo", "Bianco e nero", None, lambda: self.cambia("bn", self.r.con(saturazione=0.0 if self.r.saturazione == -1 else -1.0), True))
        self.t_azzera = Tasto(None, "Azzera tutto", None, lambda: self.cambia("azzera", Ritocco(), True))
        v.addLayout(riga(self.t_bn, None, self.t_azzera))
        self.s_firma = Scelta("Filigrana")
        self.s_firma.toggled.connect(lambda si: self.cambia("firma", self.r.con(firma=self.f.filigrana if si else None), True))
        v.addWidget(self.s_firma)
        self.firma = SceltaFiligrana(self.f)
        self.firma.cambiata.connect(self.cambia_firma)
        v.addWidget(self.firma)
        v.addStretch(1)
        area = QScrollArea(widgetResizable=True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(corpo)
        for b in (self.t_lente, self.t_prima, self.t_ritaglia, self.t_timbro, self.t_occhi, self.t_bn):
            b.setCheckable(True)

        formato = QComboBox(accessibleName="Formato della copia")
        for n, k in uscita.FORMATI:
            formato.addItem(n, k)
        formato.setCurrentIndex(max(0, formato.findData(self.opzioni.formato)))
        formato.activated.connect(lambda i: self.scegli_opzione(formato=formato.itemData(i)))
        conserva = Scelta("Conserva prompt e dati", self.opzioni.conserva)
        conserva.toggled.connect(lambda si: self.scegli_opzione(conserva=si))
        self.t_salva = Tasto("salva", "Salva una copia", "L'originale non cambia (Ctrl+S)", self.salva, pieno=True)
        self.n_salva = scritta("", "dim")
        lato = Riquadro(self, self, pieno=True)
        lato.setFixedWidth(348)
        v = QVBoxLayout(lato)
        v.setContentsMargins(18, 14, 8, 14)
        v.setSpacing(8)
        v.addWidget(area, 1)
        x = QVBoxLayout()
        x.setContentsMargins(0, 4, 12, 0)
        x.addLayout(riga(scritta("Formato"), None, formato))
        x.addWidget(conserva)
        x.addWidget(scritta("Compreso il luogo, se c'è.", "dim"))
        x.addLayout(riga(self.n_salva, None, self.t_salva))
        v.addLayout(x)
        mezzo = riga(self.tela, lato, stacco=10)
        mezzo.setStretch(0, 1)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(10)
        v.addWidget(testa)
        v.addLayout(mezzo, 1)
        self.avviso = Avviso(self)
        for c in self.findChildren(Scelta):
            c.tema = self.tema
        for s, fai in (("Ctrl+Z", self.annulla), ("Ctrl+Shift+Z", self.ripeti), ("Ctrl+Y", self.ripeti), ("Ctrl+S", self.salva), ("Ctrl+Q", self.f.close)):
            QShortcut(QKeySequence(s), self, activated=fai)

    def vetro_grande(self):
        return None

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(self.tema.bg))

    def di(self, s):
        self.avviso.di(s)

    def segna(self):
        """Porta pulsanti e cursori allo stato di adesso."""
        r, ce = self.r, self.base is not None
        for b, si in ((self.t_annulla, self.indietro), (self.t_ripeti, self.avanti), (self.t_lente, ce and not self.ritaglia), (self.t_prima, ce), (self.t_verso, r.rapporto not in (0, 1)), (self.t_tutto, r.taglio != INTERO), (self.t_azzera, r != Ritocco()), (self.t_salva, ce and not self.salvando)):
            b.setEnabled(bool(si))
        self.t_lente.segno = "meno" if self.zoom > 1 else "piu"
        self.t_lente.setText(f"  {round(self.zoom * 100)}%" if self.zoom > 1 else "  Ingrandisci")
        self.t_ritaglia.setText("  Fatto" if self.ritaglia else "  Ritaglia")
        for b, si in [(self.t_lente, self.zoom > 1), (self.t_prima, self.originale), (self.t_ritaglia, self.ritaglia), (self.t_timbro, self.strumento == "timbro"), (self.t_occhi, self.strumento == "occhio"), (self.t_bn, r.saturazione == -1)] + \
                [(b, r.rapporto == 0 if k == 0 else r.rapporto > 0 and min(abs(r.rapporto - k), abs(1 / r.rapporto - k)) < 0.001) for b, k in self.t_rapporti]:
            b.setChecked(bool(si))
        self.r_taglio.setVisible(self.ritaglia)
        self.r_angolo.metti(r.angolo)
        for k, q in self.regole.items():
            q.metti(getattr(r, k))
        self.r_raggio.metti(self.raggio)
        for w in (self.r_raggio, self.n_tocco):
            w.setVisible(self.strumento is not None)
        self.n_tocco.setText("Clicca al centro di ogni occhio, con il cerchio poco più grande della pupilla." if self.strumento == "occhio" else "Clicca o dipingi sul difetto: copio da una zona vicina simile. Per scegliere tu la zona, prima Ctrl-clic lì." if self.fonte is None else "Copio dal cerchio tratteggiato. Ctrl-clic per cambiarlo.")
        self.s_firma.blockSignals(True)
        self.s_firma.setChecked(r.firma is not None)
        self.s_firma.blockSignals(False)
        self.firma.setVisible(r.firma is not None)
        if r.firma is not None:
            self.firma.mostra(r.firma)
        self.n_salva.setText("Salvo…" if self.salvando else "")
        for b in self.findChildren(Tasto):
            b.colora(self.tema)

    # --- Cambiare

    @property
    def da_salvare(self):
        return not self.r.neutro and self.r != self.salvato

    @property
    def k(self):
        """Il rapporto scelto, in frazioni dell'immagine."""
        W, H = self.misura if self.r.quarti % 2 == 0 else self.misura[::-1]
        return self.r.rapporto * H / W

    def cambia(self, chiave, r, solo=False):
        """I movimenti ravvicinati dello stesso comando contano come un solo passo da annullare; con `solo` ognuno fa passo a sé."""
        if r == self.r or self.base is None:
            return self.segna()
        ora = time.monotonic()
        if solo or chiave != self.chiave or ora - self.quando > 1.2:
            self.indietro.append(self.r)
            self.avanti.clear()
        self.chiave, self.quando, self.r, self.originale = "" if solo else chiave, ora, r, False
        self.segna()
        self.rifai()

    def _torna(self, da, a):
        if da:
            a.append(self.r)
            self.r, self.chiave, self.originale = da.pop(), "", False
            self.segna()
            self.rifai()

    def annulla(self):
        self._torna(self.indietro, self.avanti)

    def ripeti(self):
        self._torna(self.avanti, self.indietro)

    def ruota(self):
        self.cambia("giro", self.r.ruota(True), True)

    def automatico(self):
        if self.base is not None:
            self.cambia("auto", ritocco.automatico(self.r, self.base), True)

    def scegli_rapporto(self, v):
        r = self.r
        self.r = r.con(rapporto=v)
        n = self.r.con(taglio=ritocco.centrato(self.k))
        self.r = r
        self.cambia("rapporto", n, True)

    def cambia_firma(self, x):
        self.f.filigrana = x
        self.f.scrive.start()
        self.cambia("filigrana", self.r.con(firma=x))

    def cambia_raggio(self, x):
        self.raggio = x
        self.tela.update()

    def apri_ritaglio(self):
        self.ritaglia, self.originale = not self.ritaglia, False
        if self.ritaglia:
            self.strumento, self.zoom = None, 1.0
        self.segna()
        self.rifai()

    def vedi_originale(self):
        self.originale = not self.originale
        self.segna()
        self.rifai()

    def usa(self, s):
        self.strumento, self.fonte, self.scarto = None if self.strumento == s else s, None, None
        if self.strumento:
            prima, self.originale, self.ritaglia = (self.originale, self.ritaglia), False, False
            if any(prima):
                self.rifai()
        self.segna()
        self.tela.update()

    def lente(self):
        if not self.ritaglia:
            self.tela.ingrandisci(1 if self.zoom > 1 else 3)
            self.segna()

    # Correzioni locali

    def scegli_fonte(self, p):
        self.fonte, self.scarto = p, None
        self.segna()

    def comincia(self, p):
        """Comincia un tratto. Falso se lì intorno non c'è niente da copiare, o niente di rosso."""
        if self.base is None:
            return False
        if self.strumento == "occhio":
            if not tocchi.ce_pupilla_rossa(self.base, p, self.raggio):
                return False
            t = Tocco("occhio", (p,), self.raggio)
        elif self.fonte:
            self.scarto = self.scarto or (self.fonte[0] - p[0], self.fonte[1] - p[1])
            t = Tocco("timbro", (p,), self.raggio, self.scarto)
        else:
            s = tocchi.vicino(self.base, p, self.raggio)
            if s is None:
                return False
            t = Tocco("timbro", (p,), self.raggio, s, True)
        self.chiave = ""
        self.cambia("tocco", self.r.con(tocchi=self.r.tocchi + (t,)))
        return True

    def prosegui(self, p):
        t, (W, H) = self.r.tocchi[-1], self.misura
        u = t.punti[-1]
        if t.tipo == "timbro" and math.hypot((p[0] - u[0]) * W, (p[1] - u[1]) * H) > max(1, self.raggio * 0.15 * max(W, H)):
            self.quando = time.monotonic()   # tutto il tratto è un solo passo da annullare
            self.cambia("tocco", self.r.con(tocchi=self.r.tocchi[:-1] + (tocchi.prosegui(t, p),)))

    # --- Anteprima

    def rifai(self):
        if self.base is None or self.chiuso:
            return
        if self.in_corso:
            self.da_rifare = True
            return
        self.in_corso = True
        r, ritaglia = Ritocco() if self.originale else self.r, not self.ritaglia

        def poi(i, e):
            self.in_corso = False
            if self.chiuso:
                self.cotte = {}
                return
            if i is not None:
                self.immagine = i
                self.tela.nuova()
            if self.da_rifare:
                self.da_rifare = False
                self.rifai()
        immagini.fuori(lambda: self.dipingi(r, ritaglia), poi)

    def dipingi(self, r, ritaglia):
        """Fuori dal filo principale, una alla volta. Ciò che non è cambiato resta pronto dal giro prima."""
        def pronta(nome, chiave, f):
            k = self.cotte.get(nome)
            if k is None or k[0] != chiave:
                self.cotte[nome] = k = (chiave, f())
            return k[1]

        def prime():
            """I tocchi già finiti: a ogni movimento si rifà solo l'ultimo."""
            k, v = self.cotte.get("prime"), r.tocchi[:-1]
            if k and len(k[0]) < len(v) and v[:len(k[0])] == k[0]:
                return tocchi.applica(v[len(k[0]):], k[1])
            return tocchi.applica(v, self.base)
        a = pronta("tocchi", r.tocchi, lambda: tocchi.applica(r.tocchi[-1:], pronta("prime", r.tocchi[:-1], prime))) if r.tocchi else self.base
        a = pronta("forma", (r.tocchi, r.quarti, r.specchio, r.angolo, r.taglio if ritaglia else None), lambda: ritocco.forma(a, r, ritaglia))
        return ritocco.immagine(ritocco.rifinisci(a, r, self.scala, ritaglia), self.icc, schermo=True)

    # --- Salvare e chiudere

    def scegli_opzione(self, **k):
        from dataclasses import replace
        self.opzioni = replace(self.opzioni, **k)
        self.f.imp.scrivi(copia=self.opzioni.dizionario())

    def salva(self):
        if self.salvando or self.base is None:
            return
        r, o, x = self.r, self.opzioni, self.foto
        if r.firma and not r.firma.vuota and not r.firma.pronta:
            return self.di("Non trovo più il logo della filigrana.")
        if r.firma and r.firma.vuota and r.con(firma=None).neutro:
            return self.di("Scrivi il testo della filigrana, o scegli un logo.")
        if r.neutro and (not o.formato or o.formato == uscita.tipo(x.nome, "")) and o.conserva:
            return self.di("Non hai ancora cambiato niente.")
        self.salvando = True
        self.segna()
        cartella = None if sorgente.in_cassa(x.percorso) else os.path.dirname(x.percorso)
        if r.solo_colori != Ritocco():
            self.f.ultimi_colori = r.solo_colori

        def fai():
            return uscita.copia(x.percorso, cartella, uscita.libero(cartella, os.path.splitext(x.nome)[0] + " ritocco", uscita.tipo(x.nome, o.formato)), r, o)

        def poi(p, e):
            self.salvando = False
            detto = f"La copia {e}." if isinstance(e, uscita.ErroreCopia) else "Non sono riuscito a salvare la copia." if e else f"Copia salvata nella cassaforte: {os.path.basename(p)}" if cartella is None else f"Copia salvata: {os.path.basename(p)}"
            if p:
                self.salvato, self.ultima = r, p
                self.f.nata(p)
            if self.chiuso:
                return self.f.di(detto)
            self.segna()
            self.di(detto)
        immagini.fuori(fai, poi)

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if isinstance(self.focusWidget(), QLineEdit):
            if k in (K.Key_Escape, K.Key_Return, K.Key_Enter):
                self.setFocus()
            return
        if e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            return
        if k == K.Key_Escape:
            if self.ritaglia:
                self.apri_ritaglio()
            elif self.strumento:
                self.usa(self.strumento)
            else:
                self.close()
        elif k in (K.Key_Return, K.Key_Enter) and self.ritaglia or k == K.Key_T:
            self.apri_ritaglio()
        elif k == K.Key_Space:
            self.vedi_originale()
        elif k == K.Key_Z:
            self.lente()
        elif k == K.Key_R:
            self.ruota()
        elif k == K.Key_S:
            self.usa("timbro")
        elif k == K.Key_O:
            self.usa("occhio")
        elif k == K.Key_N:
            self.f.copri()
        elif k in (K.Key_Plus, K.Key_Equal, K.Key_Minus):
            self.tela.ingrandisci(self.zoom * (0.8 if k == K.Key_Minus else 1.25))
            self.segna()

    def chiudi_subito(self):
        """Senza domande: la cassaforte o la cartella privata si sono chiuse."""
        self.subito = True
        self.close()

    def closeEvent(self, e):
        if not self.chiuso and not self.subito and self.da_salvare and not self.salvando:
            if not self.f.domanda("Ritocco", "Chiudere senza salvare?", f"Le modifiche a «{self.foto.nome}» andranno perse. L'originale resta com'è.", "Chiudi senza salvare", attento=True):
                return e.ignore()
        e.accept()
        if self.chiuso:
            return
        self.chiuso = True
        self.immagine, self.base, self.tela.pronta, self.cotte = None, None, None, {}
        self.f.banco = None
        self.f.tornato_da_ritocco(self.ultima, self.subito)
        self.deleteLater()
