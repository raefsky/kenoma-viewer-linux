# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Le schermate della cassaforte e ciò che fanno. Password e chiavi scritte qui restano solo in memoria."""
import hashlib
import os
import time
from datetime import datetime
from urllib.parse import quote

from PyQt6.QtCore import QEvent, QObject, QRectF, QStandardPaths, Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QFont, QPainter
from PyQt6.QtWidgets import (QApplication, QComboBox, QFileDialog, QGridLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QRadioButton, QScrollArea, QVBoxLayout, QWidget)

from . import cassaforte, categorie, foto as file, immagini, sorgente
from .cassaforte import Guaio
from .doppioni import una
from .pezzi import Scelta, Tasto, apri_cartella, icona, riga, scritta, stile

NOME = "Cassaforte di Kenoma Viewer"
MINUTI = (2, 10, 30, 60)
adesso = lambda: time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC))   # conta anche il tempo passato a dormire


def posto_normale():
    return os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation) or os.path.expanduser("~"), NOME)


def quante(n):
    return "1 foto" if n == 1 else f"{n} foto"


def cartella_di(p):
    return os.path.basename(os.path.dirname(p)) or "/"


def togli_miniature(p):
    """I gestori dei file tengono una miniatura in chiaro di ogni foto vista: dopo averla messa al sicuro non deve restare."""
    c = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "thumbnails")
    n = hashlib.md5(("file://" + quote(os.fsencode(p), safe="!$&'()*+,-./:=@_~")).encode(), usedforsecurity=False).hexdigest() + ".png"
    for d in ("normal", "large", "x-large", "xx-large"):
        try:
            os.unlink(os.path.join(c, d, n))
        except OSError:
            pass


class Lavoro:
    """Un'aggiunta o una copia di riserva: il filo che lavora scrive qui, la schermata legge."""

    def __init__(self):
        self.fatti = self.totale = self.gia = 0
        self.errori, self.riuscite, self.finito, self.ferma, self.cestina = [], [], False, False, False
        self.esito, self.errore, self.inizio = None, "", time.time()


def metti_dentro(x, percorsi, est, a):
    """Cifra i file uno alla volta. Gli originali vengono solo letti."""
    v = []
    for p in percorsi:   # una cartella vale per le foto che contiene, non per le sottocartelle
        if sorgente.in_cassa(p):
            continue
        try:
            v += sorted((f.percorso for f in file.elenca(p, est)), key=lambda q: file.chiave_nome(os.path.basename(q))) if os.path.isdir(p) else [p]
        except OSError as e:
            a.errori.append(f"«{os.path.basename(p)}»: {e.strerror}")
    a.totale, dentro = len(v), {}
    for y in x.elenco()[0]:
        dentro.setdefault((y.nome, y.grandezza), []).append(y.id)
    for p in v:
        if a.ferma or not x.aperta:
            break
        nome = os.path.basename(p)
        try:
            if os.path.splitext(nome)[1][1:].lower() not in est:
                raise Guaio("nonfoto", "non è un'immagine che so leggere.")
            s = os.lstat(p)
            k = (os.fsencode(nome).decode("utf-8", "replace"), s.st_size)
            # Già dentro solo se il contenuto è davvero lo stesso.
            if k in dentro and any(_stesso(x, i, p) for i in dentro[k]):
                a.gia += 1
            else:
                y = x.aggiungi(p, lambda: a.ferma)
                dentro.setdefault(k, []).append(y.id)
                q = sorgente.percorso(y.id, y.nome)
                n, c = file.leggi_voto(p), categorie.leggi(p)
                if n:
                    file.scrivi_voto(q, n)
                if c:
                    categorie.scrivi(q, c)
            a.riuscite.append(file.Foto(p, nome, s.st_size, s.st_mtime))
        except (Guaio, OSError) as e:
            if not a.ferma and getattr(e, "perche", "") != "chiusa":
                a.errori.append(f"«{nome}»: {e}")
        a.fatti += 1


def _stesso(x, id, p):
    try:
        with open(p, "rb") as f:
            return x.leggi(id) == f.read()
    except (Guaio, OSError):
        return False


class Guardiano(QObject):
    """Avvisa quando lo schermo si blocca o il PC va a dormire."""
    lascia = pyqtSignal()

    def __init__(self, padre):
        super().__init__(padre)
        self.fili = []
        try:
            from PyQt6.QtDBus import QDBusConnection, QDBusMessage
        except ImportError:
            return
        self.D = QDBusConnection

        class Orecchio(QObject):
            @pyqtSlot(QDBusMessage)
            def si(o, m):
                v = m.arguments()
                if not v or v[0] is True:
                    self.lascia.emit()
        self.o = Orecchio(self)
        for bus, nome, voci in ((QDBusConnection.BusType.SessionBus, "kenoma-guardia", [(f"org.{x}.ScreenSaver", "ActiveChanged") for x in ("freedesktop", "gnome", "xfce", "mate", "cinnamon")]),
                                (QDBusConnection.BusType.SystemBus, "kenoma-guardia-sistema", [("org.freedesktop.login1.Manager", "PrepareForSleep"), ("org.freedesktop.login1.Session", "Lock")])):
            c = QDBusConnection.connectToBus(bus, nome)
            if c.isConnected():
                self.fili.append(nome)
                for interfaccia, segnale in voci:
                    c.connect("", "", interfaccia, segnale, self.o.si)

    def basta(self):
        for n in self.fili:
            self.D.disconnectFromBus(n)
        self.fili = []


