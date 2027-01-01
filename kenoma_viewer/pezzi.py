# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""I mattoncini dell'interfaccia: riquadri, pulsanti con icone disegnate qui, stelle, avvisi."""
import math
import os

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget

RISORSE = os.path.join(os.path.dirname(__file__), "risorse")


def _icona(nome, p):
    """Disegna su un quadrato di 24 punti."""
    L, R, E = (lambda *q: p.drawPolyline(QPolygonF([QPointF(*x) for x in q]))), (lambda x, y, w, h, r=2.5: p.drawRoundedRect(QRectF(x, y, w, h), r, r)), (lambda x, y, r: p.drawEllipse(QPointF(x, y), r, r))
    if nome == "colonna":
        R(3, 5, 18, 14); L((9, 5), (9, 19))
    elif nome == "cartella":
        L((3, 18), (3, 6), (9, 6), (11, 8.5), (21, 8.5), (21, 18), (3, 18))
    elif nome == "intero":
        L((14, 4), (20, 4), (20, 10)); L((20, 4), (13.5, 10.5)); L((10, 20), (4, 20), (4, 14)); L((4, 20), (10.5, 13.5))
    elif nome == "cestino":
        L((4, 6.5), (20, 6.5)); L((9, 6.5), (9, 4), (15, 4), (15, 6.5)); L((6, 6.5), (7, 20), (17, 20), (18, 6.5)); L((10, 10), (10.4, 16.5)); L((14, 10), (13.6, 16.5))
    elif nome == "info":
        E(12, 12, 8.5); L((12, 11), (12, 16.5)); p.drawPoint(QPointF(12, 7.8))
    elif nome == "colori":
        E(12, 12, 8.5); [p.drawPoint(QPointF(*q)) for q in ((8.3, 10), (12, 7.6), (15.7, 10), (8.8, 14.4))]
    elif nome == "sinistra":
        L((14.5, 5), (8, 12), (14.5, 19))
    elif nome == "destra":
        L((9.5, 5), (16, 12), (9.5, 19))
    elif nome == "chiudi":
        L((6, 6), (18, 18)); L((18, 6), (6, 18))
    elif nome in ("meno", "piu", "reale"):
        E(10.5, 10.5, 6.5); L((15.3, 15.3), (20.5, 20.5))
        if nome != "reale":
            L((7.8, 10.5), (13.2, 10.5))
        if nome == "piu":
            L((10.5, 7.8), (10.5, 13.2))
        if nome == "reale":
            L((9.4, 8.6), (10.8, 7.6), (10.8, 13.4))
    elif nome == "copia":
        R(8, 8, 12, 12); L((16, 8), (16, 4), (4, 4), (4, 16), (8, 16))
    elif nome == "pausa":
        L((9, 5.5), (9, 18.5)); L((15, 5.5), (15, 18.5))
    elif nome == "riprendi":
        L((8, 5), (18.5, 12), (8, 19), (8, 5))
    elif nome == "slideshow":
        R(3, 5, 18, 14); L((10, 9), (15, 12), (10, 15), (10, 9))
    elif nome == "musica":
        L((9, 17), (9, 5.5), (18, 4), (18, 15)); E(6.8, 17, 2.2); E(15.8, 15, 2.2)
    elif nome == "filtri":
        L((3.5, 7), (20.5, 7)); L((7, 12), (17, 12)); L((10, 17), (14, 17))
    elif nome == "confronta":
        R(3, 5, 8, 14); R(13, 5, 8, 14)
    elif nome == "doppioni":
        R(4, 4, 11, 11); R(9, 9, 11, 11)
    elif nome == "lucchetto":
        R(5, 11, 14, 9); p.drawArc(QRectF(8, 4, 8, 14), 0, 180 * 16); L((12, 14.5), (12, 16.5))
    elif nome == "aperto":
        R(5, 11, 14, 9); p.drawArc(QRectF(8, 3, 8, 14), 20 * 16, 160 * 16); L((12, 14.5), (12, 16.5))
    elif nome == "scudo":
        L((12, 3.5), (19, 6), (19, 12), (16.5, 17), (12, 20.5), (7.5, 17), (5, 12), (5, 6), (12, 3.5)); L((9, 11.8), (11.3, 14), (15.2, 9.6))
    elif nome == "nascondi":
        p.drawArc(QRectF(2.5, 6.5, 19, 15), 30 * 16, 120 * 16); p.drawArc(QRectF(2.5, 2.5, 19, 15), 210 * 16, 120 * 16); E(12, 12, 2.6); L((5, 19.5), (19, 4.5))
    elif nome == "aggiungi":
        L((12, 5), (12, 19)); L((5, 12), (19, 12))
    elif nome == "ritocca":
        L((4.5, 19.5), (5.5, 15), (15.5, 5), (19, 8.5), (9, 18.5), (4.5, 19.5)); L((13, 7.5), (16.5, 11))
    elif nome == "serie":
        L((12, 3.5), (21, 8), (12, 12.5), (3, 8), (12, 3.5)); L((3, 12.2), (12, 16.7), (21, 12.2)); L((3, 16.2), (12, 20.7), (21, 16.2))
    elif nome == "stampa":
        L((7, 9), (7, 4), (17, 4), (17, 9)); R(3.5, 9, 17, 8); R(7, 14, 10, 6.5, 1); p.drawPoint(QPointF(17.3, 11.8))
    elif nome in ("annulla", "ripeti"):
        v = -1 if nome == "ripeti" else 1
        x = lambda q: 12 + v * (q - 12)
        L((x(8), 4.5), (x(3.8), 8.7), (x(8), 12.9)); L((x(3.8), 8.7), (x(14), 8.7)); p.drawArc(QRectF(x(14) - 5.3, 8.7, 10.6, 10.6), 90 * 16, -180 * 16 * v); L((x(14), 19.3), (x(8), 19.3))
    elif nome in ("gira_s", "gira_d"):
        v = -1 if nome == "gira_d" else 1
        x = lambda q: 12 + v * (q - 12)
        p.drawArc(QRectF(5, 5.5, 14, 14), (135 if v > 0 else 45) * 16, 270 * 16 * v); L((x(7.2), 3.2), (x(7), 7.6), (x(11.4), 7.8))
    elif nome == "specchia":
        L((12, 3.5), (12, 20.5)); L((9, 7), (9, 17), (3.5, 17), (9, 7)); L((15, 7), (15, 17), (20.5, 17), (15, 7))
    elif nome == "ritaglia":
        L((7, 3), (7, 17), (21, 17)); L((3, 7), (17, 7), (17, 21))
    elif nome == "timbro":
        E(12, 6.5, 3.2); L((10.5, 9.5), (9.8, 14)); L((13.5, 9.5), (14.2, 14)); R(5, 14, 14, 4, 1.5); L((6, 21), (18, 21))
    elif nome == "occhio":
        p.drawArc(QRectF(2.5, 6.5, 19, 15), 30 * 16, 120 * 16); p.drawArc(QRectF(2.5, 2.5, 19, 15), 210 * 16, 120 * 16); E(12, 12, 2.6)
    elif nome == "bacchetta":
        L((4, 20), (14, 10)); L((17, 3), (17, 7)); L((15, 5), (19, 5)); L((20, 10), (20, 13)); L((18.5, 11.5), (21.5, 11.5)); L((10, 4), (10, 6.6)); L((8.7, 5.3), (11.3, 5.3))
    elif nome == "mezzo":
        E(12, 12, 8.5); L((12, 3.5), (12, 20.5)); [L((12, y), (12 + (72.2 - (y - 12) ** 2) ** 0.5, y)) for y in (6.5, 9.2, 12, 14.8, 17.5)]
    elif nome == "salva":
        L((12, 4), (12, 15)); L((7.5, 10.8), (12, 15.3), (16.5, 10.8)); L((4.5, 15.5), (4.5, 20), (19.5, 20), (19.5, 15.5))
    elif nome == "ferma":
        R(6.5, 6.5, 11, 11)
    elif nome == "film":
        R(3, 5, 18, 14); L((7.5, 5), (7.5, 19)); L((16.5, 5), (16.5, 19)); L((7.5, 12), (16.5, 12)); L((3, 9.7), (7.5, 9.7)); L((3, 14.3), (7.5, 14.3)); L((16.5, 9.7), (21, 9.7)); L((16.5, 14.3), (21, 14.3))
    elif nome == "foglio":
        L((14, 3.5), (6, 3.5), (6, 20.5), (18, 20.5), (18, 7.5), (14, 3.5), (14, 7.5), (18, 7.5))


