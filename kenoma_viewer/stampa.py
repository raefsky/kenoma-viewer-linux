# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""La stampa: dove va ogni foto sul foglio, l'anteprima, la stampante e il PDF."""
import os
import tempfile
from dataclasses import asdict, dataclass, replace

from PyQt6.QtCore import QFile, QMarginsF, QPointF, QRectF, QSizeF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPixmap
from PyQt6.QtWidgets import QFileDialog, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from . import immagini, sorgente
from .banco import Regola
from .pezzi import Avviso, Riquadro, Scelta, Tasto, riga, scritta
from .ritocco import numero

# Nome e misura in millimetri, in verticale.
CARTE = {"A4": (210, 297), "A3": (297, 420), "A5": (148, 210), "10 × 15 cm": (101.6, 152.4), "13 × 18 cm": (127, 177.8), "Lettera USA": (215.9, 279.4)}
GRIGLIE = {1: (1, 1), 2: (1, 2), 4: (2, 2), 6: (2, 3), 9: (3, 3), 12: (3, 4), 20: (4, 5)}
LIVELLI = (400, 800, 1600, 2400)


@dataclass(frozen=True)
class Foglio:
    carta: str = "A4"
    verso: str = "auto"
    per_foglio: int = 1
    riempi: bool = False
    margine: float = 10
    spazio: float = 5
    nomi: bool = False
    gira: bool = False

    @staticmethod
    def da(d):
        b = Foglio()
        if not isinstance(d, dict):
            return b
        return Foglio(d["carta"] if d.get("carta") in CARTE else "A4", d["verso"] if d.get("verso") in ("auto", "verticale", "orizzontale") else "auto", d["per_foglio"] if d.get("per_foglio") in GRIGLIE else 1, d.get("riempi") is True,
                      numero(d.get("margine"), 0, 30, 10), numero(d.get("spazio"), 0, 20, 5), d.get("nomi") is True, d.get("gira") is True)

    def dizionario(self):
        return asdict(self)


# --- L'impaginazione: misure in punti tipografici (72 per pollice), dall'angolo in alto a sinistra

def pt(mm):
    return mm / 25.4 * 72