class Cassa(QScrollArea):
    def __init__(self, f):
        super().__init__()
        self.f = f
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        d = f.imp.leggi("cassaforte", {})
        t = lambda k: d.get(k) if isinstance(d.get(k), str) else ""
        self.posto, self.riserva_posto = t("posto"), t("riserva")
        self.riserva_quando = d.get("quando") if isinstance(d.get("quando"), (int, float)) else None
        self.minuti = d.get("minuti") if d.get("minuti") in MINUTI else 10
        self.x = self.nuova = self.aggiunta = self.riserva = None
        self.schermata, self.errore, self.occupata, self.giro, self.tentativi, self.attesa = None, "", False, 0, 0, 0
        self.in_arrivo, self.tolte, self.da_copiare, self.uso = [], 0, 0, 0
        self.orologio = QTimer(self, interval=5000, timeout=self.controlla_uso)
        self.passo = QTimer(self, interval=120, timeout=self.avanza)
        self.pausa = QTimer(self, interval=1000, timeout=self.aspetta)

    def salva(self):
        self.f.imp.scrivi(cassaforte={"posto": self.posto, "minuti": self.minuti, "riserva": self.riserva_posto, "quando": self.riserva_quando})

    # --- Aprire e chiudere

    def prima_schermata(self):
        """Quella giusta quando si entra."""
        self.errore = ""
        if self.x:
            self.schermata = self.schermata if self.schermata == "aggiungi" and self.aggiunta else None
        else:
            self.schermata = "inizio" if not self.posto else "chiusa" if cassaforte.esiste(self.posto) else "manca"
        if self.schermata:
            self.mostra(self.schermata)

    def entra(self, x):
        self.x = sorgente.aperta = x
        self.tentativi, self.errore, self.uso = 0, "", adesso()
        try:   # se il programma si guasta, la sua memoria non deve finire sul disco
            import resource
            resource.setrlimit(resource.RLIMIT_CORE, (0, resource.getrlimit(resource.RLIMIT_CORE)[1]))
        except (ImportError, OSError, ValueError):
            pass
        QApplication.instance().installEventFilter(self)
        self.orologio.start()

    def entrata(self, x):
        if self.x is not x:
            self.entra(x)
        self.schermata = None
        self.f.apri(sorgente.SCHEMA)
        if self.in_arrivo:
            v, self.in_arrivo = self.in_arrivo, []
            self.aggiungi(v)

    def chiudi(self):
        """Butta la chiave e ferma ciò che stava usando la cassaforte. Le viste le chiude la finestra."""
        self.giro += 1
        x, self.x, sorgente.aperta = self.x, None, None
        for a in (self.aggiunta, self.riserva):
            if a:
                a.ferma = True
        if x:
            QApplication.instance().removeEventFilter(self)
            x.chiudi()
        self.orologio.stop()
        self.passo.stop()
        self.nuova = self.aggiunta = self.riserva = None
        self.occupata, self.in_arrivo, self.errore = False, [], ""
        categorie.di_cassa.clear()
        self.svuota()

    def eventFilter(self, o, e):
        if e.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel):
            self.uso = adesso()
        return False

    def keyPressEvent(self, e):
        """Invio e Spazio appena usati qui non devono arrivare alla finestra, che aprirebbe una foto."""
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            return e.accept()
        super().keyPressEvent(e)

    @property
    def al_lavoro(self):
        return any(a and not a.finito for a in (self.aggiunta, self.riserva))

    def controlla_uso(self, ora=None):
        """Chiude dopo il tempo scelto senza usarla. Uno slideshow o un lavoro in corso contano come uso."""
        if not self.x:
            return
        ora = adesso() if ora is None else ora
        p = self.f.proiettore
        # Se il PC ha dormito nel frattempo, lo slideshow non stava andando.
        if (p and not p.regia.ferma or self.al_lavoro or self.f.video_in_corso and any(sorgente.in_cassa(y.percorso) for y in self.f.ripresa.foto)) and ora - self.uso < 60:
            self.uso = ora
        if ora - self.uso >= self.minuti * 60:
            self.f.chiudi_cassaforte()

    def lavora(self, fai, poi, butta=None):
        """Un lavoro lento fuori dal filo principale. Se intanto si è chiuso tutto, il risultato si butta."""
        if self.occupata:
            return
        g, self.occupata = self.giro, True
        self.di("Un momento…")
        self.corpo.setEnabled(False)

        def ecco(r, e):
            if g != self.giro or self.f.coperto:
                self.occupata = self.occupata and g != self.giro
                if r is not None and butta:
                    butta(r)
                return
            self.occupata = False
            self.corpo.setEnabled(True)
            self.di("")
            if e and not isinstance(e, Guaio):
                e = Guaio(getattr(e, "strerror", None) or str(e))
            poi(r, e)
        immagini.fuori(fai, ecco)

    def di(self, s):
        self.errore = s
        try:
            self.l_errore.setText(s)
            self.l_errore.setVisible(bool(s))
        except (RuntimeError, AttributeError):   # questa schermata non ha il posto per gli avvisi
            pass

    # --- Creare

    def comincia(self):
        self.nuova = {"chiave": cassaforte.nuova_chiave(), "dove": posto_normale(), "password": "", "solo": False}
        self.vai("password")

    def scegli_posto(self):
        d = self.f.dialogo(QFileDialog.getExistingDirectory, self, "Dove mettere la cassaforte?", os.path.dirname(self.nuova["dove"]))
        if d and self.nuova:
            self.nuova["dove"] = os.path.join(d, NOME)
            self.vai("password")

    def password_buona(self, a, b):
        a, b = cassaforte.normale(a), cassaforte.normale(b)
        self.di(f"La password è troppo corta: servono almeno {cassaforte.MINIMO} caratteri." if len(a) < cassaforte.MINIMO else "Le due password non sono uguali." if a != b else "")
        return not self.errore

    def password_scelta(self):
        if self.password_buona(self.a.text(), self.b.text()):
            self.nuova["password"] = self.a.text()
            self.vai("chiave")

    def conferma_chiave(self):
        """I due gruppi riscritti dal foglio. Solo se sono giusti la chiave diventa quella vera."""
        n = self.nuova
        g = n["chiave"].split()
        for i, c in ((2, self.a), (6, self.b)):
            if "".join(c.text().upper().split()) != g[i]:
                return self.di(f"Il gruppo {i + 1} non corrisponde. Ricontrolla il foglio.")
        if n["solo"]:
            x = self.x

            def fatta(_, e):
                if e:
                    return self.di(str(e))
                self.nuova = None
                self.vai("opzioni")
                self.f.di("Chiave nuova pronta. Butta il foglio vecchio.")
            return self.lavora(lambda: x.cambia(recupero=n["chiave"]), fatta)

        def creata(x, e):
            if e:
                return self.di(f"In «{cartella_di(n['dove'])}» c'è già una cartella con questo nome. Scegli un altro posto." if e.perche == "esiste" else str(e))
            self.nuova = None
            self.ricorda(n["dove"])
            self.entrata(x)
            self.f.di("Cassaforte creata.")
        # Anche se intanto si è coperto tutto: la cassaforte ormai esiste, e va ritrovata.
        self.lavora(lambda: cassaforte.crea(n["dove"], n["password"], n["chiave"]), creata, lambda x: (x.chiudi(), self.ricorda(n["dove"])))

    def ricorda(self, posto):
        self.posto = posto
        self.salva()

    # --- Aprire

    def prova(self, password=None, recupero=None):
        if self.attesa or not self.posto:
            return
        p = self.posto

        def esito(x, e):
            if not e:
                self.entra(x)
                return self.entrata(x) if recupero is None else self.vai("nuova")
            self.di(str(e))
            if e.perche == "segreto":
                self.di("Questa chiave non apre la cassaforte. Ricontrolla il foglio." if password is None else "Password sbagliata. Controlla maiuscole e lingua della tastiera.")
                self.tentativi += 1
                if self.tentativi % 3 == 0:
                    self.attesa = 11
                    self.aspetta()
                    self.pausa.start()
            (self.a.setFocus(), self.a.selectAll())
        self.lavora(lambda: cassaforte.apri(p, password, recupero), esito, lambda x: x.chiudi())

    def aspetta(self):
        self.attesa -= 1
        if self.attesa <= 0:
            self.attesa = 0
            self.pausa.stop()
        if self.schermata in ("chiusa", "recupero"):
            self.di(f"Troppi tentativi: riprova tra {self.attesa} second{'o' if self.attesa == 1 else 'i'}." if self.attesa else "Puoi riprovare.")

    def apri_con_password(self):
        p = self.a.text()
        if not p:
            return self.di("Scrivi prima la password.")
        if not self.attesa and not self.occupata:
            self.a.clear()
            self.prova(password=p)

    def apri_con_chiave(self):
        s = self.a.text()
        n = len("".join(s.split()).replace("-", ""))
        if n != 32:
            return self.di(f"Hai scritto {n} caratteri, ne servono 32.")
        if not cassaforte.pulita(s):
            return self.di("Nella chiave non ci sono O, I, L, zero e uno. Ricontrolla il foglio.")
        self.prova(recupero=s)

    def salva_password(self, attuale=None):
        if not self.password_buona(self.a.text(), self.b.text()):
            return
        x, nuova = self.x, self.a.text()

        def fai():
            if attuale is not None and not x.giusto(password=attuale):
                raise Guaio("segreto")
            x.cambia(password=nuova)

        def poi(_, e):
            if e:
                return self.di("La password attuale non è giusta." if e.perche == "segreto" else str(e))
            self.vai("opzioni") if attuale is not None else self.entrata(x)
            self.f.di("Password cambiata.")
        self.lavora(fai, poi)

    def rinnova(self):
        x, p = self.x, self.a.text()

        def poi(si, e):
            if not si:
                return self.di("La password non è giusta.")
            self.nuova = {"chiave": cassaforte.nuova_chiave(), "dove": self.posto, "password": "", "solo": True}
            self.vai("chiave")
        self.lavora(lambda: x.giusto(password=p), poi)

    def trova(self):
        d = self.f.dialogo(QFileDialog.getExistingDirectory, self, "Scegli la cartella della cassaforte", self.posto and os.path.dirname(self.posto) or os.path.expanduser("~"))
        if d:
            self.usa(d)

    def usa(self, d):
        if not cassaforte.esiste(d):
            return self.f.di("Questa cartella non è una cassaforte di Kenoma Viewer.")
        if cassaforte.e_riserva(d):
            if not self.f.domanda("Cassaforte", "Questa è una copia di riserva", "La riporto sul computer, in Immagini. La copia resta dov'è, intatta. Per aprirla serve la password che valeva quel giorno.", "Riporta sul computer"):
                return
            return self.riporta(d, posto_normale())
        self.posto = d
        self.salva()
        self.f.vai_cassaforte()

    def riporta(self, d, c):
        # Se il posto è occupato, anche da una cassaforte rovinata, non si tocca: si prende un altro nome.
        v = next(x for x in (c if n == 1 else f"{c} {n}" for n in range(1, 10_000)) if not os.path.lexists(x))

        def poi(_, e):
            if e:
                return self.di(str(e))
            self.riserva_quando = self.riserva_quando if self.riserva_posto == d else None
            self.posto, self.riserva_posto = v, d
            self.salva()
            self.f.vai_cassaforte()
            self.f.di("Cassaforte riportata sul computer.")
        self.lavora(lambda: cassaforte.ripristina(d, v), poi)

    # --- Mettere dentro

    def scegli_foto(self):
        v, _ = self.f.dialogo(QFileDialog.getOpenFileNames, self, "Scegli le foto da mettere al sicuro", QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation),
                              "Immagini (" + " ".join(f"*.{e} *.{e.upper()}" for e in sorted(self.f.est)) + ")")
        self.aggiungi(v)

    def aggiungi(self, percorsi):
        v = [p for p in percorsi if not sorgente.in_cassa(p)]
        if not v or self.f.coperto:
            return
        if not self.x:
            self.f.vai_cassaforte()
            self.in_arrivo = v
            return self.f.di("Prima apri la cassaforte." if self.posto else "Prima crea la cassaforte.")
        if self.al_lavoro:
            return self.f.di("Aspetta la fine del lavoro in corso.")
        a, x, est = Lavoro(), self.x, self.f.est
        self.aggiunta = a
        self.schermata = "aggiungi"
        self.f.apri(sorgente.SCHEMA)
        self.mostra("aggiungi")

        def poi(_, e):
            if self.aggiunta is a:
                a.finito = True
                if e:
                    a.errori.append(str(e))
                self.avanza()
        immagini.fuori(lambda: metti_dentro(x, v, est, a), poi)
        self.passo.start()

    def avanza(self):
        a = self.aggiunta if self.schermata == "aggiungi" else self.riserva
        if not self.al_lavoro:
            self.passo.stop()
        if not a or self.schermata not in ("aggiungi", "riserva"):
            return
        if a.finito:
            return self.mostra(self.schermata)
        try:
            self.barra.setMaximum(max(1, a.totale))
            self.barra.setValue(a.fatti)
            self.l_conto.setText(("Guardo le foto…" if self.schermata == "aggiungi" else "Preparo la copia…") if not a.totale else f"{a.fatti} di {a.totale}: " + ("cifrate, riaperte e confrontate con gli originali" if self.schermata == "aggiungi" else "copiate, rilette dall'altro disco e controllate"))
        except (RuntimeError, AttributeError):
            pass

    def fine_aggiunta(self):
        """Gli originali vanno nel Cestino solo se richiesto, e solo se non sono cambiati dopo la copia."""
        a, self.aggiunta, self.schermata = self.aggiunta, None, None
        detto = ""
        if a and a.cestina:
            buone = [y for y in a.riuscite if una(y.percorso) == y]
            via = self.f.nel_cestino(buone)
            for p in via:
                togli_miniature(p)
            no = len(a.riuscite) - len(via)
            detto = ("1 originale" if len(via) == 1 else f"{len(via)} originali") + " nel Cestino. Svuotalo per eliminarli davvero." if not no else f"{no} originali non spostati: erano cambiati o protetti."
        self.f.apri(sorgente.SCHEMA)
        if detto:
            self.f.di(detto)

    # --- Tirare fuori e togliere

    def porta_fuori(self):
        v = [y for y in self.f.bersaglio() if sorgente.in_cassa(y.percorso)]
        if not v:
            return self.f.di("Prima scegli una o più foto.")
        d = self.f.dialogo(QFileDialog.getExistingDirectory, self.f, "Dove le metto? Qui torneranno normali, visibili a tutti", os.path.expanduser("~"))
        if d and self.x:
            self.porta_in(v, d)

    def porta_in(self, v, d):
        x, note = self.x, set(self.f.catalogo.colori)

        def fai():
            fatte, errore = {}, None
            for y in v:
                try:
                    u = x.porta_fuori(sorgente.id_di(y.percorso), d)
                    n = file.leggi_voto(y.percorso)
                    if n:
                        file.scrivi_voto(u, n)
                    # Fuori vanno solo le categorie che fuori esistono già: quelle nate nella cassaforte restano segrete.
                    c = tuple(z for z in categorie.leggi(y.percorso) if z in note)
                    fatte[u] = c if c and not categorie.scrivi(u, c) else ()
                except Guaio as e:
                    errore = str(e)
            return fatte, errore

        def poi(r, e):
            fatte, errore = r or ({}, str(e))
            self.f.catalogo.visti(fatte)
            self.f.elenca_categorie()
            n = len(fatte)
            self.f.di(f"{n} di {len(v)} portate fuori. {errore}" if errore else "1 foto portata fuori. Nella cassaforte resta la copia cifrata." if n == 1 else f"{n} foto portate fuori. Nella cassaforte restano le copie cifrate.")
        immagini.fuori(fai, poi)

    def togli(self, v):
        n = len(v)
        if self.f.domanda("Cassaforte", f"Togliere «{v[0].nome}» dalla cassaforte?" if n == 1 else f"Togliere {n} foto dalla cassaforte?",
                          ("Resta cifrata e recuperabile" if n == 1 else "Restano cifrate e recuperabili") + " dalle Impostazioni della cassaforte, finché non " + ("la" if n == 1 else "le") + " elimini da lì.", "Togli"):
            self.togli_subito(v)

    def togli_subito(self, v):
        no, via = 0, set()
        for y in v:
            try:
                self.x.togli(sorgente.id_di(y.percorso))
                via.add(y.percorso)
            except (Guaio, AttributeError):
                no += 1
        self.f.sparite(via)
        self.f.di(f"{no} foto non tolte." if no else "Foto tolta." if len(via) == 1 else f"{len(via)} foto tolte.")

    def rimetti_tolte(self):
        n = 0
        for y in self.x.elenco(True)[0]:
            try:
                self.x.rimetti(y.id)
                n += 1
            except Guaio:
                pass
        self.vai("opzioni")
        self.f.di(f"{quante(n)} di nuovo nella cassaforte.")

    def elimina_tolte(self):
        x, n = self.x, len(self.x.elenco(True)[0])
        if not n or not self.f.domanda("Cassaforte", f"Eliminare per sempre {quante(n)}?", "Non passano dal Cestino e non si possono recuperare.", "Elimina per sempre", attento=True) or self.x is not x:
            return
        try:
            x.svuota_tolte()
            s = "Eliminate."
        except Guaio as e:
            s = str(e)
        self.vai("opzioni")
        self.f.di(s)

    def controlla(self):
        x = self.x
        self.lavora(x.controlla, lambda v, e: self.di(str(e) if e else "Tutte le foto sono sane." if not v else "Rovinate: " + ", ".join(v[:5]) + (f" e altre {len(v) - 5}" if len(v) > 5 else "") + ". Riprendile da una copia di riserva."))

    # --- Copia di riserva

    def riserva_detta(self):
        return "Ultima: " + datetime.fromtimestamp(self.riserva_quando).strftime("%d/%m/%Y, %H:%M") if self.riserva_quando else "Mai fatta"

    def scegli_riserva(self):
        u = next((p for p in (f"/media/{os.environ.get('USER', '')}", f"/run/media/{os.environ.get('USER', '')}", "/media", "/mnt") if os.path.isdir(p)), "/")
        d = self.f.dialogo(QFileDialog.getExistingDirectory, self, "Scegli un altro disco, o una cartella su un altro disco", u)
        if not d or not self.x:
            return
        try:
            stesso = os.stat(d).st_dev == os.stat(self.x.cartella).st_dev
        except OSError:
            stesso = False
        if stesso and not self.f.domanda("Copia di riserva", "È lo stesso disco della cassaforte", "Se si rompe, perdi tutte e due. Meglio un altro disco.", "Copia lo stesso", attento=True):
            return
        self.copia_riserva(d)

    def copia_riserva(self, d):
        if self.al_lavoro:
            return self.f.di("Aspetta la fine del lavoro in corso.")
        a, x = Lavoro(), self.x
        self.riserva = a
        self.mostra("riserva")

        def passo(i, n):
            a.fatti, a.totale = i, n

        def poi(r, e):
            if self.riserva is not a:
                return
            a.finito, a.esito = True, r
            if r:
                self.riserva_posto, self.riserva_quando, self.da_copiare = r.cartella, a.inizio, 0
                self.salva()
            else:
                k = getattr(e, "perche", "")
                a.errore = "Interrotta. La parte già copiata è buona: la prossima volta riprende da lì." if k == "interrotto" else "Il disco è pieno. Ciò che è già copiato è buono: libera spazio e riprova." if k == "pieno" else str(e)
            if self.schermata != "riserva":
                self.f.di("Copia di riserva pronta." if r else "Copia di riserva non finita.")
            self.avanza()
        immagini.fuori(lambda: x.copia_riserva(d, lambda: a.ferma, passo), poi)
        self.passo.start()

    # --- La chiave sulla carta

    def stampa(self):
        try:
            from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
        except ImportError:
            return self.f.di("Qui manca la stampa: scrivi la chiave a mano.")
        p = QPrinter(QPrinter.PrinterMode.HighResolution)
        p.setDocName("Foglio di Kenoma Viewer")
        d = QPrintDialog(p, self)
        if self.f.dialogo(d.exec) and self.nuova:
            q = QPainter(p)
            r = p.pageRect(QPrinter.Unit.DevicePixel)
            foglio(q, self.nuova["chiave"], r.width() / 500)
            q.end()

    # --- Schermate

    def svuota(self):
        """Toglie dalla memoria ciò che è scritto nei campi."""
        for c in self.findChildren(QLineEdit):
            c.clear()
        w = self.takeWidget()
        if w:   # potrebbe essere proprio il suo pulsante ad averci chiamati: si toglie dopo
            w.hide()
            w.setParent(self)
            w.deleteLater()
        self.setWidget(QWidget())

    def vai(self, s):
        self.errore = ""
        self.mostra(s)

    def mostra(self, s):
        self.svuota()
        self.schermata = s
        fuori, self.corpo = QWidget(), QWidget()
        self.corpo.setFixedWidth(470)
        self.v = QVBoxLayout(self.corpo)
        self.v.setContentsMargins(4, 24, 4, 24)
        self.v.setSpacing(14)
        x = QVBoxLayout(fuori)
        x.setContentsMargins(0, 0, 0, 0)
        x.addStretch(1)
        x.addLayout(riga(None, self.corpo, None))
        x.addStretch(1)
        self.l_errore = scritta("", "accento", True)
        self.l_errore.hide()
        fuoco = getattr(self, "s_" + s)()
        for b in self.corpo.findChildren(Tasto):
            b.colora(self.f.tema)
        for b in self.corpo.findChildren(Scelta):
            b.tema = self.f.tema
        self.setWidget(fuori)
        self.f.pagina()
        if fuoco and self.isVisible():
            fuoco.setFocus()
        self.di(self.errore)

    def metti(self, *v):
        for w in v:
            self.v.addWidget(w) if isinstance(w, QWidget) else self.v.addLayout(w)

    def segno(self, nome):
        w = QLabel()
        w.setPixmap(icona(nome, self.f.tema.accT, 44).pixmap(44, 44))
        return w

    def t(self, s):
        return scritta(s, None, True)

    def nota(self, s):
        return scritta(s, "dim", True)

    def campo(self, nome, segreto=True, invio=None):
        c = QLineEdit(accessibleName=nome)
        c.setEchoMode(QLineEdit.EchoMode.Password if segreto else QLineEdit.EchoMode.Normal)
        c.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu if segreto else Qt.ContextMenuPolicy.DefaultContextMenu)
        if invio:
            c.returnPressed.connect(invio)
        v = QVBoxLayout()
        v.setSpacing(5)
        v.addWidget(scritta(nome, "forte"))
        v.addWidget(c)
        self.metti(v)
        return c

    def mostra_scritto(self, *campi):
        c = Scelta("Mostra quello che scrivo")
        c.toggled.connect(lambda si: [x.setEchoMode(QLineEdit.EchoMode.Normal if si else QLineEdit.EchoMode.Password) for x in campi])
        self.metti(c)

    def doppia(self, nome, invio, altri=()):
        self.a = self.campo(nome, invio=lambda: self.b.setFocus())
        quanto = self.nota("")

        def conta():
            n = len(cassaforte.normale(self.a.text()))
            quanto.setText("Almeno 12 caratteri. Quattro parole a caso vanno benissimo." if not n else f"Ancora {12 - n} caratteri." if n < 12 else "Va bene. Più lunga è, meglio è." if n < 18 else "Ottima lunghezza.")
        self.a.textChanged.connect(conta)
        conta()
        self.metti(quanto)
        self.b = self.campo("Scrivila di nuovo", invio=invio)
        self.mostra_scritto(self.a, self.b, *altri)

    def fondo(self, indietro, torna, avanti, fai):
        self.metti(self.l_errore, riga(Tasto(None, indietro, None, torna), None, Tasto(None, avanti, None, fai, pieno=True)))

    def s_inizio(self):
        self.metti(self.segno("lucchetto"), scritta("Foto che nessun altro può aprire", "titolo"), self.t("Le foto nella cassaforte sono cifrate: senza la tua password non si vedono, nemmeno dal gestore dei file."),
                   scritta("Se perdi la password e anche la chiave di recupero, le foto sono perse. Nessuno può riaprirle, nemmeno chi ha fatto il programma.", "riquadro", True),
                   riga(Tasto(None, "Crea la cassaforte", None, self.comincia, pieno=True), Tasto(None, "Ne ho già una…", "Anche quella fatta con il Mac, o una copia di riserva", self.trova), None), self.l_errore)

    def s_password(self):
        self.metti(scritta("Scegli la password", "titolo"), self.nota("Kenoma Viewer non la salva da nessuna parte: devi ricordarla tu."))
        self.doppia("Password", self.password_scelta)
        x = riga(self.nota(f"La cassaforte starà in «{cartella_di(self.nuova['dove'])}»."), Tasto(None, "Cambia…", None, self.scegli_posto))
        x.setStretch(0, 1)
        self.metti(x)

        def indietro():
            self.nuova = None
            self.prima_schermata()
        self.fondo("Indietro", indietro, "Continua", self.password_scelta)
        return self.a

    def s_chiave(self):
        n = self.nuova
        self.metti(scritta("La tua nuova chiave di recupero" if n["solo"] else "La tua chiave di recupero", "titolo"), self.t("Serve se dimentichi la password. Compare solo adesso: stampala o scrivila su carta, e tienila lontano dal computer."))
        g = QGridLayout()
        g.setSpacing(8)
        for i, s in enumerate(n["chiave"].split()):
            w = scritta(f"{i + 1}\n{s}", "chiave")
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            g.addWidget(w, i // 4, i % 4)
        self.metti(g, self.nota("Non ci sono la lettera O, la I, la L, lo zero e l'uno: così non ci si confonde."), scritta("Meglio non fotografarla né salvarla in un file: potrebbe finire online.", "riquadro", True))

        def annulla():
            solo, self.nuova = n["solo"], None
            self.vai("opzioni") if solo else self.prima_schermata()
        self.metti(self.l_errore, riga(Tasto(None, "Stampa…", "Stampa il foglio con la chiave", self.stampa), Tasto(None, "Annulla", None, annulla), None, Tasto(None, "L'ho messa al sicuro", None, lambda: self.vai("verifica"), pieno=True)))

    def s_verifica(self):
        self.metti(scritta("Controlliamo che sia giusta", "titolo"), self.t("Guarda il foglio e scrivi questi due gruppi."))
        self.a = self.campo("Gruppo 3", False, lambda: self.b.setFocus())
        self.b = self.campo("Gruppo 7", False, self.conferma_chiave)
        self.fondo("Rivedi la chiave", lambda: self.vai("chiave"), "Usa questa chiave" if self.nuova["solo"] else "Crea la cassaforte", self.conferma_chiave)
        return self.a

    def s_chiusa(self):
        self.metti(self.segno("lucchetto"), scritta("La cassaforte è chiusa", "titolo"))
        self.a = self.campo("Password", invio=self.apri_con_password)
        self.mostra_scritto(self.a)
        self.fondo("Password dimenticata?", lambda: self.vai("recupero"), "Apri", self.apri_con_password)
        return self.a

    def s_manca(self):
        self.metti(self.segno("lucchetto"), scritta("Non trovo la cassaforte", "titolo"))
        if self.riserva_posto:
            self.metti(self.t(f"Hai una copia di riserva su «{cartella_di(self.riserva_posto)}»: se la cassaforte è persa, scegli «Cerca…» e indica quella."))
        self.metti(self.t(f"Dovrebbe essere qui:\n{self.posto}"), self.t("Se sta su un disco esterno, collegalo e riprova. Se l'hai spostata, indicami dov'è."),
                   riga(Tasto(None, "Riprova", None, self.f.vai_cassaforte, pieno=True), Tasto("cartella", "Cerca…", None, self.trova), Tasto(None, "Creane un'altra", None, self.comincia), None), self.l_errore)

    def s_recupero(self):
        self.metti(scritta("Apri con la chiave di recupero", "titolo"), self.t("Scrivi gli 8 gruppi che hai sul foglio. Spazi e maiuscole non contano."))
        self.a = self.campo("Chiave di recupero", False, self.apri_con_chiave)
        self.fondo("Indietro", lambda: self.vai("chiusa"), "Continua", self.apri_con_chiave)
        self.metti(riga(Tasto(None, "Non ho più nemmeno la chiave", None, lambda: self.vai("persa")), None))
        return self.a

    def s_nuova(self):
        self.metti(scritta("Chiave giusta. Scegli una nuova password", "titolo"), self.nota("Le foto non cambiano. La chiave sul foglio continua a valere."))
        self.doppia("Nuova password", self.salva_password)
        self.fondo("Annulla", self.f.chiudi_cassaforte, "Salva e apri", self.salva_password)
        return self.a

    def s_persa(self):
        self.metti(scritta("Senza password e senza chiave non si apre", "titolo"), self.t("Non c'è una scorciatoia: se ci fosse, potrebbe usarla anche chiunque altro.\n\nPrima di rinunciare prova così:\n•  cerca il foglio dove tieni i documenti;\n•  prova vecchie password, anche con maiuscole diverse;\n•  cerca gli originali nel Cestino o nei tuoi backup."),
                   self.nota("La cassaforte resta dov'è: se un giorno ritrovi la chiave, si apre ancora."), riga(Tasto(None, "Torna alla password", None, lambda: self.vai("chiusa"), pieno=True), None))

    def s_cambia(self):
        self.metti(scritta("Cambia la password", "titolo"))
        c = self.c = self.campo("Password attuale", invio=lambda: self.a.setFocus())
        fai = lambda: self.salva_password(c.text())
        self.doppia("Nuova password", fai, (c,))
        self.metti(self.nota("Una vecchia copia della cassaforte si apre ancora con la password vecchia."))
        self.fondo("Annulla", lambda: self.vai("opzioni"), "Cambia", fai)
        return c

    def s_rinnova(self):
        self.metti(scritta("Crea una nuova chiave", "titolo"), self.t("Quella vecchia smetterà di valere appena confermi la nuova."))
        self.a = self.campo("La tua password", invio=self.rinnova)
        self.fondo("Annulla", lambda: self.vai("opzioni"), "Continua", self.rinnova)
        return self.a

    def s_aggiungi(self):
        a = self.aggiunta
        if not a.finito:
            return self.s_lavoro("Metto al sicuro le foto", a)
        ok = len(a.riuscite)
        self.metti(scritta(f"{quante(ok)} al sicuro", "titolo"))
        if ok:
            self.metti(self.t("Le ho riaperte: sono identiche agli originali." + ("" if not a.gia else " 1 c'era già." if a.gia == 1 else f" {a.gia} c'erano già.")))
        if a.ferma:
            self.metti(self.t("Hai interrotto: le altre non sono state toccate."))
        if a.errori:
            self.metti(scritta("Non aggiunte:\n" + "\n".join(a.errori[:6]) + (f"\ne altre {len(a.errori) - 6}" if len(a.errori) > 6 else ""), "accento", True))
        if ok:
            self.metti(scritta("E gli originali?", "forte"))
            for s, n, v in (("Lasciali dove sono", "Dal gestore dei file si vedono ancora.", False), ("Sposta gli originali nel Cestino", "Spariscono davvero solo quando svuoti il Cestino. Possono restare nei tuoi backup.", True)):
                r = QRadioButton(s)
                r.setChecked(v == a.cestina)
                r.toggled.connect(lambda si, v=v: setattr(a, "cestina", v) if si else None)
                n = self.nota(n)
                n.setContentsMargins(26, 0, 0, 0)
                x = QVBoxLayout()
                x.setSpacing(1)
                x.addWidget(r)
                x.addWidget(n)
                self.metti(x)
        self.metti(riga(Tasto(None, "Fatto", None, self.fine_aggiunta, pieno=True), None))

    def s_lavoro(self, titolo, a, altro=None):
        self.barra, self.l_conto = QProgressBar(textVisible=False), self.nota("")
        self.barra.setFixedHeight(6)
        self.metti(scritta(titolo, "titolo"), self.barra, self.l_conto)
        if altro:
            self.metti(self.t(altro))
        self.metti(riga(Tasto(None, "Interrompi", None, lambda: setattr(a, "ferma", True)), None))
        self.avanza()

    def s_opzioni(self):
        try:
            self.tolte = len(self.x.elenco(True)[0])
        except (Guaio, AttributeError):
            self.tolte = 0
        self.metti(scritta("Impostazioni della cassaforte", "titolo"))

        def voce(nome, nota, *tasti):
            v = QVBoxLayout()
            v.setSpacing(1)
            v.addWidget(scritta(nome))
            v.addWidget(self.nota(nota))
            x = riga(*tasti)
            x.insertLayout(0, v, 1)
            self.metti(x)
        m = QComboBox(accessibleName="Si chiude da sola dopo")
        for n in MINUTI:
            m.addItem(f"{n} minuti", n)
        m.setCurrentIndex(MINUTI.index(self.minuti))
        m.activated.connect(lambda i: (setattr(self, "minuti", MINUTI[i]), self.salva()))
        voce("Si chiude da sola dopo", "Se non la usi, e quando lo schermo si blocca", m)
        voce("Password", "Chiede prima quella attuale", Tasto(None, "Cambia…", None, lambda: self.vai("cambia")))
        voce("Chiave di recupero", "Se perdi il foglio: la vecchia smette di valere", Tasto(None, "Creane una nuova…", None, lambda: self.vai("rinnova")))
        voce("Foto tolte", "Nessuna" if not self.tolte else f"{self.tolte}, ancora recuperabili", *([Tasto(None, "Rimetti", None, self.rimetti_tolte), Tasto(None, "Elimina…", None, self.elimina_tolte)] if self.tolte else []))
        voce("Salute delle foto", "Rilegge tutto e cerca file rovinati", Tasto(None, "Controlla", None, self.controlla))
        voce("Dove si trova", f"{cartella_di(self.posto)} › {os.path.basename(self.posto)}", Tasto(None, "Mostra", None, lambda: apri_cartella(os.path.dirname(self.posto), self.di)))
        voce("Copia di riserva", self.riserva_detta(), Tasto(None, "Apri…", None, self.vai_riserva))
        if not self.riserva_quando:
            self.metti(scritta("Non hai ancora una copia di riserva: se il disco si rompe, le foto sono perse.", "riquadro", True))
        self.metti(self.l_errore, riga(Tasto(None, "Torna alle foto", None, self.f.vai_cassaforte, pieno=True), None))

    def vai_riserva(self):
        if self.riserva and self.riserva.finito:
            self.riserva = None
        try:
            self.da_copiare = sum(not self.riserva_quando or y.aggiunta > self.riserva_quando for y in self.x.elenco()[0])
        except Guaio:
            self.da_copiare = 0
        self.vai("riserva")

    def s_riserva(self):
        a = self.riserva
        if a and not a.finito:
            return self.s_lavoro("Copia di riserva", a, "Non scollegare il disco. Se chiudi la cassaforte la copia si ferma, e riprende la volta dopo.")
        self.metti(scritta("Copia di riserva", "titolo"))
        if a and a.esito:
            e = a.esito
            n = e.nuove + e.gia + e.riparate
            s = f"La copia è pronta: {quante(n)} " + ("riletta e sana." if n == 1 else "rilette e sane.")
            if e.gia and e.nuove:
                s += " 1 era nuova." if e.nuove == 1 else f" {e.nuove} erano nuove."
            if e.riparate:
                s += " 1 nella copia era rovinata: l'ho riparata." if e.riparate == 1 else f" {e.riparate} nella copia erano rovinate: le ho riparate."
            self.metti(scritta(s, "riquadro", True))
            if e.rovinate:
                self.metti(scritta("Queste sono rovinate nella cassaforte e non sono state copiate. Se la copia ne aveva già una versione buona, è rimasta lì:\n" + "\n".join(e.rovinate[:6]), "accento", True))
            if e.conservate:
                self.metti(self.nota("1 foto che hai eliminato resta cifrata nella copia, fra le tolte." if e.conservate == 1 else f"{e.conservate} foto che hai eliminato restano cifrate nella copia, fra le tolte."))
        else:
            self.metti(self.t("Copia la cassaforte su un altro disco. Resta cifrata anche lì e si apre con la stessa password. Ogni foto viene riletta e controllata."))
            if a and a.errore:
                self.metti(scritta(a.errore, "accento", True))
        ce = cassaforte.e_riserva(self.riserva_posto)
        if self.riserva_quando:
            self.metti(self.nota(f"{self.riserva_detta()}, su «{cartella_di(self.riserva_posto)}»." + ("" if not self.da_copiare else " 1 foto nuova da copiare." if self.da_copiare == 1 else f" {self.da_copiare} foto nuove da copiare.")))
            if not ce:
                self.metti(self.nota("Adesso quel disco non è collegato."))
        v = [Tasto(None, "Aggiorna la copia", None, lambda: self.copia_riserva(self.riserva_posto), pieno=True), Tasto(None, "Altro disco…", None, self.scegli_riserva)] if ce else [Tasto(None, "Scegli il disco…", None, self.scegli_riserva, pieno=True)]
        self.metti(riga(*v, None, Tasto(None, "Indietro", None, lambda: self.vai("opzioni"))))


def foglio(p, chiave, k):
    """Disegna il foglio con la chiave; `k` è quanti punti della stampante vale un punto del disegno."""
    def scrivi(s, x, y, w, h, grande, forte=False, fissa=False):
        f = QFont("monospace" if fissa else "sans-serif")
        f.setPixelSize(max(1, round(grande * k)))
        f.setBold(forte)
        p.setFont(f)
        p.drawText(QRectF(x * k, y * k, w * k, h * k), Qt.TextFlag.TextWordWrap, s)
    scrivi("Chiave di recupero della cassaforte di Kenoma Viewer", 0, 0, 500, 30, 16, True)
    scrivi("Creata il " + datetime.now().strftime("%d/%m/%Y"), 0, 30, 500, 20, 11)
    for i, g in enumerate(chiave.split()):
        scrivi(str(i + 1), i % 4 * 122, 70 + i // 4 * 62, 100, 16, 10)
        scrivi(g, i % 4 * 122, 84 + i // 4 * 62, 120, 36, 24, True, True)
    scrivi("Serve se dimentichi la password: in Kenoma Viewer scegli «Password dimenticata?» e scrivi questi 8 gruppi.\n\nChi ha questo foglio può aprire la cassaforte. Tienilo lontano dal computer, non fotografarlo e non scriverci sopra la password.\n\n"
           "Se perdi sia la password sia questo foglio, le foto non si possono più aprire.", 0, 210, 500, 260, 12)
