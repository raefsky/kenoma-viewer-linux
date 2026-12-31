"""La finestra principale."""
import os
from dataclasses import replace

from PyQt6.QtCore import QFile, QFileSystemWatcher, QItemSelectionModel, QPoint, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PyQt6.QtWidgets import (QAbstractItemView, QColorDialog, QComboBox, QFileDialog, QGridLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QScrollArea,
                             QSlider, QSplitter, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import categorie, filtri, foto as file, immagini, palco, regia, scheda
from .confronto import Confronto
from .copie import Doppioni
from .filtri import Filtro
from .griglia import Disegno, Elenco, Griglia
from .intero import Intero
from .pezzi import RISORSE, Avviso, Pannello, Riquadro, Scelta, Stelle, Tasto, Titolo, icona, pallino, riga, scritta, stile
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


def svuota(v):
    """Toglie tutto da una disposizione, anche ciò che sta nelle righe."""
    while v.count():
        i = v.takeAt(0)
        if i.widget():
            i.widget().hide()
            i.widget().deleteLater()
        elif i.layout():
            svuota(i.layout())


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
        self.catalogo, self.cat_di, self.filtro, self.schede, self.lettura = categorie.Catalogo(), {}, Filtro(), {}, 0
        self.confronto = self.doppioni = self.proiettore = None
        self.spettacolo, self.salvati = regia.Spettacolo.da(self.imp.leggi("spettacolo", {})), [x for x in self.imp.leggi("spettacoli", []) if isinstance(x, dict) and isinstance(x.get("nome"), str) and isinstance(x.get("cartella"), str)]
        self.colori = Colori.da(self.imp.leggi("colori", None)) if self.imp.leggi("colori", None) else KENOMA[0]
        self.tema, self.paesaggio, self.vetro_piccolo = Tema(self.colori), None, None
        self.costruisci()
        self.vesti()
        self.guardia = QFileSystemWatcher(self)
        self.calma = QTimer(self, singleShot=True, interval=600, timeout=self.ricarica)
        self.guardia.directoryChanged.connect(lambda *_: self.calma.start())
        self.lettore.pronta.connect(self.arrivata)
        self.scrive = QTimer(self, singleShot=True, interval=500, timeout=lambda: self.imp.scrivi(colori=self.colori.dizionario(), spettacolo=self.spettacolo.dizionario()))

    # --- Costruzione

    def costruisci(self):
        self.t_colonna = Tasto("colonna", None, "Mostra o nascondi le cartelle (F9)", self.colonna)
        self.t_info = Tasto("info", None, "Informazioni e prompt (I)", self.informazioni)
        self.t_colori = Tasto("colori", "Colori", "Temi e colori (Ctrl+K)", self.pannello_colori)
        self.t_filtri = Tasto("filtri", "Filtri", "Mostra solo alcune foto (F)", self.pannello_filtri)
        self.t_show = Tasto("slideshow", "Slideshow", "Scegli e avvia lo slideshow", self.pannello_show)
        self.t_intero = Tasto("intero", "Schermo intero", "Schermo intero (Invio)", self.apri_intero)
        for t in (self.t_colonna, self.t_info, self.t_colori, self.t_filtri, self.t_show):
            t.setCheckable(True)
        barra = Riquadro(self)
        x = riga(self.t_colonna, Tasto("cartella", "Apri cartella", "Apri una cartella (Ctrl+O)", self.scegli_cartella), self.t_intero, self.t_show,
                 Tasto("confronta", None, "Confronta da 2 a 4 foto (C)", self.confronta), Tasto("doppioni", None, "Trova i doppioni", self.apri_doppioni), Tasto("cestino", None, "Sposta nel Cestino (Canc)", self.cestina), self.t_info, None, self.t_filtri, self.t_colori, stacco=3)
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
        v.addWidget(self.albero, 1)
        v.addLayout(riga(scritta("Categorie", "capo"), None, Tasto("aggiungi", None, "Nuova categoria", self.nuova_categoria)))
        self.lista = QListWidget()
        self.lista.setAccessibleName("Categorie")
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lista.itemClicked.connect(lambda i: self.apri(categorie.SCHEMA + i.data(Qt.ItemDataRole.UserRole)))
        self.lista.itemActivated.connect(lambda i: self.apri(categorie.SCHEMA + i.data(Qt.ItemDataRole.UserRole)))
        self.lista.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self.menu_categoria)
        v.addWidget(self.lista)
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
        self.giu = giu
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
        self.t_senza = Tasto(None, "Togli i filtri", None, self.togli_filtri, pieno=True)
        vuoto = QWidget()
        v = QVBoxLayout(vuoto)
        v.addStretch(1)
        v.addWidget(self.logo)
        v.addWidget(self.detto)
        v.addLayout(riga(None, self.t_apri, self.t_senza, None))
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
        self.pan_filtri = self.costruisci_filtri()
        self.pan_show = self.costruisci_show()
        self.pannelli = ((self.pan, self.t_colori), (self.pan_filtri, self.t_filtri), (self.pan_show, self.t_show))
        self.t_colonna.setChecked(True)
        self.info.setVisible(self.imp.leggi("info", False))
        self.t_info.setChecked(self.imp.leggi("info", False))
        self.radici()
        self.elenca_categorie()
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
        p = Pannello(self, "Colori", self.pannello_colori)
        v = p.v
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
        return p

    def tendina(self, nome, voci, fai):
        """`voci` sono coppie (scritta, valore)."""
        c = QComboBox(accessibleName=nome)
        for s, v in voci:
            c.addItem(s, v)
        c.activated.connect(lambda i: fai(c.itemData(i)))
        return c

    def costruisci_filtri(self):
        p = Pannello(self, "Filtri", self.pannello_filtri)
        cambia = lambda **k: self.filtra(replace(self.filtro, **k))
        self.f_stelle = self.tendina("Stelle", filtri.STELLE, lambda x: cambia(stelle=x))
        self.f_forma = self.tendina("Forma", [(x, x) for x in filtri.FORME], lambda x: cambia(forma=x))
        self.f_tipo = self.tendina("Tipo di file", [("Ogni tipo", "")], lambda x: cambia(tipo=x))
        self.f_prompt = Scelta("Solo con il prompt")
        self.f_prompt.toggled.connect(lambda x: cambia(prompt=x))
        for n, w in (("Stelle", self.f_stelle), ("Forma", self.f_forma), ("Tipo", self.f_tipo)):
            p.v.addLayout(riga(scritta(n), None, w))
        p.v.addWidget(self.f_prompt)
        p.v.addWidget(scritta("Categorie", "capo"))
        self.f_cat = QVBoxLayout()
        self.f_cat.setSpacing(4)
        p.v.addLayout(self.f_cat)
        self.f_nota = scritta("", "dim", True)
        p.v.addWidget(self.f_nota)
        self.f_via = Tasto(None, "Togli i filtri", None, self.togli_filtri)
        p.v.addLayout(riga(self.f_via, None))
        p.v.addStretch(1)
        return p

    def costruisci_show(self):
        s, p = self.spettacolo, Pannello(self, "Slideshow", self.pannello_show)

        def cambia(k, x):
            setattr(self.spettacolo, k, x)
            self.scrive.start()
            self.segna_show()
        self.s_avvia = Tasto("riprendi", "Avvia", "Avvia lo slideshow (S)", self.avvia_slideshow, pieno=True)
        p.v.addLayout(riga(self.s_avvia, None))
        self.s_grafica = scritta("Su questo PC manca l'accelerazione grafica: le foto passano in dissolvenza, senza movimento.", "dim", True)
        p.v.addWidget(self.s_grafica)
        self.s_schermo = QComboBox(accessibleName="Schermo")
        self.s_schermi = QWidget()
        self.s_schermi.setLayout(riga(scritta("Schermo"), None, self.s_schermo))
        p.v.addWidget(self.s_schermi)
        self.s_trans = self.tendina("Transizione", [(x, x) for x in (regia.VARIE,) + regia.TRANSIZIONI], lambda x: cambia("transizione", x))
        p.v.addLayout(riga(scritta("Transizione"), None, self.s_trans))
        self.s_cursori, self.s_scelte = {}, {}

        def cursore(k, nome, a, b, q, dove):
            t, c = scritta("", "dim"), self.cursore(nome, a, b, round(getattr(s, k) * q), lambda x: cambia(k, x / q), 110)
            self.s_cursori[k] = (c, t, q)
            w = QWidget()
            w.setLayout(riga(scritta(nome), None, t, c))
            dove.addWidget(w)
            return w

        def scelta(k, nome, dove, aiuto=None):
            c = self.s_scelte[k] = Scelta(nome, getattr(s, k), aiuto)
            c.toggled.connect(lambda x: cambia(k, x))
            dove.addWidget(c)
        cursore("passaggio", "Passaggio", 4, 40, 10, p.v)
        self.s_durata = cursore("durata", "Ogni foto resta", 2, 30, 1, p.v)
        for k, n, a in (("movimento", "Movimento lento", None), ("sfondo", "Sfondo sfocato ai lati", None), ("riempi", "Riempi lo schermo", "Taglia i bordi delle foto di forma diversa"), ("casuale", "Ordine casuale", None),
                        ("giro", "Ricomincia da capo", None), ("barra", "Barra di avanzamento", None), ("titolo", "Titolo iniziale e chiusura", None)):
            scelta(k, n, p.v, a)
        self.s_titolo = QLineEdit(accessibleName="Titolo dello slideshow")
        p.v.addWidget(self.s_titolo)
        p.v.addWidget(scritta("Musica", "capo"))
        self.s_brani = QVBoxLayout()
        self.s_brani.setSpacing(2)
        p.v.addLayout(self.s_brani)
        if palco.QMediaPlayer:
            p.v.addLayout(riga(Tasto("aggiungi", "Aggiungi brani…", None, self.scegli_musica), None))
        else:
            p.v.addWidget(scritta("Per la musica serve il pacchetto python3-pyqt6.qtmultimedia.", "dim", True))
        self.s_suono = QWidget()
        g = QVBoxLayout(self.s_suono)
        g.setContentsMargins(0, 0, 0, 0)
        cursore("volume", "Volume", 0, 100, 100, g)
        scelta("quanto_musica", "Dura quanto la musica", g, "Divide la musica fra le foto")
        p.v.addWidget(self.s_suono)
        p.v.addWidget(scritta("I tuoi spettacoli", "capo"))
        self.s_salvati = QVBoxLayout()
        self.s_salvati.setSpacing(2)
        p.v.addLayout(self.s_salvati)
        self.s_nome = QLineEdit(placeholderText="Nome dello spettacolo", accessibleName="Nome dello spettacolo", maxLength=80)
        self.s_nome.returnPressed.connect(self.salva_spettacolo)
        p.v.addLayout(riga(self.s_nome, Tasto(None, "Salva", "Salva scelte e foto con questo nome", self.salva_spettacolo)))
        p.v.addStretch(1)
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
        for b in self.findChildren(Scelta):
            b.tema = t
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
        self.apri_pannello(self.pan)

    def pannello_filtri(self):
        self.segna_filtri()
        self.apri_pannello(self.pan_filtri)

    def pannello_show(self):
        self.scrivi_show()
        self.apri_pannello(self.pan_show)

    def apri_pannello(self, q):
        """Apre un pannello, o lo chiude se è già aperto; ce n'è uno solo per volta."""
        QTimer.singleShot(0, self.posa_pannello)   # le righe appena create prendono la misura giusta solo dopo
        for p, t in self.pannelli:
            p.setVisible(p is q and not p.isVisible())
            t.setChecked(p.isVisible() or t is self.t_filtri and self.filtro.attivo)
            t.colora(self.tema)
        self.posa_pannello()
        if not q.isVisible():
            self.griglia.setFocus()

    def posa_pannello(self):
        for p, _ in self.pannelli:
            if p.isVisible():
                p.alto(self.height() - 66 - 14)
                p.move(self.width() - p.width() - 18, 66)
                p.raise_()

    def resizeEvent(self, e):
        largo, alto = self.width() >= 1080, self.height() >= 660
        for t in (self.t_intero, self.t_show, self.t_filtri, self.t_colori):
            t.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon if largo else Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.anteprima.setVisible(alto)
        self.giu.setFixedHeight(236 if alto else 82)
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
        p = QFileDialog.getExistingDirectory(self, "Apri cartella", self.qui)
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
            self.filtro, self.schede = Filtro(), {}
            if self.guardia.directories():
                self.guardia.removePaths(self.guardia.directories())
            self.cartella, self.tutte, self.voti, self.cat_di = p, [], {}, {}
            if not self.in_categoria:
                self.guardia.addPath(p)
            self.titolo.setText(self.in_categoria or os.path.basename(p.rstrip("/")) or p)
            self.s_titolo.clear()
            self.applica()
            self.vuoto("Leggo la cartella…")
            for i in self.voci_albero():
                i.setSelected(i.data(0, Qt.ItemDataRole.UserRole) == p)
            self.elenca_categorie()
        nome = self.in_categoria
        percorsi = self.catalogo.percorsi(nome) if nome else None

        def leggi():
            if nome:
                v, spariti = file.scelti(percorsi, self.est)
            else:
                v, spariti = file.elenca(p, self.est), []
            c = {x.percorso: categorie.leggi(x.percorso) for x in v}
            if nome:
                v = [x for x in v if nome in c[x.percorso]]
            return v, {x.percorso: n for x in v if (n := file.leggi_voto(x.percorso))}, c, spariti

        def poi(r, e):
            if g != self.giro:
                return
            if e:
                self.tutte, self.voti, self.cat_di = [], {}, {}
                self.applica()
                return self.vuoto("Non ho il permesso di leggere questa cartella." if isinstance(e, PermissionError) else "Questa cartella non c'è più, o il disco è scollegato.")
            self.tutte, self.voti, c, spariti = r
            self.cat_di = {k: v for k, v in c.items() if v}
            self.catalogo.togli(spariti)
            self.catalogo.visti(c, None if nome else p)
            self.elenca_categorie()
            self.applica(scegli)
            self.segna_filtri()
            if not nome:
                self.imp.scrivi(ultima=p)
            if nuova and not self.cerca.hasFocus():
                self.griglia.setFocus()
            if callable(intero):
                intero()
            elif intero and self.scelta:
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
        # Si cerca nel nome e, appena letti, anche nei prompt.
        trova = lambda x, s: not q or q in x.nome.casefold() or bool(s and q in s[0])
        self.foto = file.ordina([x for x in self.tutte if trova(x, s := self.schede.get(x)) and self.filtro.va(x, self.voti.get(x.percorso, 0), self.categorie_di(x), s)], self.ordine.currentText(), self.voti)
        if q or self.filtro.legge:
            self.leggi_schede()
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
            leggo = (q or self.filtro.legge) and any(x not in self.schede for x in self.tutte)
            self.vuoto("Leggo i dati delle foto…" if leggo else "Nessuna immagine con questi filtri." if self.filtro.attivo else f"Nessun nome o prompt contiene «{q}»." if q else "Nessuna foto in questa categoria." if self.in_categoria else "Nessuna immagine in questa cartella.")
        self.cambiata_scelta()

    def vuoto(self, s, benvenuto=False):
        self.detto.setText(s)
        self.logo.setVisible(benvenuto and not (self.colori.sfondo or "C")[0] in "AB")
        self.t_apri.setVisible(benvenuto)
        self.t_senza.setVisible(self.filtro.attivo and not benvenuto)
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
        self.s_avvia.setText(f"  Avvia le {n} selezionate" if n > 1 else "  Avvia")
        self.scrivi_info()

    def arrivata(self, p):
        self.elenco.cambiata(p)
        if self.scelta and self.scelta.percorso == p:
            self.anteprima.update()
            if self.info.isVisible():
                self.misura_info()
            if self.intero and self.intero.isVisible():
                self.intero.update()

    @property
    def davanti(self):
        """La finestra che si sta usando."""
        return self.confronto or self.doppioni or (self.intero if self.intero and self.intero.isVisible() else self)

    def di(self, s):
        d = self.davanti
        (self.avviso if d is self else d).di(s)

    def bersaglio(self):
        """A schermo intero e nel confronto i comandi valgono solo per la foto che si vede o è accesa."""
        if self.confronto:
            return [self.confronto.scelta] if self.confronto.scelta else []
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
        if self.confronto:
            self.confronto.voti()
        if self.filtro.stelle and self.davanti is self:
            return self.applica()
        self.cambiata_scelta()

    def cestina(self):
        v = self.bersaglio()
        if not v:
            return self.di("Prima scegli una foto.")
        if self.chiedi_cestino(v, self.davanti):
            self.di(self.cestina_subito(v))

    def chiedi_cestino(self, v, padre, altro=None):
        m = QMessageBox(padre)
        m.setStyleSheet(stile(self.tema))
        m.setWindowTitle("Cestino")
        m.setTextFormat(Qt.TextFormat.PlainText)
        m.setText(f"Spostare «{v[0].nome}» nel Cestino?" if len(v) == 1 else f"Spostare {len(v)} immagini nel Cestino?")
        m.setInformativeText(altro or ("Potrai recuperarle dal Cestino." if len(v) > 1 else "Potrai recuperarla dal Cestino."))
        si = m.addButton("Sposta nel Cestino", QMessageBox.ButtonRole.AcceptRole)
        m.addButton("Annulla", QMessageBox.ButtonRole.RejectRole)
        m.setDefaultButton(si)
        m.exec()
        return m.clickedButton() is si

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
        self.catalogo.togli(via)
        self.elenca_categorie()
        self.applica()
        if self.foto:
            self.scegli(min(i, len(self.foto) - 1))
        if self.confronto and via:
            self.confronto.controlla(via)
            if self.doppioni:
                self.doppioni.r.aggiorna()
                self.doppioni.mostra()
        return ("Non ho potuto spostare la foto: questo disco non ha il Cestino, o non hai il permesso." if no and not via else f"{no} foto non spostate." if no else "Immagine nel Cestino." if len(via) == 1 else f"{len(via)} immagini nel Cestino.")

    def menu_foto(self, q):
        if not self.griglia.indexAt(q).isValid():
            return
        m, s = QMenu(self), QMenu("Stelle", self)
        m.addAction("Schermo intero", self.apri_intero)
        m.addAction("Slideshow", lambda: self.avvia_slideshow())
        m.addAction("Confronta", lambda: self.confronta())
        m.addSeparator()
        m.addMenu(s)
        for n in range(6):
            s.addAction("★" * n or "Nessuna stella", lambda n=n: self.vota(n))
        m.addMenu(self.voci_categorie(QMenu("Categorie", self)))
        m.addSeparator()
        m.addAction("Copia immagine", self.copia_file)
        m.addAction("Copia prompt", self.copia_prompt)
        m.addAction("Apri la cartella nel gestore dei file", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.scelta.percorso))))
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
        if self.categorie_di(x):
            coppie.insert(1, ("Categorie", ", ".join(self.categorie_di(x))))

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

    def tornato(self, foto=None):
        """Si torna qui da un'altra finestra; `foto` è quella che si stava guardando."""
        if self.confronto or self.doppioni:
            return self.davanti.activateWindow()
        if foto and foto.percorso in self.elenco.dove:
            self.scegli(self.elenco.dove[foto.percorso])
        if self.filtro.attivo and self.tutte:
            self.applica()
        self.activateWindow()
        self.griglia.setFocus()

    # --- Filtri

    @property
    def in_categoria(self):
        """Il nome della categoria aperta, o nulla se è aperta una cartella."""
        return self.cartella[len(categorie.SCHEMA):] if self.cartella and self.cartella.startswith(categorie.SCHEMA) else None

    @property
    def qui(self):
        return self.cartella if self.cartella and not self.in_categoria else os.path.expanduser("~")

    def filtra(self, f):
        if f != self.filtro:
            self.filtro = f
            self.applica()
            self.segna_filtri()

    def togli_filtri(self):
        self.filtra(Filtro())
        self.griglia.setFocus()

    def segna_filtri(self):
        f = self.filtro
        tipi = sorted({filtri.tipo(x.nome) for x in self.tutte})
        self.f_tipo.clear()
        for s, v in [("Ogni tipo", "")] + [(x, x) for x in tipi]:
            self.f_tipo.addItem(s, v)
        for c, v in ((self.f_stelle, f.stelle), (self.f_forma, f.forma), (self.f_tipo, f.tipo)):
            c.setCurrentIndex(max(0, c.findData(v)))
        self.f_prompt.blockSignals(True)
        self.f_prompt.setChecked(f.prompt)
        self.f_prompt.blockSignals(False)
        svuota(self.f_cat)
        for n in self.catalogo.nomi + [filtri.SENZA]:
            t = Tasto(None, "Senza categoria" if n == filtri.SENZA else n.replace("&", "&&"), None, lambda n=n: self.filtra_categoria(n))
            if n != filtri.SENZA:
                t.setIcon(pallino(self.catalogo.colori[n]))
                t.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            t.setCheckable(True)
            t.setChecked(n in f.categorie)
            self.f_cat.addLayout(riga(t, None))
        self.f_nota.setText(f"{len(self.foto)} foto su {len(self.tutte)}" + (". Con più categorie restano le foto che le hanno tutte." if len(f.categorie) > 1 else ""))
        self.f_via.setVisible(f.attivo)
        self.t_filtri.setChecked(f.attivo or self.pan_filtri.isVisible())
        self.t_filtri.colora(self.tema)
        self.posa_pannello()
        QTimer.singleShot(0, self.posa_pannello)

    def filtra_categoria(self, n):
        v = self.filtro.categorie
        self.filtra(replace(self.filtro, categorie=() if n in v and n == filtri.SENZA else (filtri.SENZA,) if n == filtri.SENZA else tuple(x for x in v if x != n) if n in v else tuple(x for x in v if x != filtri.SENZA) + (n,)))

    def leggi_schede(self):
        """Legge a gruppi, fuori dal filo principale, i prompt e le misure che servono a ricerca e filtri."""
        if self.lettura == self.giro and self.lettura:
            return
        v = [x for x in self.tutte if x not in self.schede][:120]
        if not v:
            return
        g = self.lettura = self.giro

        def leggi():
            r = {}
            for x in v:
                s = scheda.leggi(x.percorso)
                r[x] = (s.prompt.casefold(), immagini.misura(x.percorso))
            return r

        def poi(r, e):
            if g != self.giro:
                if self.lettura == g:
                    self.lettura = 0
                return
            self.lettura = 0
            self.schede.update(r or {x: ("", None) for x in v})
            if self.cerca.text().strip() or self.filtro.legge:
                self.applica()   # se ne mancano altre, riparte da sola
                if self.pan_filtri.isVisible():
                    self.f_nota.setText(f"{len(self.foto)} foto su {len(self.tutte)}")
        immagini.fuori(leggi, poi)

    # --- Categorie

    def categorie_di(self, x):
        return self.cat_di.get(x.percorso, ())

    def elenca_categorie(self):
        n = self.catalogo.conti()
        self.lista.clear()
        for c in self.catalogo.nomi:
            i = QListWidgetItem(pallino(self.catalogo.colori[c]), f"{c}   {n.get(c, 0)}")
            i.setData(Qt.ItemDataRole.UserRole, c)
            i.setToolTip(f"Mostra tutte le foto di «{c}»")
            self.lista.addItem(i)
            i.setSelected(c == self.in_categoria)
        self.lista.setFixedHeight(min(5, len(n)) * max(30, self.lista.sizeHintForRow(0)) + 4)
        self.lista.setVisible(bool(n))

    def chiedi_nome(self, titolo, prima=""):
        d = QInputDialog(self.davanti)
        d.setStyleSheet(stile(self.tema))
        d.setWindowTitle(titolo)
        d.setLabelText("Nome della categoria")
        d.setTextValue(prima)
        return categorie.pulito(d.textValue()) if d.exec() else ""

    def nuova_categoria(self):
        s = self.chiedi_nome("Nuova categoria")
        if s:
            self.catalogo.crea(s)
            self.elenca_categorie()

    def voci_categorie(self, m):
        v = self.bersaglio()
        for c in self.catalogo.nomi:
            a = m.addAction(pallino(self.catalogo.colori[c]), c.replace("&", "&&"))
            ce = bool(v) and all(c in self.categorie_di(x) for x in v)
            a.setCheckable(True)
            a.setChecked(ce)
            a.triggered.connect(lambda *_, c=c, ce=ce: self.assegna(c, not ce))
        if self.catalogo.nomi:
            m.addSeparator()
        m.addAction("Nuova categoria…", self.nuova_e_assegna)
        return m

    def nuova_e_assegna(self):
        s = self.chiedi_nome("Nuova categoria")
        if s:
            self.assegna(self.catalogo.crea(s), True)

    def menu_categorie(self):
        """Tasto K: le categorie della foto scelta."""
        if not self.bersaglio():
            return self.di("Prima scegli una foto.")
        d, m = self.davanti, QMenu(self.davanti)
        m.setStyleSheet(stile(self.tema))
        self.voci_categorie(m)
        q = m.sizeHint()
        m.exec(d.mapToGlobal(d.rect().center()) - QPoint(q.width() // 2, q.height() // 2))

    def assegna(self, nome, si):
        v, errore, nuove = self.bersaglio(), None, {}
        for x in v:
            c = tuple(n for n in categorie.leggi(x.percorso) if n != nome) + ((nome,) if si else ())
            e = categorie.scrivi(x.percorso, c)
            if e:
                errore = e
            else:
                nuove[x.percorso] = c
                self.cat_di[x.percorso] = c
        self.catalogo.visti(nuove)
        for p in nuove:
            self.elenco.cambiata(p)
        self.elenca_categorie()
        self.attesa = None
        n = len(nuove)
        self.di(errore or (f"«{nome}»: " + ("1 foto" if n == 1 else f"{n} foto") + (" in più." if si else " in meno.")))
        if self.in_categoria:
            self.ricarica()
        elif self.filtro.categorie and self.davanti is self:
            self.applica()
            self.segna_filtri()
        self.scrivi_info()

    def menu_categoria(self, q):
        i = self.lista.itemAt(q)
        if not i:
            return
        n, m, s = i.data(Qt.ItemDataRole.UserRole), QMenu(self), QMenu("Colore", self)
        m.addAction("Rinomina…", lambda: self.rinomina(n))
        m.addMenu(s)
        for nome, c in categorie.COLORI:
            s.addAction(pallino(c), nome, lambda c=c: self.colora_categoria(n, c))
        m.addAction("Elimina…", lambda: self.elimina_categoria(n))
        m.exec(self.lista.viewport().mapToGlobal(q))

    def colora_categoria(self, n, c):
        self.catalogo.colori[n] = c
        self.catalogo.salva()
        self.elenca_categorie()
        self.griglia.viewport().update()

    def rinomina(self, n):
        s = self.chiedi_nome("Rinomina la categoria", n)
        if s and s != n:
            u = self.catalogo.uguale(s)
            if u and u != n:
                return self.di(f"C'è già una categoria «{u}».")
            self.cambia_categoria(n, s)

    def elimina_categoria(self, n):
        k = len(self.catalogo.percorsi(n))
        m = QMessageBox(self)
        m.setStyleSheet(stile(self.tema))
        m.setWindowTitle("Categorie")
        m.setTextFormat(Qt.TextFormat.PlainText)
        m.setText(f"Eliminare la categoria «{n}»?")
        m.setInformativeText(("Nessuna foto la usa." if not k else "La usa 1 foto, che resta al suo posto." if k == 1 else f"La usano {k} foto, che restano al loro posto.") + " Non si può annullare.")
        si = m.addButton("Elimina", QMessageBox.ButtonRole.AcceptRole)
        no = m.addButton("Annulla", QMessageBox.ButtonRole.RejectRole)
        m.setDefaultButton(no)
        m.exec()
        if m.clickedButton() is si:
            self.cambia_categoria(n, None)

    def cambia_categoria(self, vecchio, nuovo):
        v, qui = self.catalogo.percorsi(vecchio), self.in_categoria == vecchio

        def poi(r, e):
            fatti, no = r or ({}, len(v))
            c = self.catalogo.colori.pop(vecchio, categorie.COLORI[0][1])
            if nuovo:
                self.catalogo.colori[nuovo] = c
            self.catalogo.togli(v)
            self.catalogo.visti(fatti)
            self.catalogo.salva()
            self.filtro = replace(self.filtro, categorie=())
            self.elenca_categorie()
            self.di((f"1 foto non è raggiungibile e tiene ancora «{vecchio}»." if no == 1 else f"{no} foto non sono raggiungibili e tengono ancora «{vecchio}».") if no else "Categoria rinominata." if nuovo else "Categoria eliminata.")
            if qui:
                self.apri(categorie.SCHEMA + nuovo if nuovo else self.imp.leggi("ultima", "") or os.path.expanduser("~"))
            else:
                self.ricarica()
            self.segna_filtri()
        immagini.fuori(lambda: categorie.cambia(v, vecchio, nuovo), poi)

    # --- Confronto e doppioni

    def confronta(self, foto=None, padre=None):
        if self.confronto or (self.proiettore is not None):
            return
        v = foto or self.selezionate()
        if foto is None and len(v) < 2 and self.scelta and len(self.foto) > 1:
            i = self.corrente
            v = [self.scelta, self.foto[i + 1 if i + 1 < len(self.foto) else i - 1]]   # la scelta e la sua vicina
        if len(v) < 2:
            return self.di("Per il confronto servono almeno due foto.")
        if len(v) > 4:
            self.di("Il confronto mostra al massimo quattro foto: prendo le prime.")
        if foto is None and self.intero and self.intero.isVisible():
            self.intero.close()
        self.confronto = Confronto(self, v[:4], padre)
        self.confronto.showMaximized() if self.isMaximized() else self.confronto.show()
        self.confronto.setFocus()

    def apri_doppioni(self):
        if self.doppioni or self.confronto:
            return
        if not self.cartella:
            return self.di("Prima apri una cartella.")
        self.doppioni = Doppioni(self)
        self.doppioni.showMaximized() if self.isMaximized() else self.doppioni.show()

    # --- Slideshow

    def segna_show(self):
        s = self.spettacolo
        for k, (c, t, q) in self.s_cursori.items():
            c.blockSignals(True)
            c.setValue(round(getattr(s, k) * q))
            c.blockSignals(False)
            t.setText(f"{s.passaggio:.1f} s".replace(".", ",") if k == "passaggio" else f"{s.durata:.0f} s" if k == "durata" else f"{s.volume * 100:.0f}%")
        for k, c in self.s_scelte.items():
            c.blockSignals(True)
            c.setChecked(getattr(s, k))
            c.blockSignals(False)
        self.s_trans.setCurrentIndex(max(0, self.s_trans.findData(s.transizione)))
        gl = palco.scheda_grafica()[0]
        self.s_grafica.setVisible(not gl)
        self.s_trans.setEnabled(gl)
        self.s_scelte["movimento"].setEnabled(gl)
        self.s_titolo.setVisible(s.titolo)
        self.s_titolo.setPlaceholderText(self.titolo.text())
        self.s_suono.setVisible(bool(s.musica) and palco.QMediaPlayer is not None)
        self.s_durata.setVisible(not (s.quanto_musica and s.musica))
        self.posa_pannello()

    def scrivi_show(self):
        """Riscrive gli elenchi del pannello: schermi, brani, spettacoli."""
        v = QGuiApplication.screens()
        self.s_schermi.setVisible(len(v) > 1)
        prima = self.s_schermo.currentText()
        self.s_schermo.clear()
        self.s_schermo.addItems(["Quello della finestra"] + [x.name() for x in v])
        self.s_schermo.setCurrentIndex(max(0, self.s_schermo.findText(prima)))

        def voce(dove, a, fai, aiuto):
            t = Tasto("chiudi", None, aiuto, fai)
            t.colora(self.tema)
            w = QWidget()
            x = riga(a, t)
            x.setStretch(0, 1)
            w.setLayout(x)
            dove.addWidget(w)
        svuota(self.s_brani)
        for i, b in enumerate(self.spettacolo.musica):
            c = os.path.isfile(b)
            t = Titolo(os.path.splitext(os.path.basename(b))[0] + ("" if c else " (non c'è più)"), objectName="" if c else "dim", toolTip=b)
            t.setMinimumWidth(40)
            voce(self.s_brani, t, lambda i=i: self.togli_brano(i), "Togli il brano")
        svuota(self.s_salvati)
        for x in self.salvati:
            t = Tasto("riprendi", x["nome"].replace("&", "&&"), x["cartella"], lambda x=x: self.apri_spettacolo(x))
            t.colora(self.tema)
            w = QWidget()
            w.setLayout(riga(t, None))
            voce(self.s_salvati, w, lambda x=x: self.togli_spettacolo(x), f"Togli «{x['nome']}» dall'elenco")
        self.segna_show()

    def scegli_musica(self):
        v, _ = QFileDialog.getOpenFileNames(self, "Scegli uno o più brani", QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation), "Musica (" + " ".join(f"*.{x} *.{x.upper()}" for x in palco.SUONI) + ")")
        if v:
            self.spettacolo.musica = self.spettacolo.musica + v
            self.scrive.start()
            self.scrivi_show()

    def togli_brano(self, i):
        self.spettacolo.musica = [b for k, b in enumerate(self.spettacolo.musica) if k != i]
        self.scrive.start()
        self.scrivi_show()

    def togli_spettacolo(self, x):
        self.salvati = [y for y in self.salvati if y is not x]
        self.imp.scrivi(spettacoli=self.salvati)
        self.scrivi_show()

    def salva_spettacolo(self):
        n = " ".join(self.s_nome.text().split())
        if not n or not self.cartella:
            return self.di("Scrivi prima un nome." if not n else "Prima apri una cartella.")
        v = self.selezionate()
        nomi = [x.percorso for x in v] if len(v) > 1 else [x.percorso for x in self.foto] if self.filtro.attivo or self.cerca.text().strip() else None
        self.salvati = [x for x in self.salvati if x["nome"] != n] + [{"nome": n, "cartella": self.cartella, "file": nomi, "titolo": self.s_titolo.text(), "scelte": self.spettacolo.dizionario()}]
        self.imp.scrivi(spettacoli=self.salvati)
        self.s_nome.clear()
        self.scrivi_show()
        self.di(f"Spettacolo «{n}» salvato.")

    def apri_spettacolo(self, x):
        c = x["cartella"]
        nome = c[len(categorie.SCHEMA):] if c.startswith(categorie.SCHEMA) else None
        if not (nome in self.catalogo.colori if nome else os.path.isdir(c)):
            return self.di(f"La {'categoria' if nome else 'cartella'} di «{x['nome']}» non c'è più.")
        self.spettacolo = regia.Spettacolo.da(x.get("scelte"))
        self.scrive.start()
        self.cerca.clear()
        self.filtro = Filtro()

        def poi():
            self.s_titolo.setText(str(x.get("titolo") or ""))
            nomi = set(x["file"]) if isinstance(x.get("file"), list) else None
            v = [y for y in self.foto if nomi is None or y.percorso in nomi]
            self.avvia_slideshow(v) if v else self.di(f"Le foto di «{x['nome']}» non ci sono più.")
        self.apri(c, None, poi)

    def avvia_slideshow(self, foto=None):
        if self.proiettore or self.confronto or self.doppioni:
            return
        scelte = self.selezionate() if len(self.selezionate()) > 1 and not (self.intero and self.intero.isVisible()) else []
        v = foto or scelte or self.foto
        if not v:
            return self.di("Qui non ci sono foto da mostrare.")
        inizio = max(0, self.corrente) if v is self.foto else 0
        s = regia.Spettacolo.da(self.spettacolo.dizionario())
        titolo, i = self.s_titolo.text().strip() or self.titolo.text(), self.s_schermo.currentIndex()
        schermi = QGuiApplication.screens()
        schermo = schermi[i - 1] if 0 < i <= len(schermi) else self.screen()

        def parti(secondi=0):
            self.durate = None
            if self.proiettore is not None:
                return
            if self.intero and self.intero.isVisible():
                self.intero.close()
            for p, t in self.pannelli:
                if p.isVisible():
                    self.apri_pannello(p)

            def finito(vista):
                self.proiettore = None
                self.tornato(None if scelte else vista)
            self.proiettore = palco.Proiettore(self, v, inizio, s, titolo, secondi, schermo, finito)
            self.proiettore.parti()
        brani = [b for b in s.musica if os.path.isfile(b)]
        if s.quanto_musica and brani and palco.QMediaPlayer:
            self.durate = palco.Durate(brani, parti, self)
        else:
            parti()

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            return super().keyPressEvent(e)
        if k == K.Key_Escape:
            aperto = next((p for p, _ in self.pannelli if p.isVisible()), None)
            if aperto:
                self.apri_pannello(aperto)
            else:
                self.griglia.setFocus()
        elif isinstance(self.focusWidget(), QLineEdit):
            if k in (K.Key_Return, K.Key_Enter):
                self.griglia.setFocus()
        elif k in (K.Key_Return, K.Key_Enter, K.Key_Space):
            self.apri_intero()
        elif k == K.Key_Delete:
            self.cestina()
        elif k == K.Key_I:
            self.informazioni()
        elif k == K.Key_F:
            self.pannello_filtri()
        elif k == K.Key_K:
            self.menu_categorie()
        elif k == K.Key_C:
            self.confronta()
        elif k == K.Key_S:
            self.avvia_slideshow()
        elif e.text() and e.text() in "012345":
            self.vota(int(e.text()))
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.imp.scrivi(lato=self.grandezza.value(), finestra=[self.width(), self.height(), self.isMaximized()], colori=self.colori.dizionario(), spettacolo=self.spettacolo.dizionario())
        for w in (self.proiettore, self.confronto, self.doppioni, self.intero):
            if w:
                w.close()
        self.lettore.svuota()
        e.accept()