def icona(nome, colore, lato=20):
    v = QIcon()
    for k in (1, 2):
        m = QPixmap(lato * k, lato * k)
        m.setDevicePixelRatio(k)
        m.fill(Qt.GlobalColor.transparent)
        p = QPainter(m)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(lato / 24, lato / 24)
        p.setPen(QPen(QColor(colore), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        _icona(nome, p)
        p.end()
        v.addPixmap(m)
    return v


def sfocata(m):
    """Solo macchie di colore: dalla miniatura non si riconosce più niente."""
    return m.scaled(12, 12, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def pallino(colore, lato=16):
    m = QPixmap(lato * 2, lato * 2)
    m.setDevicePixelRatio(2)
    m.fill(Qt.GlobalColor.transparent)
    p = QPainter(m)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(colore))
    p.drawEllipse(QRectF(lato / 2 - 5, lato / 2 - 5, 10, 10))
    p.end()
    return QIcon(m)


class Scelta(QCheckBox):
    """Un interruttore con la sua scritta."""
    tema = None

    def __init__(self, s, acceso=False, aiuto=None):
        super().__init__(s)
        self.setChecked(acceso)
        self.setToolTip(aiuto or "")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 54, 28)

    minimumSizeHint = sizeHint

    def hitButton(self, q):
        return self.rect().contains(q)

    def paintEvent(self, e):
        t = self.tema
        if t is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(t.ink))
        p.drawText(self.rect().adjusted(0, 0, -44, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        r, si = QRectF(self.width() - 39, self.height() / 2 - 10, 36, 20), self.isChecked()
        p.setPen(QPen(QColor(t.accT if self.hasFocus() else t.acc if si else t.dim), 1.5))
        p.setBrush(QColor(t.acc if si else t.alto))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.accInk if si else t.ink))
        p.drawEllipse(QPointF(r.right() - 10 if si else r.left() + 10, r.center().y()), 6, 6)


