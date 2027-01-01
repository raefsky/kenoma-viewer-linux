# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""La finestra dei doppioni."""
import os

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QProgressBar, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from . import doppioni, immagini
from .pezzi import Avviso, Riquadro, Scelta, Tasto, riga, scritta, sfocata

LARGA, ALTA, FOTO_ALTA = 206, 246, 150


class Carta(QWidget):
    premuta = pyqtSignal()

    def __init__(self, d, v, prima):
        super().__init__()
        self.d, self.v, self.prima = d, v, prima
        self.setFixedSize(LARGA, ALTA)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(v.id)
        self.nomina()

    @property
    def via(self):
        return self.v.id in self.d.r.segnate

    def nomina(self):
        self.setAccessibleName(f"{self.v.foto.nome}, {'da togliere' if self.via else 'consigliata' if self.prima else 'resta'}")

    def premi(self):
        if not self.d.r.segna(self.v.id):
            self.d.di("Una foto del gruppo deve restare.")
        self.d.segni()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.premi()

    def keyPressEvent(self, e):
        self.premi() if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter) else e.ignore()

    def paintEvent(self, e):
        p, t, x, via = QPainter(self), self.d.tema, self.v.foto, self.via
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        s = QPainterPath()
        s.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), t.r * 0.8, t.r * 0.8)
        p.fillPath(s, QColor(t.sel if via else t.pan))
        if self.hasFocus():
            p.setPen(QPen(QColor(t.accT), 1.5))
            p.drawPath(s)
        m = self.d.f.lettore.miniatura(x, 512)
        if m:
            m = sfocata(m) if self.d.f.privacy["sfocate"] and not self.underMouse() else m
            q = m.size().scaled(LARGA - 18, FOTO_ALTA, Qt.AspectRatioMode.KeepAspectRatio)
            a = QRectF((LARGA - q.width()) / 2, 9 + (FOTO_ALTA - q.height()) / 2, q.width(), q.height())
            p.setOpacity(0.4 if via else 1)
            p.drawPixmap(a, m, QRectF(m.rect()))
            p.setOpacity(1)
        if via:
            c = QRectF(LARGA - 38, 12, 26, 26)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#c8362f"))
            p.drawEllipse(c)
            p.setPen(QPen(QColor("white"), 2.4))
            p.drawLine(c.topLeft() + (c.center() - c.topLeft()) * 0.62, c.bottomRight() - (c.bottomRight() - c.center()) * 0.62)
            p.drawLine(c.topRight() + (c.center() - c.topRight()) * 0.62, c.bottomLeft() - (c.bottomLeft() - c.center()) * 0.62)
        F, g = p.fontMetrics(), LARGA - 20
        extra = "Da togliere" if via else "Consigliata" if self.prima else ""
        note = "  ".join(z for z in (extra, f"★ {self.v.voto}" if self.v.voto else "", "" if not self.v.categorie else "1 categoria" if self.v.categorie == 1 else f"{self.v.categorie} categorie") if z)
        dati = (f"{self.v.misura[0]} × {self.v.misura[1]}, " if self.v.misura[0] else "") + self.d.f.peso(x.peso)
        for i, (z, c) in enumerate(((x.nome, t.ink), (dati, t.dim), (os.path.basename(os.path.dirname(x.percorso)) if self.d.luoghi else "", t.dim), (note, t.accT))):
            p.setPen(QColor(c))
            p.drawText(QRectF(10, FOTO_ALTA + 14 + i * 19, g, 19), Qt.AlignmentFlag.AlignVCenter, F.elidedText(z, Qt.TextElideMode.ElideMiddle, g))


