"""La finestra principale."""
import os

from PyQt6.QtCore import QFile, QFileSystemWatcher, QItemSelectionModel, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PyQt6.QtWidgets import (QAbstractItemView, QColorDialog, QComboBox, QFileDialog, QGridLayout, QLabel, QLineEdit, QMenu, QMessageBox, QScrollArea,
                             QSlider, QSplitter, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import foto as file, immagini, scheda
from .griglia import Disegno, Elenco, Griglia
from .intero import Intero
from .pezzi import RISORSE, Avviso, Riquadro, Stelle, Tasto, Titolo, icona, riga, scritta, stile
from .tema import KENOMA, PRONTE, Colori, Tema, vetro


def copri(img, w, h):
    """Riempie tutta la misura, tagliando ciò che avanza."""
    q = QSize(img.width(), img.height()).scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding)
    m = QPixmap(w, h)
    p = QPainter(m)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(QRect((w - q.width()) // 2, (h - q.height()) // 2, q.width(), q.height()), img)
    p.end()
    return m


class Anteprima(QWidget):
    def __init__(self, f):
        super().__init__()
        self.f = f
        self.setMinimumHeight(150)
        self.setToolTip("Doppio clic: schermo intero")

    def mouseDoubleClickEvent(self, e):
        self.f.apri_intero()

    def paintEvent(self, e):
        x = self.f.scelta
        m = self.f.lettore.miniatura(x, 512) if x else None
        if m:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            q = m.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            p.drawPixmap(QRectF((self.width() - q.width()) / 2, (self.height() - q.height()) / 2, q.width(), q.height()), m, QRectF(m.rect()))


class Centro(Riquadro):
    cambia = None

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.cambia:
            self.cambia(self.width())


class Finestra(QWidget):
    def __init__(self, impostazioni):
        super().__init__()
        self.imp = impostazioni
        self.setWindowTitle("Kenoma Viewer")
        self.setWindowIcon(QIcon(os.path.join(RISORSE, "icona.png")))
        self.setMinimumSize(860, 520)
        self.setAcceptDrops(True)
        self.est = immagini.estensioni()
        self.lettore = immagini.Lettore(self)
        self.cartella, self.tutte, self.foto, self.voti = None, [], [], {}
        self.giro, self.intero, self.attesa, self._vetro = 0, None, None, (None, None)
        self.nomi = self.imp.leggi("nomi", False)
        self.colori = Colori.da(self.imp.leggi("colori", None)) if self.imp.leggi("colori", None) else KENOMA[0]
        self.tema, self.paesaggio, self.vetro_piccolo = Tema(self.colori), None, None
        self.costruisci()
        self.vesti()
        self.guardia = QFileSystemWatcher(self)
        self.calma = QTimer(self, singleShot=True, interval=600, timeout=self.ricarica)
        self.guardia.directoryChanged.connect(lambda *_: self.calma.start())
        self.lettore.pronta.connect(self.arrivata)
        self.scrive = QTimer(self, singleShot=True, interval=500, timeout=lambda: self.imp.scrivi(colori=self.colori.dizionario()))

    # --- Costruzione

    def costruisci(self):
        self.t_colonna = Tasto("colonna", None, "Mostra o nascondi le cartelle (F9)", self.colonna)
        self.t_info = Tasto("info", None, "Informazioni e prompt (I)", self.informazioni)
        self.t_colori = Tasto("colori", "Colori", "Temi e colori (Ctrl+K)", self.pannello_colori)
        for t in (self.t_colonna, self.t_info, self.t_colori):
            t.setCheckable(True)
        barra = Riquadro(self)
        x = riga(self.t_colonna, Tasto("cartella", "Apri cartella", "Apri una cartella (Ctrl+O)", self.scegli_cartella), Tasto("intero", "Schermo intero", "Schermo intero (Invio)", self.apri_intero),
                 Tasto("cestino", None, "Sposta nel Cestino (Canc)", self.cestina), self.t_info, None, self.t_colori, stacco=3)
        x.setContentsMargins(8, 7, 8, 7)
        barra.setLayout(x)

        self.albero = QTreeWidget()
        self.albero.setHeaderHidden(True)
        self.albero.setIndentation(16)
        self.albero.setAccessibleName("Cartelle")
        self.albero.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.albero.itemExpanded.connect(self.espandi)
        self.albero.itemClicked.connect(lambda i, _: self.apri(i.data(0, Qt.ItemDataRole.UserRole)))
        self.albero.itemActivated.connect(lambda i, _: self.apri(i.data(0, Qt.ItemDataRole.UserRole)))
        self.albero.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.albero.customContextMenuRequested.connect(self.menu_cartella)
        su, giu = Riquadro(self), Riquadro(self)
        v = QVBoxLayout(su)
        v.setContentsMargins(10, 12, 10, 10)
        v.addWidget(scritta("Cartelle", "capo"))
        v.addWidget(self.albero)
        self.anteprima, self.nome_ant, self.stelle = Anteprima(self), scritta("", "dim"), Stelle()
        self.nome_ant.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nome_ant.setMinimumWidth(1)
        self.stelle.scelto.connect(self.vota)
        v = QVBoxLayout(giu)
        v.setContentsMargins(10, 10, 10, 10)
        v.addWidget(self.anteprima, 1)
        v.addWidget(self.nome_ant)
        v.addLayout(riga(None, self.stelle, None))
        giu.setFixedHeight(236)
        self.lato = QWidget()
        v = QVBoxLayout(self.lato)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        v.addWidget(su, 1)
        v.addWidget(giu)
        self.lato.setMinimumWidth(190)

        self.titolo = Titolo("Kenoma Viewer", objectName="titolo")
        self.titolo.setMinimumWidth(60)
        self.cerca = QLineEdit(placeholderText="Cerca un nome", clearButtonEnabled=True, accessibleName="Cerca un nome")
        self.cerca.setMinimumWidth(90)
        self.cerca.setMaximumWidth(180)
        self.cerca.textChanged.connect(lambda *_: self.applica())
        self.ordine = QComboBox(accessibleName="Ordine")
        self.ordine.addItems(file.ORDINI)
        self.ordine.setCurrentText(self.imp.leggi("ordine", file.ORDINI[0]))
        self.ordine.currentTextChanged.connect(self.cambia_ordine)
        self.t_nomi = Tasto(None, "Nomi", "Mostra i nomi sotto le miniature", self.cambia_nomi)
        self.t_nomi.setCheckable(True)
        self.t_nomi.setChecked(self.nomi)
        self.grandezza = self.cursore("Grandezza delle miniature", 110, 340, int(self.imp.leggi("lato", 200)), self.cambia_lato, 110)
        self.griglia = Griglia(self)
        self.griglia.lato = self.grandezza.value()
        self.elenco = Elenco(self)
        self.griglia.setModel(self.elenco)
        self.griglia.setItemDelegate(Disegno(self))
        self.griglia.apri.connect(self.apri_intero)
        self.griglia.selectionModel().selectionChanged.connect(lambda *_: self.cambiata_scelta())
        self.griglia.selectionModel().currentChanged.connect(lambda *_: self.cambiata_scelta())
        self.griglia.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.griglia.customContextMenuRequested.connect(self.menu_foto)
        self.logo, self.detto = QLabel(), scritta("", "dim", True)
        self.logo.setPixmap(QPixmap(os.path.join(RISORSE, "logo.png")).scaledToHeight(200, Qt.TransformationMode.SmoothTransformation))
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.t_apri = Tasto("cartella", "Apri cartella", None, self.scegli_cartella, pieno=True)
        vuoto = QWidget()
        v = QVBoxLayout(vuoto)
        v.addStretch(1)
        v.addWidget(self.logo)
        v.addWidget(self.detto)
        v.addLayout(riga(None, self.t_apri, None))
        v.addStretch(1)
        self.pila = QStackedWidget()
        self.pila.addWidget(vuoto)
        self.pila.addWidget(self.griglia)
        centro = self.mezzo = Centro(self)
        centro.cambia = self.stringi
        v = QVBoxLayout(centro)
        v.setContentsMargins(10, 10, 8, 10)
        testa = riga(self.titolo, self.cerca, self.ordine, self.t_nomi, self.grandezza, stacco=8)
        testa.setStretch(0, 1)
        testa.setContentsMargins(6, 0, 6, 0)
        v.addLayout(testa)
        v.addWidget(self.pila, 1)

        self.info = Riquadro(self)
        self.info.setFixedWidth(300)
        self.campo = QWidget()
        self.voci = QVBoxLayout(self.campo)
        self.voci.setContentsMargins(0, 0, 8, 0)
        self.voci.setSpacing(9)
        area = QScrollArea(widgetResizable=True)
        area.setWidget(self.campo)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        v = QVBoxLayout(self.info)
        v.setContentsMargins(16, 14, 8, 14)
        v.addLayout(riga(scritta("Informazioni", "titolo"), None, Tasto("chiudi", None, "Chiudi (I)", self.informazioni)))
        v.addWidget(area, 1)

        self.divisa = QSplitter(childrenCollapsible=False, handleWidth=10)
        for w in (self.lato, centro):
            self.divisa.addWidget(w)
        self.divisa.setStretchFactor(1, 1)
        self.divisa.setSizes([250, 900])
        mezzo = riga(self.divisa, self.info, stacco=10)
        mezzo.setStretch(0, 1)
        fondo = Riquadro(self)
        self.stato, marchio = scritta("", "dim"), QLabel()
        marchio.setPixmap(QPixmap(os.path.join(RISORSE, "fenice.png")).scaledToHeight(16, Qt.TransformationMode.SmoothTransformation))
        x = riga(self.stato, None, marchio, scritta("Kenoma Viewer", "dim"))
        x.setContentsMargins(14, 6, 14, 6)
        fondo.setLayout(x)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(10)
        v.addWidget(barra)
        v.addLayout(mezzo, 1)
        v.addWidget(fondo)
        self.avviso = Avviso(self)
        self.pan = self.costruisci_colori()
        self.t_colonna.setChecked(True)
        self.info.setVisible(self.imp.leggi("info", False))
        self.t_info.setChecked(self.imp.leggi("info", False))
        self.radici()
        self.vuoto("Scegli una cartella a sinistra, oppure trascinala qui.", True)
        for s, f in (("Ctrl+O", self.scegli_cartella), ("Ctrl+F", self.cerca.setFocus), ("Ctrl+K", self.pannello_colori), ("Ctrl+Q", self.close), ("F5", self.ricarica), ("F9", self.colonna), ("F11", self.apri_intero), ("Ctrl+Shift+C", self.copia_file)):
            QShortcut(QKeySequence(s), self, activated=f)
        self.griglia.setFocus()

    def cursore(self, nome, a, b, v, fai, largo=0):
        s = QSlider(Qt.Orientation.Horizontal, minimum=a, maximum=b, value=v, accessibleName=nome, toolTip=nome)
        s.setSingleStep(max(1, (b - a) // 20))
        if largo:
            s.setFixedWidth(largo)
        s.valueChanged.connect(fai)
        return s

    def costruisci_colori(self):
        p = Riquadro(self, pieno=True)
        p.setFixedWidth(340)
        v = QVBoxLayout(p)
        v.setContentsMargins(18, 16, 18, 18)
        v.setSpacing(10)
        v.addLayout(riga(scritta("Colori", "titolo"), None, Tasto("chiudi", None, "Chiudi (Esc)", self.pannello_colori)))
        self.t_temi = []
        for nome, gruppo in (("Temi Kenoma", KENOMA), ("Tinta unita", PRONTE)):
            v.addWidget(scritta(nome, "capo"))
            g = QGridLayout()
            g.setSpacing(4)
            for i, c in enumerate(gruppo):
                t = Tasto(None, c.nome, None, lambda c=c: self.usa(c))
                t.setCheckable(True)
                t.setSizePolicy(t.sizePolicy().horizontalPolicy().Expanding, t.sizePolicy().verticalPolicy())
                self.t_temi.append((t, c))
                n = 2 if gruppo is KENOMA else 3
                g.addWidget(t, i // n, i % n)
            v.addLayout(g)
        v.addWidget(scritta("Luce", "capo"))
        self.t_luci = {}
        for n in ("scuro", "medio", "chiaro"):
            self.t_luci[n] = Tasto(None, n.capitalize(), None, lambda n=n: self.cambia_luce(n))
            self.t_luci[n].setCheckable(True)
        v.addLayout(riga(*self.t_luci.values(), None))
        self.cursori = {}
        g = QGridLayout()
        for i, (k, nome, a, b, q) in enumerate((("tinta", "Tinta", 0, 359, 1), ("intensita", "Intensità", 0, 100, 1), ("angoli", "Angoli", 0, 30, 1), ("trasparenza", "Sfondo nei riquadri", 0, 80, 100))):
            s = self.cursore(nome, a, b, 0, lambda x, k=k, q=q: self.usa(self.colori.con(nome="Mio", **{k: x / q})))
            self.cursori[k] = (s, q)
            g.addWidget(scritta(nome), i, 0)
            g.addWidget(s, i, 1)
        v.addLayout(g)
        v.addWidget(Tasto("colori", "Colore dei pulsanti…", None, self.scegli_accento))
        p.hide()
        return p

    # --- Aspetto

    def usa(self, c):
        if c != self.colori:
            self.colori = c
            self.vesti()
            self.scrive.start()

    def cambia_luce(self, n):
        g = self.colori.gemello(n)
        # Uno sfondo di notte non sta bene con la luce chiara: si passa al suo gemello, o alla tinta unita.
        self.usa(g if g else self.colori.con(nome="Mio", luce=n, sfondo=None))
        self.segna_colori()

    def scegli_accento(self):
        c = QColorDialog.getColor(QColor(self.colori.accento), self, "Colore dei pulsanti")
        if c.isValid():
            self.usa(self.colori.con(nome="Mio", accento=c.name()))

    def segna_colori(self):
        for t, c in self.t_temi:
            t.setChecked(c == self.colori)
        for n, t in self.t_luci.items():
            t.setChecked(n == self.colori.luce)
        for k, (s, q) in self.cursori.items():
            s.blockSignals(True)
            s.setValue(round(getattr(self.colori, k) * q))
            s.blockSignals(False)
        self.cursori["trasparenza"][0].setEnabled(self.colori.sfondo is not None)

    def vesti(self):
        import numpy as np
        t = self.tema = Tema(self.colori)
        self.paesaggio = self.vetro_piccolo = None
        if self.colori.sfondo:
            i = QImage(os.path.join(RISORSE, self.colori.sfondo + ".jpg"))
            if not i.isNull():
                self.paesaggio = QPixmap.fromImage(i)
                q = i.scaledToWidth(640, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGB888)
                b = q.constBits()
                b.setsize(q.sizeInBytes())
                px = np.frombuffer(b, np.uint8).reshape(q.height(), q.bytesPerLine())[:, :q.width() * 3].reshape(q.height(), q.width(), 3)
                d = vetro(px, t).tobytes()
                self.vetro_piccolo = QPixmap.fromImage(QImage(d, q.width(), q.height(), q.width() * 3, QImage.Format.Format_RGB888).copy())
        self._vetro = self._sfondo = (None, None)
        self.setStyleSheet(stile(t))
        self.stelle.tema = t
        for b in self.findChildren(Tasto):
            b.colora(t)
        self.segna_colori()
        for i in self.voci_albero():
            i.setIcon(0, icona("cartella", t.dim, 18))
        self.update()

    def vetro_grande(self):
        if self.vetro_piccolo is None:
            return None
        if self._vetro[0] != self.size():
            self._vetro = (self.size(), copri(self.vetro_piccolo, self.width(), self.height()))
        return self._vetro[1]

    def paintEvent(self, e):
        p = QPainter(self)
        if self.paesaggio is None:
            return p.fillRect(self.rect(), QColor(self.tema.bg))
        if self._sfondo[0] != self.size():
            self._sfondo = (self.size(), copri(self.paesaggio, self.width(), self.height()))
        p.drawPixmap(0, 0, self._sfondo[1])

    def pannello_colori(self):
        self.pan.setVisible(not self.pan.isVisible())
        self.t_colori.setChecked(self.pan.isVisible())
        self.t_colori.colora(self.tema)
        self.posa_pannello()

    def posa_pannello(self):
        self.pan.adjustSize()
        self.pan.move(self.width() - self.pan.width() - 18, 66)
        self.pan.raise_()

    def resizeEvent(self, e):
        self.posa_pannello()

    def stringi(self, w):
        """Se sopra le miniature non c'è posto per tutto, restano nome, ricerca e ordine."""
        self.grandezza.setVisible(w >= 580)
        self.t_nomi.setVisible(w >= 450)

    # --- Cartelle

    def radici(self):
        self.albero.clear()
        S = QStandardPaths.StandardLocation
        v = [QStandardPaths.writableLocation(s) for s in (S.PicturesLocation, S.DesktopLocation, S.DocumentsLocation, S.DownloadLocation)]
        for p in list(dict.fromkeys(v + self.imp.leggi("aggiunte", []))):
            if isinstance(p, str) and os.path.isdir(p):
                self.albero.addTopLevelItem(self.voce(p))

    def voce(self, p):
        i = QTreeWidgetItem([os.path.basename(p.rstrip("/")) or p])
        i.setData(0, Qt.ItemDataRole.UserRole, p)
        i.setToolTip(0, p)
        i.setIcon(0, icona("cartella", self.tema.dim, 18))
        i.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator if file.sottocartelle(p) else QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator)
        return i

    def voci_albero(self):
        v = [self.albero.topLevelItem(i) for i in range(self.albero.topLevelItemCount())]
        while v:
            x = v.pop()
            v += [x.child(i) for i in range(x.childCount())]
            yield x

    def espandi(self, i):
        i.takeChildren()
        i.addChildren([self.voce(p) for p in file.sottocartelle(i.data(0, Qt.ItemDataRole.UserRole))])

    def scegli_cartella(self):
        p = QFileDialog.getExistingDirectory(self, "Apri cartella", self.cartella or os.path.expanduser("~"))
        if p:
            self.aggiungi(p)

    def aggiungi(self, p):
        v = self.imp.leggi("aggiunte", [])
        if all(x.data(0, Qt.ItemDataRole.UserRole) != p for x in self.voci_albero()):
            self.imp.scrivi(aggiunte=v + [p])
            self.radici()
        self.apri(p)

    def menu_cartella(self, q):
        i = self.albero.itemAt(q)
        if not i:
            return
        p, m = i.data(0, Qt.ItemDataRole.UserRole), QMenu(self)
        m.addAction("Apri nel gestore dei file", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(p)))
        if p in self.imp.leggi("aggiunte", []):
            m.addAction("Togli dall'elenco", lambda: (self.imp.scrivi(aggiunte=[x for x in self.imp.leggi("aggiunte", []) if x != p]), self.radici()))
        m.exec(self.albero.viewport().mapToGlobal(q))

    def apri(self, p, scegli=None, intero=False):
        """Legge la cartella fuori dal filo principale; `scegli` è il percorso della foto da mostrare."""
        nuova = p != self.cartella
        self.giro += 1
        g = self.giro
        if nuova:
            self.lettore.svuota()
            self.cerca.blockSignals(True)
            self.cerca.clear()
            self.cerca.blockSignals(False)
            if self.guardia.directories():
                self.guardia.removePaths(self.guardia.directories())
            self.guardia.addPath(p)
            self.cartella, self.tutte, self.voti = p, [], {}
            self.titolo.setText(os.path.basename(p.rstrip("/")) or p)
            self.applica()
            self.vuoto("Leggo la cartella…")
            for i in self.voci_albero():
                i.setSelected(i.data(0, Qt.ItemDataRole.UserRole) == p)

        def leggi():
            v = file.elenca(p, self.est)
            return v, {x.percorso: n for x in v if (n := file.leggi_voto(x.percorso))}

        def poi(r, e):
            if g != self.giro:
                return
            if e:
                self.tutte, self.voti = [], {}
                self.applica()
                return self.vuoto("Non ho il permesso di leggere questa cartella." if isinstance(e, PermissionError) else "Questa cartella non c'è più, o il disco è scollegato.")
            self.tutte, self.voti = r
            self.applica(scegli)
            self.imp.scrivi(ultima=p)
            if nuova and not self.cerca.hasFocus():
                self.griglia.setFocus()
            if intero and self.scelta:
                self.apri_intero()
        immagini.fuori(leggi, poi)

    def ricarica(self):
        if self.cartella:
            self.apri(self.cartella)

    def apri_percorso(self, p):
        """Dalla riga di comando, dal gestore dei file o trascinando."""
        p = os.path.abspath(p)
        if os.path.isdir(p):
            self.aggiungi(p)
        elif os.path.splitext(p)[1][1:].lower() in self.est and os.path.exists(p):
            self.apri(os.path.dirname(p), p, True)
        else:
            self.di("Questo file non è un'immagine che so leggere." if os.path.exists(p) else "Questo file non c'è più.")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        v = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if v:
            self.apri_percorso(v[0])

    # --- Foto

    def applica(self, scegli=None):
        prima = scegli or (self.scelta.percorso if self.scelta else None)
        dove, scelte = self.corrente, {x.percorso for x in self.selezionate()}
        q = self.cerca.text().strip().casefold()
        self.foto = file.ordina([x for x in self.tutte if q in x.nome.casefold()], self.ordine.currentText(), self.voti)
        alto = self.griglia.verticalScrollBar().value()
        self.elenco.metti(self.foto)
        if self.foto:
            self.pila.setCurrentIndex(1)
            i = self.elenco.dove.get(prima, min(max(0, dove), len(self.foto) - 1))
            self.scegli(i)
            for s in scelte - {prima}:
                if s in self.elenco.dove and not scegli:
                    self.griglia.selectionModel().select(self.elenco.index(self.elenco.dove[s]), QItemSelectionModel.SelectionFlag.Select)
            if prima and not scegli:
                self.griglia.verticalScrollBar().setValue(alto)
        elif self.cartella:
            self.vuoto(f"Nessun nome contiene «{q}»." if q else "Nessuna immagine in questa cartella.")
        self.cambiata_scelta()

    def vuoto(self, s, benvenuto=False):
        self.detto.setText(s)
        self.logo.setVisible(benvenuto and not (self.colori.sfondo or "C")[0] in "AB")
        self.t_apri.setVisible(benvenuto)
        self.pila.setCurrentIndex(0)

    @property
    def corrente(self):
        i = self.griglia.currentIndex()
        return i.row() if i.isValid() else -1

    @property
    def scelta(self):
        i = self.corrente
        return self.foto[i] if 0 <= i < len(self.foto) else None

    def selezionate(self):
        return [self.foto[r] for r in sorted(i.row() for i in self.griglia.selectionModel().selectedIndexes()) if r < len(self.foto)]

    def scegli(self, i):
        if 0 <= i < len(self.foto):
            x = self.elenco.index(i)
            self.griglia.selectionModel().setCurrentIndex(x, QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self.griglia.scrollTo(x)

    def vai(self, d):
        if self.foto:
            self.scegli((self.corrente + d) % len(self.foto))

    def cambiata_scelta(self):
        x, n = self.scelta, len(self.griglia.selectionModel().selectedIndexes())
        self.anteprima.update()
        self.nome_ant.setText(self.nome_ant.fontMetrics().elidedText(x.nome, Qt.TextElideMode.ElideMiddle, max(80, self.lato.width() - 30)) if x else "")
        self.stelle.setVisible(x is not None)
        self.stelle.mostra(self.voti.get(x.percorso, 0) if x else 0)
        self.stato.setText("0 immagini" if not x else f"{self.corrente + 1} di {len(self.foto)}" + (f"     {n} selezionate" if n > 1 else "") + (f"     {len(self.tutte)} in tutto" if len(self.foto) != len(self.tutte) else ""))
        if self.intero and self.intero.isVisible():
            self.intero.mostra(x) if x else self.intero.close()
        self.scrivi_info()

    def arrivata(self, p):
        self.elenco.cambiata(p)
        if self.scelta and self.scelta.percorso == p:
            self.anteprima.update()
            if self.info.isVisible():
                self.misura_info()
            if self.intero and self.intero.isVisible():
                self.intero.update()

    def di(self, s):
        (self.intero if self.intero and self.intero.isVisible() else self.avviso).di(s)

    def bersaglio(self):
        """A schermo intero i comandi valgono solo per la foto che si vede."""
        if self.intero and self.intero.isVisible():
            return [self.scelta] if self.scelta else []
        return self.selezionate() or ([self.scelta] if self.scelta else [])

    def vota(self, n):
        v, errore = self.bersaglio(), None
        if not v:
            return self.di("Prima scegli una foto.")
        for x in v:
            e = file.scrivi_voto(x.percorso, n)
            if e:
                errore = e
            else:
                self.voti[x.percorso] = n
                self.elenco.cambiata(x.percorso)
        if errore:
            self.di(errore)
        self.cambiata_scelta()

    def cestina(self):
        v = self.bersaglio()
        if not v:
            return self.di("Prima scegli una foto.")
        m = QMessageBox(self.intero if self.intero and self.intero.isVisible() else self)
        m.setStyleSheet(stile(self.tema))
        m.setWindowTitle("Cestino")
        m.setTextFormat(Qt.TextFormat.PlainText)
        m.setText(f"Spostare «{v[0].nome}» nel Cestino?" if len(v) == 1 else f"Spostare {len(v)} immagini nel Cestino?")
        m.setInformativeText("Potrai recuperarle dal Cestino." if len(v) > 1 else "Potrai recuperarla dal Cestino.")
        si = m.addButton("Sposta nel Cestino", QMessageBox.ButtonRole.AcceptRole)
        m.addButton("Annulla", QMessageBox.ButtonRole.RejectRole)
        m.setDefaultButton(si)
        m.exec()
        if m.clickedButton() is si:
            self.cestina_subito(v)

    def cestina_subito(self, v):
        no, i, via = 0, self.corrente, set()
        try:   # su un utente nuovo la cartella che contiene il Cestino può mancare
            os.makedirs(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), mode=0o700, exist_ok=True)
        except OSError:
            pass
        for x in v:
            r = QFile.moveToTrash(x.percorso)
            if r[0] if isinstance(r, tuple) else r:
                via.add(x.percorso)
            else:
                no += 1
        self.tutte = [x for x in self.tutte if x.percorso not in via]
        self.applica()
        if self.foto:
            self.scegli(min(i, len(self.foto) - 1))
        self.di("Non ho potuto spostare la foto: questo disco non ha il Cestino, o non hai il permesso." if no and not via else f"{no} foto non spostate." if no else "Immagine nel Cestino." if len(via) == 1 else f"{len(via)} immagini nel Cestino.")

    def menu_foto(self, q):
        if not self.griglia.indexAt(q).isValid():
            return
        m, s = QMenu(self), QMenu("Stelle", self)
        m.addAction("Schermo intero", self.apri_intero)
        m.addMenu(s)
        for n in range(6):
            s.addAction("★" * n or "Nessuna stella", lambda n=n: self.vota(n))
        m.addSeparator()
        m.addAction("Copia immagine", self.copia_file)
        m.addAction("Copia prompt", self.copia_prompt)
        m.addAction("Apri la cartella nel gestore dei file", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.cartella)))
        m.addSeparator()
        m.addAction("Sposta nel Cestino…", self.cestina)
        m.exec(self.griglia.viewport().mapToGlobal(q))

    def copia_file(self):
        from PyQt6.QtCore import QMimeData
        v = self.bersaglio()
        if not v:
            return self.di("Prima scegli una foto.")
        d = QMimeData()
        d.setUrls([QUrl.fromLocalFile(x.percorso) for x in v])
        QGuiApplication.clipboard().setMimeData(d)
        self.di("Immagine copiata." if len(v) == 1 else f"{len(v)} immagini copiate.")

    def copia_prompt(self):
        x = self.scelta
        s = scheda.leggi(x.percorso) if x else None
        self.copia_testo(s.prompt if s else "", "Prompt copiato.")

    def copia_testo(self, s, detto):
        if not s:
            return self.di("Questa immagine non contiene un prompt.")
        QGuiApplication.clipboard().setText(s)
        self.di(detto)

    # --- Informazioni

    @staticmethod
    def peso(n):
        for u in ("byte", "KB", "MB", "GB"):
            if n < 1000 or u == "GB":
                return (f"{n:.0f}" if n >= 100 or u in ("byte", "KB") else f"{n:.1f}").replace(".", ",") + " " + u
            n /= 1000

    def informazioni(self):
        self.info.setVisible(not self.info.isVisible())
        self.t_info.setChecked(self.info.isVisible())
        self.t_info.colora(self.tema)
        self.imp.scrivi(info=self.info.isVisible())
        self.attesa = None
        self.scrivi_info()

    def scrivi_info(self):
        if not self.info.isVisible() and not self.t_info.isChecked():
            return
        x = self.scelta
        k = (x.percorso, x.data, x.peso) if x else None
        if k == self.attesa and k:
            return
        self.attesa = k
        if not x:
            return self.riempi([scritta("Nessuna immagine scelta.", "dim")])
        immagini.fuori(lambda: scheda.leggi(x.percorso), lambda s, e: self.mostra_scheda(x, s) if self.attesa == k and s else None)

    def riempi(self, v):
        while self.voci.count():
            i = self.voci.takeAt(0)
            if i.widget():
                i.widget().hide()
                i.widget().deleteLater()
        for w in v:
            self.voci.addWidget(w)
        self.voci.addStretch(1)

    def mostra_scheda(self, x, s):
        from datetime import datetime
        v, coppie = [], [("Nome", x.nome), ("Dimensioni", ""), ("Peso", self.peso(x.peso)), ("Modificata", datetime.fromtimestamp(x.data).strftime("%d/%m/%Y, %H:%M"))] + s.scatto + ([("Luogo", "presente nel file")] if s.luogo else [])

        def due(a, b):
            w = QWidget()
            g = QVBoxLayout(w)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(1)
            g.addWidget(scritta(a, "dim"))
            t = scritta(b, None, True, True)
            t.setMinimumWidth(1)
            g.addWidget(t)
            return w, t
        for a, b in coppie:
            w, t = due(a, b)
            v.append(w)
            if a == "Dimensioni":
                self.dim = t
        if s.prompt:
            v.append(scritta("Prompt", "titolo"))
            w = QWidget()
            w.setLayout(riga(Tasto(None, "Copia prompt", None, lambda: self.copia_testo(s.prompt, "Prompt copiato."), pieno=True), Tasto(None, "Tutto", "Copia prompt e impostazioni", lambda: self.copia_testo(s.tutto, "Prompt e impostazioni copiati.")), None))
            for b in w.findChildren(Tasto):
                b.colora(self.tema)
            v += [w, scritta(s.prompt, None, True, True)]
            if s.negativo:
                v += [scritta("Negativo", "dim"), scritta(s.negativo, None, True, True)]
            v += [due(a, b)[0] for a, b in s.impostazioni]
        else:
            v.append(scritta("Questa immagine non contiene un prompt.", "dim", True))
        self.riempi(v)
        self.misura_info()

    def misura_info(self):
        m = self.lettore.misura(self.scelta) if self.scelta else None
        if m and getattr(self, "dim", None) is not None:
            try:
                self.dim.setText(f"{m[0]} × {m[1]}, {m[0] * m[1] / 1e6:.1f} megapixel".replace(".", ","))
            except RuntimeError:   # il testo non c'è più: la foto è cambiata
                self.dim = None

    # --- Comandi

    def colonna(self):
        self.lato.setVisible(not self.lato.isVisible())
        self.t_colonna.setChecked(self.lato.isVisible())
        self.t_colonna.colora(self.tema)

    def cambia_ordine(self, s):
        self.imp.scrivi(ordine=s)
        self.applica()
        self.griglia.setFocus()

    def cambia_nomi(self):
        self.nomi = self.t_nomi.isChecked()
        self.imp.scrivi(nomi=self.nomi)
        self.griglia.distribuisci()
        self.griglia.viewport().update()

    def cambia_lato(self, n):
        self.griglia.misura(n)
        self.griglia.viewport().update()

    def apri_intero(self):
        if not self.scelta:
            return self.di("Prima scegli una foto.")
        if self.intero is None:
            self.intero = Intero(self)
        self.intero.setStyleSheet(stile(self.tema))
        self.intero.vesti()
        self.intero.setGeometry(self.screen().geometry())
        self.intero.showFullScreen()
        self.intero.mostra(self.scelta)
        self.intero.svegliati()
        self.intero.activateWindow()
        self.intero.setFocus()   # così lo spazio passa alla foto dopo, non preme un pulsante

    def tornato(self):
        self.activateWindow()
        self.griglia.setFocus()

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            return super().keyPressEvent(e)
        if k == K.Key_Escape:
            if self.pan.isVisible():
                self.pannello_colori()
            else:
                self.griglia.setFocus()
        elif self.cerca.hasFocus():
            if k in (K.Key_Return, K.Key_Enter):
                self.griglia.setFocus()
        elif k in (K.Key_Return, K.Key_Enter, K.Key_Space):
            self.apri_intero()
        elif k == K.Key_Delete:
            self.cestina()
        elif k == K.Key_I:
            self.informazioni()
        elif e.text() and e.text() in "012345":
            self.vota(int(e.text()))
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.imp.scrivi(lato=self.grandezza.value(), finestra=[self.width(), self.height(), self.isMaximized()], colori=self.colori.dizionario())
        if self.intero:
            self.intero.close()
        self.lettore.svuota()
        e.accept()