def dopo(padre, ms, fai):
    """Chiama `fai` fra un po', se `padre` esiste ancora. (QTimer.singleShot con un padre in PyQt6 non c'è.)"""
    t = QTimer(padre, singleShot=True, interval=ms)
    t.timeout.connect(fai)
    t.timeout.connect(t.deleteLater)
    t.start()


def larghi(m):
    """I pulsanti di una domanda larghi quanto la loro scritta: da soli, con questo stile, la tagliano."""
    for b in m.buttons():
        b.ensurePolished()
        b.setStyleSheet(f"min-width: {max(70, b.fontMetrics().horizontalAdvance(b.text()) + 8)}px;")


def apri_cartella(p, di):
    """Apre una cartella nel gestore dei file; se sul PC non c'è modo di farlo, lo dice."""
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(p)):
        di("Non riesco ad aprire il gestore dei file.")


class Tasto(QToolButton):
    def __init__(self, segno=None, scritta=None, aiuto=None, fai=None, pieno=False, padre=None):
        super().__init__(padre)
        self.segno, self.pieno = segno, pieno
        self.setAutoRaise(True)
        self.setProperty("pieno", pieno)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setIconSize(QSize(20, 20))
        if scritta:
            self.setText("  " + scritta if segno else scritta)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon if segno and scritta else Qt.ToolButtonStyle.ToolButtonTextOnly if scritta else Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setToolTip(aiuto or "")
        self.setAccessibleName(scritta or aiuto or "")
        if fai:
            self.clicked.connect(lambda *_: fai())

    def sizeHint(self):
        return super().sizeHint() + QSize((6 if self.objectName() == "stretto" else 16) if self.text() and self.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonIconOnly else 0, 0)   # con lo stile il testo verrebbe tagliato

    def minimumSizeHint(self):
        return self.sizeHint()

    def colora(self, t):
        if self.segno:
            self.setIcon(icona(self.segno, t.accInk if self.pieno else t.accT if self.isChecked() else t.ink))