class Flusso(QWidget):
    """Le carte di un gruppo, a capo quando non ci stanno."""

    def __init__(self, carte):
        super().__init__()
        self.carte = carte
        for c in carte:
            c.setParent(self)
        self.setMinimumHeight(ALTA)

    def resizeEvent(self, e):
        n = max(1, (self.width() + 10) // (LARGA + 10))
        for i, c in enumerate(self.carte):
            c.move(i % n * (LARGA + 10), i // n * (ALTA + 10))
        h = -(-len(self.carte) // n) * (ALTA + 10) - 10
        if h != self.minimumHeight():
            self.setFixedHeight(h)


class Doppioni(QWidget):
    PAGINA = 40

    def __init__(self, f):
        super().__init__(f, Qt.WindowType.Window)
        self.f, self.tema, self.r, self.luoghi, self.quanti = f, f.tema, doppioni.Ricerca(), False, self.PAGINA
        self.livello, self.carte, self.chiuso, self.giro = "Quasi uguali", [], False, 0
        self.setWindowTitle("Doppioni — Kenoma Viewer")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        testa, piede = Riquadro(self, self, pieno=True), Riquadro(self, self, pieno=True)
        self.t_livelli = {n: Tasto(None, n, s, lambda n=n: self.scegli_livello(n)) for n, (s, _) in doppioni.LIVELLI.items()}
        for t in self.t_livelli.values():
            t.setCheckable(True)
        self.sotto = Scelta("Anche le sottocartelle")
        self.sotto.setVisible(not f.in_categoria)
        self.sotto.toggled.connect(lambda *_: self.cerca())
        self.spiega = scritta("", "dim", True)
        v = QVBoxLayout(testa)
        v.setContentsMargins(18, 12, 10, 12)
        v.addLayout(riga(scritta("Doppioni", "titolo"), scritta(f.titolo.text(), "dim"), None, Tasto("chiudi", "Chiudi", "Chiudi (Esc)", self.close), stacco=12))
        v.addLayout(riga(*self.t_livelli.values(), None, self.sotto))
        v.addWidget(self.spiega)
        self.detto, self.avanza = scritta("", "dim", True), QProgressBar()
        self.detto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avanza.setTextVisible(False)
        self.avanza.setFixedSize(280, 6)
        vuoto = QWidget()
        v = QVBoxLayout(vuoto)
        v.addStretch(1)
        v.addLayout(riga(None, self.avanza, None))
        v.addWidget(self.detto)
        v.addStretch(1)
        self.area = QScrollArea(widgetResizable=True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pila = QStackedWidget()
        self.pila.addWidget(vuoto)
        self.pila.addWidget(self.area)
        self.t_uguali = Tasto(None, "Segna le copie identiche", "Di ogni foto ne lascia una", lambda: (self.r.segna_identiche(), self.segni()))
        self.t_togli = Tasto(None, "Togli i segni", None, lambda: (self.r.segnate.clear(), self.segni()))
        self.conto = scritta("", "dim")
        self.t_via = Tasto(None, "Sposta nel Cestino…", None, self.cestina, pieno=True)
        x = riga(self.t_uguali, self.t_togli, None, self.conto, self.t_via, stacco=8)
        x.setContentsMargins(10, 8, 10, 8)
        piede.setLayout(x)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(10)
        v.addWidget(testa)
        v.addWidget(self.pila, 1)
        v.addWidget(piede)
        self.avviso = Avviso(self)
        self.setMinimumSize(700, 480)
        self.resize(f.size())
        self.orologio = QTimer(self, interval=100, timeout=self.passo)
        f.lettore.pronta.connect(self.arrivata)
        self.vesti()
        self.cerca()

    def vetro_grande(self):
        return None

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(self.tema.bg))

    def vesti(self):
        for b in self.findChildren(Tasto):
            b.colora(self.tema)
        self.sotto.tema = self.tema

    def di(self, s):
        self.avviso.di(s)

    def arrivata(self, p):
        for c in self.carte:
            if c.v.id == p:
                c.update()

    def segna_livello(self):
        for n, t in self.t_livelli.items():
            t.setChecked(n == self.livello)
        self.spiega.setText(doppioni.LIVELLI[self.livello][0])

    def scegli_livello(self, n):
        self.livello = n
        self.segna_livello()
        if not self.orologio.isActive():
            self.raggruppa()

    # --- Ricerca

    def cerca(self):
        self.r.chiusa = True
        r = self.r = doppioni.Ricerca()
        self.luoghi = self.sotto.isChecked() or self.f.in_categoria
        self.segna_livello()
        self.mostra()
        self.orologio.start()
        self.passo()
        radice, foto, est = self.f.cartella if self.sotto.isChecked() else None, list(self.f.tutte), self.f.est

        def poi(_, e):
            if r is self.r and not self.chiuso:
                self.orologio.stop()
                if e:
                    r.problema = "Non riesco a leggere questa cartella."
                self.raggruppa()
        immagini.fuori(lambda: r.leggi(foto, radice, est, self.f.blocco.chiusa), poi)

    def passo(self):
        self.pila.setCurrentIndex(0)
        self.avanza.show()
        self.avanza.setMaximum(max(1, self.r.totale))
        self.avanza.setValue(self.r.fatti)
        self.detto.setText(f"Confronto le foto: {self.r.fatti} di {self.r.totale}" if self.r.totale else "Cerco le foto…")

    def raggruppa(self):
        self.giro += 1
        g, r, n = self.giro, self.r, self.livello

        def poi(v, e):
            if g == self.giro and r is self.r and not self.chiuso:
                r.gruppi, r.segnate, self.quanti = v or [], set(), self.PAGINA   # un segno messo in un altro elenco non vale qui
                self.mostra()
        immagini.fuori(lambda: doppioni.gruppi(r.voci, n, lambda: r.chiusa), poi)

    # --- Elenco

    def saltate(self):
        n = self.r.saltate
        return "" if not n else "1 foto non si è potuta leggere." if n == 1 else f"{n} foto non si sono potute leggere."

    def mostra(self):
        r, self.carte = self.r, []
        campo = QWidget()
        v = QVBoxLayout(campo)
        v.setContentsMargins(6, 4, 12, 8)
        v.setSpacing(8)
        if r.gruppi:
            v.addWidget(scritta(("1 gruppo" if len(r.gruppi) == 1 else f"{len(r.gruppi)} gruppi") + (". " + self.saltate() if r.saltate else ""), "capo"))
        for g in r.gruppi[:self.quanti]:
            uguali = g[0].firma and all(x.firma == g[0].firma for x in g)
            nome = f"{len(g)} file identici" if uguali else f"{len(g)} foto " + ("simili" if self.livello == "Simili" else "quasi uguali")
            v.addLayout(riga(scritta(nome, "dim"), None, Tasto("confronta", "Guarda in grande", None, lambda g=g: self.f.confronta([x.foto for x in g[:4]], self)), Tasto(None, "Tieni solo la prima", "Segna tutte le altre del gruppo", lambda g=g: (r.segna_altre(g), self.segni()))))
            c = [Carta(self, x, x is g[0]) for x in g]
            self.carte += c
            v.addWidget(Flusso(c))
        if len(r.gruppi) > self.quanti:
            v.addLayout(riga(None, Tasto(None, f"Mostra altri gruppi ({len(r.gruppi) - self.quanti})", None, self.altri), None))
        v.addStretch(1)
        self.area.setWidget(campo)
        for b in campo.findChildren(Tasto):
            b.colora(self.tema)
        self.pila.setCurrentIndex(1 if r.gruppi else 0)
        self.avanza.hide()
        self.detto.setText(r.problema or " ".join(x for x in (f"Nessun doppione fra {r.totale} foto.", self.saltate()) if x))
        self.segni()

    def altri(self):
        self.quanti += self.PAGINA
        y = self.area.verticalScrollBar().value()
        self.mostra()
        QTimer.singleShot(0, lambda: self.area.verticalScrollBar().setValue(y))

    def segni(self):
        n = len(self.r.segnate)
        self.conto.setText("Clicca le foto da togliere" if not n else ("1 segnata" if n == 1 else f"{n} segnate") + ", " + self.f.peso(self.r.peso))
        self.conto.setVisible(bool(self.r.gruppi))
        self.t_via.setVisible(bool(n))
        self.t_togli.setVisible(bool(n))
        self.t_uguali.setVisible(any(True for _ in self.r.identiche()))
        for c in self.carte:
            c.nomina()
            c.update()

    def cestina(self):
        si, no = self.r.sicure()
        if not si:
            self.r.aggiorna()
            self.mostra()
            return self.di("Quelle foto sono cambiate dopo la ricerca: cerca di nuovo.")
        altro = "Di ogni gruppo resta almeno una foto. Potrai recuperarle dal Cestino." + (f" Altre {no} non si toccano: sono cambiate dopo la ricerca." if no else "")
        if not self.f.chiedi_cestino(si, self, altro):
            return
        si, _ = self.r.sicure()   # la domanda può restare aperta a lungo: si ricontrolla
        if si:
            self.di(self.f.cestina_subito(si))
        self.r.aggiorna()
        self.mostra()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_N:
            self.f.copri()
        elif e.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        e.accept()
        if not self.chiuso:
            self.chiuso = self.r.chiusa = True
            self.orologio.stop()
            self.f.doppioni = None
            self.f.tornato()
            self.deleteLater()