def fogli(n, o):
    return -(-n // o.per_foglio)


def celle(f, o):
    c, r = GRIGLIE[o.per_foglio]
    if f[0] > f[1]:
        c, r = r, c
    m, s = pt(o.margine), pt(o.spazio)
    w, h = max(1, (f[0] - 2 * m - (c - 1) * s) / c), max(1, (f[1] - 2 * m - (r - 1) * s) / r)
    return [QRectF(m + i % c * (w + s), m + i // c * (h + s), w, h) for i in range(c * r)]


def posto(cella, misura, o):
    """(dove va la foto, lo spazio che ha, dove va il nome, girata)."""
    a = QRectF(cella.x(), cella.y(), cella.width(), max(1, cella.height() - (15 if o.nomi else 0)))
    w, h = misura or (1, 1)
    girata = o.gira and w != h and a.width() != a.height() and (w > h) != (a.width() > a.height())
    if girata:
        w, h = h, w
    k = (max if o.riempi else min)(a.width() / w, a.height() / h)
    f = QRectF(a.center().x() - w * k / 2, a.center().y() - h * k / 2, w * k, h * k)
    return f, a, QRectF(cella.x(), min(a.bottom(), f.bottom()) + 2, cella.width(), 13) if o.nomi else None, girata


def foglio(o, misure):
    """La misura del foglio, nel verso in cui le foto vengono più grandi."""
    v = tuple(pt(x) for x in CARTE[o.carta])
    h = v[::-1]
    if o.verso != "auto":
        return v if o.verso == "verticale" else h

    def area(f):
        x = replace(o, riempi=False)
        c = celle(f, x)[0]
        return sum(p.width() * p.height() for p in (posto(c, m, x)[0] for m in misure[:300]))
    return h if area(h) > area(v) * 1.001 else v


def disegna(p, pagina, foto, misure, f, o, immagine, fine=False):
    """Disegna un foglio: lo stesso per anteprima, stampante e PDF. `immagine(foto)` dà l'immagine o nulla. Falso se una foto manca."""
    p.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.TextAntialiasing)
    p.fillRect(QRectF(0, 0, *f), QColor("white"))
    bene = True
    c = QFont("sans-serif")
    c.setPixelSize(9)
    c.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    p.setFont(c)
    for cella, x in zip(celle(f, o), foto[pagina * o.per_foglio:(pagina + 1) * o.per_foglio]):
        q, spazio, nome, girata = posto(cella, misure.get(x.percorso), o)
        i = immagine(x)
        p.save()
        if i is not None and not i.isNull():
            p.setClipRect(spazio if o.riempi else q)
            if girata:
                p.translate(q.center())
                p.rotate(90)
                p.drawImage(QRectF(-q.height() / 2, -q.width() / 2, q.height(), q.width()), i, QRectF(i.rect()))
            else:
                p.drawImage(q, i, QRectF(i.rect()))
        elif i is not None or fine:
            bene = False
            p.fillRect(spazio, QColor("#e6e6e6"))
            p.setPen(QColor("#404040"))
            p.drawText(spazio, Qt.AlignmentFlag.AlignCenter, "Foto non leggibile")
        else:
            p.fillRect(q, QColor("#eeeeee"))   # sta arrivando
        p.restore()
        if nome:
            p.setPen(QColor("#404040"))
            p.drawText(nome, Qt.AlignmentFlag.AlignCenter, QFontMetricsF(c).elidedText(x.nome, Qt.TextElideMode.ElideMiddle, nome.width()))
    return bene


class VistaFoglio(QWidget):
    def __init__(self, s):
        super().__init__()
        self.s, self.pronta = s, None
        self.setMinimumSize(240, 240)

    def nuova(self):
        self.pronta = None
        self.update()

    def resizeEvent(self, e):
        self.nuova()

    def paintEvent(self, e):
        s, k = self.s, self.devicePixelRatioF()
        if self.pronta is None:
            f = s.foglio
            z = min((self.width() - 24) / f[0], (self.height() - 24) / f[1])
            m = QPixmap(max(1, round(f[0] * z * k)), max(1, round(f[1] * z * k)))
            p = QPainter(m)
            p.scale(z * k, z * k)
            disegna(p, s.pagina, s.foto, s.misure, f, s.o, s.immagine)
            p.end()
            m.setDevicePixelRatio(k)
            self.pronta = m
        p, m = QPainter(self), self.pronta
        w, h = m.width() / k, m.height() / k
        x, y = (self.width() - w) / 2, (self.height() - h) / 2
        for n in range(6):
            p.fillRect(QRectF(x - n, y - n + 2, w + 2 * n, h + 2 * n), QColor(0, 0, 0, 16))
        p.drawPixmap(QPointF(x, y), m)


class Stampa(QWidget):
    def __init__(self, f, scelte, tutte):
        super().__init__(f, Qt.WindowType.Window)
        self.f, self.tema, self.scelte, self.tutte, self.usa_tutte = f, f.tema, scelte, tutte, False
        self.o, self.pagina, self.misure, self.pronte, self.attese = Foglio.da(f.imp.leggi("stampa", {})), 0, {}, {}, set()
        self.foglio, self.lavoro, self.chiuso, self.giro = foglio(self.o, []), None, False, 0
        self.setWindowTitle("Stampa — Kenoma Viewer")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.costruisci()
        self.resize(f.size())
        self.cambiata()

    @property
    def foto(self):
        return self.tutte if self.usa_tutte else self.scelte

    @property
    def quanti(self):
        return fogli(len(self.foto), self.o)

    def costruisci(self):
        self.vista = VistaFoglio(self)
        self.t_prima, self.t_dopo, self.conta = Tasto("sinistra", None, "Foglio precedente (←)", lambda: self.vai(-1)), Tasto("destra", None, "Foglio successivo (→)", lambda: self.vai(1)), scritta("", "dim")
        sinistra = QWidget()
        v = QVBoxLayout(sinistra)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.vista, 1)
        v.addLayout(riga(None, self.t_prima, self.conta, self.t_dopo, None))
        corpo = QWidget()
        v = QVBoxLayout(corpo)
        v.setContentsMargins(0, 0, 12, 0)
        v.setSpacing(11)
        self.gruppi = []

        def gruppo(voci, adesso, fai):
            g = []
            for s, x, aiuto in voci:
                t = Tasto(None, s, aiuto, lambda x=x: fai(x))
                t.setCheckable(True)
                t.setObjectName("stretto")
                t.setMinimumWidth(40)
                g.append((t, x))
            self.gruppi.append((g, adesso))
            return [t for t, _ in g]
        if self.tutte:
            v.addLayout(riga(*gruppo([(f"Scelte ({len(self.scelte)})", False, None), (f"Tutte ({len(self.tutte)})", True, None)], lambda: self.usa_tutte, self.scegli_quali), None))
        else:
            v.addWidget(scritta(self.scelte[0].nome if len(self.scelte) == 1 else f"{len(self.scelte)} foto", "dim", True))
        v.addWidget(scritta("Foto per foglio"))
        v.addLayout(riga(*gruppo([(str(n), n, "Una foto per foglio" if n == 1 else f"{n} foto per foglio") for n in GRIGLIE], lambda: self.o.per_foglio, lambda n: self.cambia(per_foglio=n)), None, stacco=0))
        self.carta = self.f.tendina("Carta", [(n, n) for n in CARTE], lambda x: self.cambia(carta=x))
        v.addLayout(riga(scritta("Carta"), None, self.carta))
        v.addWidget(scritta("Verso del foglio"))
        v.addLayout(riga(*gruppo([("Automatico", "auto", "Quello in cui le foto vengono più grandi"), ("Verticale", "verticale", None), ("Orizzontale", "orizzontale", None)], lambda: self.o.verso, lambda x: self.cambia(verso=x)), None, stacco=0))
        v.addLayout(riga(*gruppo([("Foto intera", False, None), ("Riempi lo spazio", True, None)], lambda: self.o.riempi, lambda x: self.cambia(riempi=x)), None, stacco=0))
        nota = lambda s: scritta(s, "dim", True)
        self.n_riempi = nota("I bordi delle foto vengono un po' tagliati.")
        v.addWidget(self.n_riempi)
        self.margine = Regola("Margini", 0, 30, 1, lambda x: f"{round(x)} mm" if x else "nessuno", zero=False)
        self.margine.mossa.connect(lambda x: self.cambia(margine=x))
        self.n_margine = nota("Molte stampanti non arrivano al bordo del foglio e tagliano qualche millimetro.")
        self.spazio = Regola("Fra le foto", 0, 20, 1, lambda x: f"{round(x)} mm", zero=False)
        self.spazio.mossa.connect(lambda x: self.cambia(spazio=x))
        for w in (self.margine, self.n_margine, self.spazio):
            v.addWidget(w)
        self.scelte_si = {}
        for k, s in (("gira", "Gira le foto per farle più grandi"), ("nomi", "Nome sotto ogni foto")):
            c = self.scelte_si[k] = Scelta(s, getattr(self.o, k))
            c.tema = self.tema
            c.toggled.connect(lambda si, k=k: self.cambia(**{k: si}))
            v.addWidget(c)
        self.n_piccola = nota("")
        v.addWidget(self.n_piccola)
        self.n_privata = scritta("Attenzione: sono foto private. La carta e il PDF non sono protetti.", "accento", True)
        self.n_privata.setVisible(any(sorgente.in_cassa(x.percorso) or self.f.blocco.privata(os.path.dirname(x.percorso)) for x in self.scelte + self.tutte))
        v.addWidget(self.n_privata)
        v.addStretch(1)
        area = QScrollArea(widgetResizable=True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(corpo)
        self.barra, self.n_lavoro = QProgressBar(textVisible=False, accessibleName="Avanzamento"), nota("")
        self.barra.setFixedHeight(6)
        self.t_pdf, self.t_stampa = Tasto("foglio", "Salva PDF…", None, self.salva_pdf), Tasto("stampa", "Stampa…", "Scegli la stampante (Ctrl+P)", self.stampa, pieno=True)
        lato = Riquadro(self, self, pieno=True)
        lato.setFixedWidth(372)
        v = QVBoxLayout(lato)
        v.setContentsMargins(18, 14, 8, 16)
        v.setSpacing(10)
        x = riga(scritta("Stampa", "titolo"), None, Tasto("chiudi", "Chiudi", "Chiudi (Esc)", self.close))
        x.setContentsMargins(0, 0, 10, 0)
        v.addLayout(x)
        v.addWidget(area, 1)
        for w in (self.barra, self.n_lavoro):
            v.addWidget(w)
        x = riga(self.t_pdf, None, self.t_stampa)
        x.setContentsMargins(0, 0, 10, 0)
        v.addLayout(x)
        x = riga(sinistra, lato, stacco=14)
        x.setStretch(0, 1)
        x.setContentsMargins(14, 14, 14, 14)
        self.setLayout(x)
        self.avviso = Avviso(self)

    def vetro_grande(self):
        return None

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(self.tema.bg))

    def di(self, s):
        self.avviso.di(s)

    # --- Scelte e anteprima

    def cambia(self, **k):
        if self.lavoro:
            return self.segna()
        self.o = replace(self.o, **k)
        self.f.imp.scrivi(stampa=self.o.dizionario())
        self.cambiata()

    def scegli_quali(self, tutte):
        if not self.lavoro:
            self.usa_tutte = tutte
        self.cambiata()

    def vai(self, d):
        n = min(max(0, self.pagina + d), max(0, self.quanti - 1))
        if n != self.pagina:
            self.pagina = n
            self.cambiata()

    def di_pagina(self, n):
        return self.foto[n * self.o.per_foglio:(n + 1) * self.o.per_foglio]

    def cambiata(self):
        """Legge le misure che mancano, poi le foto di questo foglio."""
        self.pagina = min(self.pagina, max(0, self.quanti - 1))
        self.giro += 1
        g = self.giro
        manca = [x for x in list(dict.fromkeys((self.foto[:300] if self.o.verso == "auto" else []) + self.di_pagina(self.pagina))) if x.percorso not in self.misure]

        def leggi():
            r = {}
            for x in manca:
                if g != self.giro:
                    break
                try:
                    r[x.percorso] = immagini.misura(x.percorso)
                except OSError:
                    r[x.percorso] = None
            return r

        def poi(r, e):
            if self.chiuso:
                return
            self.misure.update(r or {})
            if g == self.giro:
                self.impagina()
        self.segna()
        immagini.fuori(leggi, poi) if manca else self.impagina()

    def impagina(self):
        v = self.di_pagina(self.pagina)
        self.foglio = f = foglio(self.o, [m for x in self.foto[:300] if (m := self.misure.get(x.percorso))])
        k = max(self.vista.width() / f[0], self.vista.height() / f[1]) * self.devicePixelRatioF()
        serve, punti = {}, []
        for cella, x in zip(celle(f, self.o), v):
            q, m = posto(cella, self.misure.get(x.percorso), self.o)[0], self.misure.get(x.percorso)
            n = max(q.width(), q.height())
            serve[x.percorso] = next((l for l in LIVELLI if l >= n * k), LIVELLI[-1])
            if m:
                punti.append(max(m) / (n / 72))
        self.pronte = {p: i for p, i in self.pronte.items() if p in serve and i[0] >= serve[p]}
        for x in v:
            self.chiedi(x, serve[x.percorso])
        self.n_piccola.setText(f"In questo foglio c'è una foto un po' piccola ({int(min(punti))} punti per pollice): può venire sgranata. Falla più piccola, per esempio con più foto per foglio." if punti and min(punti) < 150 else "")
        self.n_piccola.setVisible(bool(self.n_piccola.text()))
        self.vista.nuova()

    def chiedi(self, x, lato):
        k = (x.percorso, lato)
        if x.percorso in self.pronte or k in self.attese:
            return
        self.attese.add(k)

        def poi(r, e):
            self.attese.discard(k)
            if not self.chiuso and x in self.di_pagina(self.pagina):
                self.pronte[x.percorso] = lato, r[0] if r else QImage()
                self.vista.nuova()
        immagini.fuori(lambda: immagini.leggi(x.percorso, lato), poi)

    def immagine(self, x):
        return self.pronte.get(x.percorso, (0, None))[1]

    def segna(self):
        o, l = self.o, self.lavoro
        for g, adesso in self.gruppi:
            for t, x in g:
                t.setChecked(adesso() == x)
        self.carta.setCurrentText(o.carta)
        self.margine.metti(o.margine)
        self.spazio.metti(o.spazio)
        self.n_riempi.setVisible(o.riempi)
        self.n_margine.setVisible(o.margine < 5)
        self.spazio.setVisible(o.per_foglio > 1)
        self.n_piccola.setVisible(bool(self.n_piccola.text()))
        for k, c in self.scelte_si.items():
            c.blockSignals(True)
            c.setChecked(getattr(o, k))
            c.blockSignals(False)
        self.conta.setText(f"Foglio {self.pagina + 1} di {max(1, self.quanti)}")
        self.t_prima.setEnabled(self.pagina > 0)
        self.t_dopo.setEnabled(self.pagina < self.quanti - 1)
        for w in (self.barra, self.n_lavoro):
            w.setVisible(l is not None)
        for w in (self.t_pdf, self.t_stampa):
            w.setEnabled(l is None)
        if l:
            self.barra.setMaximum(l["totale"])
            self.barra.setValue(l["fatti"])
            self.n_lavoro.setText(f"{l['detto']}: {l['fatti']} di {l['totale']}. Se chiudi, si interrompe.")
        for t in self.findChildren(Tasto):
            t.colora(self.tema)

    # --- Stampante e PDF

    def consenso(self, testo, si):
        """Per le foto della cassaforte serve un sì esplicito: la carta e il PDF non sono cifrati."""
        return not any(sorgente.in_cassa(x.percorso) for x in self.foto) or self.f.domanda("Cassaforte", "Queste foto stanno nella cassaforte", testo, si, attento=True) and not self.chiuso

    def prepara(self, d):
        """Carta, verso e margini uguali all'anteprima."""
        w, h = CARTE[self.o.carta]
        nome = {"A4": QPageSize.PageSizeId.A4, "A3": QPageSize.PageSizeId.A3, "A5": QPageSize.PageSizeId.A5, "Lettera USA": QPageSize.PageSizeId.Letter}.get(self.o.carta)
        d.setPageLayout(QPageLayout(QPageSize(nome) if nome is not None else QPageSize(QSizeF(w, h), QPageSize.Unit.Millimeter, self.o.carta), QPageLayout.Orientation.Landscape if self.foglio[0] > self.foglio[1] else QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))

    def stampa(self):
        if self.lavoro:
            return
        try:
            from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
        except ImportError:
            return self.di("Qui manca la stampa: salva un PDF e stampalo da un altro programma.")
        if not self.consenso("Sulla carta le vedrà chiunque. Durante la stampa il sistema ne tiene una copia non cifrata nella coda della stampante.", "Stampa lo stesso"):
            return
        p = QPrinter(QPrinter.PrinterMode.HighResolution)
        p.setFullPage(True)
        self.prepara(p)
        p.setDocName("Foto di Kenoma Viewer")   # mai i nomi delle foto: restano nell'elenco della stampante
        d = QPrintDialog(p, self)
        d.setMinMax(1, self.quanti)
        if not self.f.dialogo(d.exec) or self.chiuso:
            return
        p.setFullPage(True)
        a, b = (p.fromPage(), p.toPage()) if p.printRange() == QPrinter.PrintRange.PageRange and p.fromPage() else (1, self.quanti)
        # Se nella finestra si è scelta un'altra carta, si impagina su quella.
        r = p.pageLayout().fullRect(QPageLayout.Unit.Point)
        self.lavora(p, (r.width(), r.height()), range(max(1, a) - 1, min(b, self.quanti)), "Mando alla stampante", lambda e: self.di(e or "Stampa inviata."))

    def salva_pdf(self):
        if self.lavoro or not self.consenso("Il PDF non è cifrato: fuori dalla cassaforte lo potrà aprire chiunque.", "Salva lo stesso"):
            return
        p, _ = self.f.dialogo(QFileDialog.getSaveFileName, self, "Salva PDF. Non contiene prompt, luogo né altri dati nascosti", os.path.join(self.f.qui, "Foto da stampare.pdf"), "PDF (*.pdf)")
        if p and not self.chiuso:
            self.scrivi_pdf(p if p.lower().endswith(".pdf") else p + ".pdf")

    def scrivi_pdf(self, p):
        """Scrive prima un file provvisorio accanto: se qualcosa va storto non resta un PDF a metà."""
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), prefix=".kenoma-")
            os.close(fd)
        except OSError:
            return self.di("Non posso scrivere in questa cartella.")
        d = QPdfWriter(tmp)
        d.setResolution(300)
        d.setCreator("Kenoma Viewer")
        d.setTitle("Foto")
        self.prepara(d)

        def fine(e):
            if not e:
                try:
                    if not os.path.getsize(tmp):
                        raise OSError
                    os.chmod(tmp, 0o644)
                    if os.path.lexists(p):
                        QFile.moveToTrash(p)   # quello di prima resta recuperabile
                    os.replace(tmp, p)
                    return self.di("PDF salvato.")
                except OSError:
                    e = "Non sono riuscito a salvare il PDF."
            try:
                os.unlink(tmp)   # solo il provvisorio creato qui
            except OSError:
                pass
            if not self.chiuso:
                self.di(e)
        self.lavora(d, self.foglio, range(self.quanti), "Preparo il PDF", fine)

    def lavora(self, dove, f, pagine, detto, fine):
        """Un foglio per volta: le foto si leggono fuori dal filo principale, così la finestra resta viva."""
        pagine, foto, o, ppi = list(pagine), self.foto, self.o, min(300, dove.resolution())
        p = QPainter()
        if not pagine or not p.begin(dove):
            return fine("La stampante non risponde.")
        l = self.lavoro = {"detto": detto, "fatti": 0, "totale": len(pagine)}
        self.segna()

        def chiudi(e):
            if e and hasattr(dove, "abort"):
                dove.abort()   # alla stampante non arriva un lavoro a metà
            p.end()
            self.lavoro = None
            if not self.chiuso:
                self.segna()
            fine(e)
            if self.chiuso:
                self.deleteLater()

        def uno():
            if self.chiuso:
                return chiudi("Interrotto.")
            if l["fatti"] == len(pagine):
                return chiudi(None)
            n = pagine[l["fatti"]]
            v = foto[n * o.per_foglio:(n + 1) * o.per_foglio]

            def leggi():
                r, m = {}, {}
                for cella, x in zip(celle(f, o), v):
                    m[x.percorso] = immagini.misura(x.percorso)
                    q = posto(cella, m[x.percorso], o)[0]
                    r[x.percorso] = immagini.leggi(x.percorso, max(16, round(max(q.width(), q.height()) / 72 * ppi)))[0]
                return r, m

            def poi(r, e):
                if self.chiuso:
                    return chiudi("Interrotto.")
                if e or any(i.isNull() for i in r[0].values()):
                    return chiudi("Una foto non si può più leggere: ho interrotto.")
                if l["fatti"] and not dove.newPage():
                    return chiudi("La stampante non risponde.")
                p.save()
                p.scale(dove.width() / f[0], dove.height() / f[1])
                disegna(p, n, foto, r[1], f, o, lambda x: r[0].get(x.percorso), True)
                p.restore()
                l["fatti"] += 1
                self.segna()
                QTimer.singleShot(0, uno)
            immagini.fuori(leggi, poi)
        uno()

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if k == K.Key_Escape:
            self.close()
        elif k in (K.Key_Right, K.Key_PageDown, K.Key_Down):
            self.vai(1)
        elif k in (K.Key_Left, K.Key_PageUp, K.Key_Up):
            self.vai(-1)
        elif k in (K.Key_Return, K.Key_Enter) or k == K.Key_P and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.stampa()
        elif k == K.Key_N:
            self.f.copri()
        elif k == K.Key_Q and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.close()
            self.f.close()

    def closeEvent(self, e):
        e.accept()
        if self.chiuso:
            return
        self.chiuso = True
        self.pronte, self.vista.pronta = {}, None
        self.f.stampa = None
        self.f.tornato()
        if not self.lavoro:
            self.deleteLater()