def stella(cx, cy, r):
    s = QPainterPath()
    for i in range(10):
        a, q = -math.pi / 2 + i * math.pi / 5, r if i % 2 == 0 else r * 0.46
        x = QPointF(cx + q * math.cos(a), cy + q * math.sin(a))
        s.lineTo(x) if i else s.moveTo(x)
    s.closeSubpath()
    return s


class Stelle(QWidget):
    scelto = pyqtSignal(int)

    def __init__(self, padre=None):
        super().__init__(padre)
        self.voto, self.tema, self.sopra = 0, None, 0
        self.setFixedSize(130, 26)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mostra(0)

    def mostra(self, n):
        self.voto = n
        self.setAccessibleName(f"{n} stelle su 5")
        self.setToolTip("Clicca per dare le stelle (tasti da 0 a 5)")
        self.update()

    def _quale(self, e):
        return min(5, max(1, int(e.position().x() // 26) + 1))

    def mouseMoveEvent(self, e):
        self.sopra = self._quale(e)
        self.update()

    def leaveEvent(self, e):
        self.sopra = 0
        self.update()

    def mousePressEvent(self, e):
        n = self._quale(e)
        self.scelto.emit(0 if n == self.voto else n)

    def paintEvent(self, e):
        if not self.tema:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i in range(5):
            piena = i < self.voto
            p.setPen(QPen(QColor(self.tema.accT if piena or i < self.sopra else self.tema.dim), 1.5))
            p.setBrush(QColor(self.tema.accT) if piena else Qt.BrushStyle.NoBrush)
            p.drawPath(stella(13 + i * 26, 13.5, 9))


class Riquadro(QWidget):
    """Un riquadro arrotondato: vetro allineato allo sfondo della finestra, oppure colore pieno."""

    def __init__(self, finestra, padre=None, pieno=False):
        super().__init__(padre or finestra)
        self.f, self.pieno = finestra, pieno

    def paintEvent(self, e):
        t = self.f.tema
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = QPainterPath()
        s.addRoundedRect(QRectF(self.rect()), t.r, t.r)
        v = None if self.pieno else self.f.vetro_grande()
        if v is None:
            p.fillPath(s, QColor(t.pan))
        else:
            p.setClipPath(s)
            p.drawPixmap(-self.mapTo(self.f, QPoint(0, 0)), v)
        if self.pieno:
            p.setClipping(False)
            p.setPen(QColor(t.riga))
            p.drawPath(s)


class Pannello(Riquadro):
    """Un riquadro che si apre sopra la finestra, a destra; se è più alto della finestra, scorre."""

    def __init__(self, finestra, titolo, chiudi):
        super().__init__(finestra, pieno=True)
        self.setFixedWidth(352)
        self.corpo = QWidget()
        self.v = QVBoxLayout(self.corpo)
        self.v.setContentsMargins(0, 0, 12, 0)
        self.v.setSpacing(10)
        self.area = QScrollArea(widgetResizable=True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setWidget(self.corpo)
        self.massimo, self.rifa = 0, QTimer(self, singleShot=True, interval=0)
        self.rifa.timeout.connect(lambda: self.massimo and self.alto(self.massimo))
        self.corpo.installEventFilter(self)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 8, 18)
        v.setSpacing(10)
        x = riga(scritta(titolo, "titolo"), None, Tasto("chiudi", None, "Chiudi (Esc)", chiudi))
        x.setContentsMargins(0, 0, 10, 0)
        v.addLayout(x)
        v.addWidget(self.area, 1)
        self.hide()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.LayoutRequest:   # dentro è cambiato qualcosa: l'altezza va rimisurata
            self.rifa.start()
        return super().eventFilter(o, e)

    def alto(self, massimo):
        self.massimo = massimo
        self.v.activate()
        w = 352 - 18 - 8 - self.area.verticalScrollBar().sizeHint().width()
        h = self.v.totalHeightForWidth(w) if self.v.hasHeightForWidth() else self.v.sizeHint().height()
        if self.corpo.minimumHeight() != h:
            self.corpo.setMinimumHeight(h)   # se non ci sta scorre, non si schiaccia
        self.setFixedHeight(min(massimo, h + 84))


class Domanda(QDialog):
    """Chiede una o più password in una finestrella. `va` riceve ciò che è scritto e dice che cosa non va, o nulla."""

    def __init__(self, padre, tema, titolo, detto, campi, pulsante, va):
        super().__init__(padre)
        self.va, self.errori = va, 0
        self.setWindowTitle(titolo)
        self.setStyleSheet(stile(tema))
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 20, 22, 18)
        v.setSpacing(10)
        v.addWidget(scritta(detto, None, True))
        self.campi = []
        for n in campi:
            c = QLineEdit(accessibleName=n, echoMode=QLineEdit.EchoMode.Password)
            v.addWidget(scritta(n, "forte"))
            v.addWidget(c)
            self.campi.append(c)
        self.male = scritta("", "accento", True)
        v.addWidget(self.male)
        self.si, no = QPushButton(pulsante, default=True), QPushButton("Annulla", autoDefault=False)
        self.si.clicked.connect(self.conferma)
        no.clicked.connect(self.reject)
        v.addLayout(riga(None, no, self.si))
        self.setMinimumWidth(400)
        self.finished.connect(lambda *_: [c.clear() for c in self.campi])
        self.campi[0].setFocus()

    def conferma(self):
        s = self.va(*(c.text() for c in self.campi))
        if not s:
            return self.accept()
        self.errori += 1
        self.male.setText(s)
        self.campi[0].setFocus()
        self.campi[0].selectAll()
        if self.errori % 3 == 0:   # chi va a caso deve aspettare
            self.si.setEnabled(False)
            self.male.setText("Troppi tentativi: aspetta 10 secondi.")
            dopo(self, 10_000, self.riprova)

    def riprova(self):
        self.si.setEnabled(True)
        self.male.setText("Puoi riprovare.")


class Avviso(QLabel):
    def __init__(self, padre):
        super().__init__(padre)
        self.setObjectName("avviso")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.timer = QTimer(self, singleShot=True, timeout=self.hide)
        self.hide()

    def di(self, s):
        self.setText(s)
        self.adjustSize()
        g = self.parentWidget()
        self.move((g.width() - self.width()) // 2, g.height() - self.height() - 58)
        self.show()
        self.raise_()
        self.timer.start(3500)


class Titolo(QLabel):
    """Un titolo che, se non ci sta, si accorcia con i puntini."""

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideMiddle, self.width()))


def scritta(s="", tono=None, a_capo=False, scegli=False):
    r = QLabel(s)
    r.setTextFormat(Qt.TextFormat.PlainText)   # ciò che è scritto nei file non diventa mai HTML
    if tono:
        r.setObjectName(tono)
    r.setWordWrap(a_capo)
    if scegli:
        r.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return r


def riga(*v, stacco=6):
    x = QHBoxLayout()
    x.setContentsMargins(0, 0, 0, 0)
    x.setSpacing(stacco)
    for w in v:
        x.addStretch(1) if w is None else x.addWidget(w)
    return x


def stile(t):
    r = max(0, min(14, int(t.r * 0.7)))
    return f"""
    QWidget {{ color: {t.ink}; font-size: 14px; }}
    QToolTip {{ background: {t.alto}; color: {t.ink}; border: 1px solid {t.riga}; padding: 4px; }}
    QLabel#titolo {{ font-size: 20px; font-weight: bold; }}
    QLabel#capo {{ font-size: 13px; font-weight: 600; color: {t.dim}; }}
    QLabel#dim {{ font-size: 13px; color: {t.dim}; }}
    QLabel#forte {{ font-weight: 600; }}
    QLabel#accento {{ color: {t.accT}; }}
    QLabel#riquadro {{ background: {t.alto}; border-radius: {r}px; padding: 12px; }}
    QLabel#chiave {{ background: {t.alto}; border-radius: {r}px; padding: 9px 4px; font-family: monospace; font-size: 19px; font-weight: bold; }}
    QRadioButton {{ spacing: 8px; }}
    QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 9px; border: 2px solid {t.dim}; }}
    QRadioButton::indicator:checked {{ background: {t.acc}; border-color: {t.accT}; }}
    QLabel#avviso {{ background: {t.alto}; border: 1px solid {t.riga}; border-radius: {r}px; padding: 10px 18px; }}
    QToolButton {{ background: transparent; border: none; border-radius: {r}px; padding: 7px 9px; }}
    QToolButton:hover {{ background: {t.alto}; }}
    QToolButton:checked {{ background: {t.sel}; color: {t.accT}; font-weight: 600; }}
    QToolButton:disabled {{ color: {t.riga}; }}
    QToolButton#posto {{ background: {t.alto}; border-radius: 5px; padding: 0; }}
    QToolButton#posto:checked {{ background: {t.acc}; }}
    QToolButton:focus {{ border: 1px solid {t.accT}; padding: 6px 8px; }}
    QToolButton#stretto {{ padding: 7px 5px; }}
    QToolButton#stretto:focus {{ padding: 6px 4px; }}
    QToolButton[pieno="true"] {{ background: {t.acc}; color: {t.accInk}; font-weight: 600; padding: 7px 15px; }}
    QLineEdit {{ background: {t.alto}; border: 1px solid transparent; border-radius: {r}px; padding: 6px 10px; selection-background-color: {t.acc}; selection-color: {t.accInk}; }}
    QLineEdit:focus {{ border-color: {t.accT}; }}
    QComboBox {{ background: {t.alto}; border: none; border-radius: {r}px; padding: 6px 10px; }}
    QComboBox::drop-down {{ border: none; width: 18px; }}
    QComboBox QAbstractItemView, QMenu {{ background: {t.pan}; border: 1px solid {t.riga}; selection-background-color: {t.sel}; selection-color: {t.ink}; }}
    QMenu::item {{ padding: 6px 22px; }}
    QMenu::separator {{ height: 1px; background: {t.riga}; margin: 4px 8px; }}
    QMenu::item:selected {{ background: {t.sel}; }}
    QProgressBar {{ background: {t.riga}; border: none; border-radius: 3px; }}
    QProgressBar::chunk {{ background: {t.acc}; border-radius: 3px; }}
    QListWidget::item {{ padding: 5px 4px; border-radius: {r}px; }}
    QListWidget::item:hover {{ background: {t.alto}; }}
    QListWidget::item:selected {{ background: {t.sel}; color: {t.accT}; }}
    QTreeWidget, QListView, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; outline: none; }}
    QTreeWidget {{ selection-background-color: transparent; show-decoration-selected: 0; }}
    QTreeWidget::item {{ padding: 6px 4px; border-radius: {r}px; }}
    QTreeWidget::item:hover {{ background: {t.alto}; }}
    QTreeWidget::item:selected {{ background: {t.sel}; color: {t.accT}; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t.riga}; border-radius: 4px; min-height: 36px; margin: 1px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QScrollBar:horizontal {{ height: 0; }}
    QSlider::groove:horizontal {{ background: {t.riga}; height: 4px; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {t.acc}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: {t.ink}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
    QSlider::handle:horizontal:focus {{ background: {t.accT}; }}
    QDialog, QMessageBox {{ background: {t.pan}; }}
    QDialog QPushButton {{ background: {t.alto}; border: 1px solid {t.riga}; border-radius: {r}px; padding: 7px 16px; min-width: 70px; }}
    QDialogButtonBox {{ dialogbuttonbox-buttons-have-icons: 0; }}
    QDialog QPushButton:default {{ background: {t.acc}; color: {t.accInk}; border-color: {t.acc}; }}
    QDialog QAbstractItemView, QDialog QAbstractSpinBox {{ background: {t.alto}; color: {t.ink}; border: 1px solid {t.riga}; selection-background-color: {t.sel}; selection-color: {t.ink}; }}
    QDialog QAbstractItemView::item {{ color: {t.ink}; }}
    QDialog QAbstractItemView::item:selected {{ background: {t.sel}; color: {t.accT}; }}
    QDialog QHeaderView::section {{ background: {t.pan}; color: {t.dim}; border: none; padding: 5px 8px; }}
    QSplitter::handle {{ background: transparent; }}
    """
