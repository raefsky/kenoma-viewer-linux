# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Il pannello dei lavori in serie."""
import os
from dataclasses import replace

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QFileDialog, QLineEdit, QProgressBar, QVBoxLayout, QWidget

from . import uscita
from .banco import Regola, SceltaFiligrana
from .pezzi import Pannello, Scelta, Tasto, apri_cartella, riga, scritta
from .ritocco import Ritocco


class PannelloSerie(Pannello):
    def __init__(self, f, chiudi):
        super().__init__(f, "Lavori in serie", chiudi)
        self.o, self.dove, self.officina = uscita.Opzioni.da(f.imp.leggi("serie", {})), None, None
        v = self.v
        self.quante = scritta("", "dim", True)
        v.addWidget(self.quante)
        self.formato = f.tendina("Formato", uscita.FORMATI, lambda x: self.cambia(formato=x))
        v.addLayout(riga(scritta("Formato"), None, self.formato))
        self.qualita = Regola("Qualità", 0.5, 1, 100, zero=False)
        self.qualita.mossa.connect(lambda x: self.cambia(qualita=x))
        v.addWidget(self.qualita)
        self.lato = f.tendina("Lato lungo", [("Invariato" if not n else f"{n} punti", n) for n in uscita.LATI], lambda x: self.cambia(lato=x))
        v.addLayout(riga(scritta("Lato lungo"), None, self.lato))
        self.n_lato = scritta("Le immagini più piccole non vengono ingrandite.", "dim", True)
        v.addWidget(self.n_lato)
        v.addWidget(scritta("Nuovo nome"))
        self.nome = QLineEdit(placeholderText="Lascia vuoto per tenere i nomi", accessibleName="Nuovo nome", maxLength=100)
        self.nome.textChanged.connect(lambda *_: self.segna())
        self.esempio = scritta("", "dim", True)
        v.addWidget(self.nome)
        v.addWidget(self.esempio)
        self.conserva = Scelta("Conserva prompt e dati", aiuto="Compreso il luogo, se c'è")
        self.conserva.toggled.connect(lambda si: self.cambia(conserva=si))
        self.colori = Scelta("Usa i colori dell'ultimo ritocco")
        self.con_firma = Scelta("Filigrana")
        self.con_firma.toggled.connect(lambda *_: self.segna())
        self.firma = SceltaFiligrana(f)
        self.firma.cambiata.connect(self.cambia_firma)
        for w in (self.conserva, self.colori, self.con_firma, self.firma):
            v.addWidget(w)
        self.cartella = scritta("", "dim", True)
        v.addLayout(riga(scritta("Cartella"), None, Tasto(None, "Cambia…", "Dove mettere le copie", self.scegli)))
        v.addWidget(self.cartella)
        self.attento = scritta("Attenzione: le foto sono private, ma la cartella scelta no.", "accento", True)
        v.addWidget(self.attento)
        self.lavoro = QWidget()
        x = QVBoxLayout(self.lavoro)
        x.setContentsMargins(0, 0, 0, 0)
        self.barra, self.detto = QProgressBar(textVisible=False, accessibleName="Avanzamento"), scritta("", None, True)
        self.barra.setFixedHeight(6)
        x.addWidget(self.barra)
        x.addWidget(self.detto)
        self.t_mostra = Tasto("cartella", "Mostra", "Apri la cartella delle copie", self.mostra_cartella)
        x.addLayout(riga(None, self.t_mostra))
        v.addWidget(self.lavoro)
        self.t_ferma = Tasto("ferma", "Interrompi", None, self.ferma)
        self.t_avvia = Tasto("riprendi", "Crea le copie", None, self.avvia, pieno=True)
        v.addLayout(riga(None, self.t_ferma, self.t_avvia))
        v.addStretch(1)

    @property
    def al_lavoro(self):
        return self.officina is not None and not self.officina.finito

    @property
    def foto(self):
        v = self.f.selezionate()
        return v if len(v) > 1 else list(self.f.foto)

    @property
    def destinazione(self):
        """Nulla se bisogna sceglierla: in una categoria le foto vengono da cartelle diverse."""
        f = self.f
        return self.dove or (None if not f.cartella or f.in_categoria or f.in_cassa else os.path.join(f.cartella, "Copie"))

    def cambia(self, **k):
        self.o = replace(self.o, **k)
        self.f.imp.scrivi(serie=self.o.dizionario())
        self.segna()

    def cambia_firma(self, x):
        self.f.filigrana = x
        self.f.scrive.start()

    def cartella_nuova(self):
        """Si è aperta un'altra cartella: la destinazione scelta valeva per quella di prima."""
        self.dove = None
        if not self.al_lavoro:
            self.officina = None
        self.segna()

    def segna(self):
        f, o, v, n = self.f, self.o, self.foto, len(self.f.selezionate())
        self.quante.setText(("Per i lavori in serie porta prima le foto fuori dalla cassaforte." if f.in_cassa else f"{n} immagini selezionate. Gli originali non cambiano." if n > 1 else
                             f"Tutte le {len(v)} immagini in vista. Per sceglierne alcune, selezionale prima. Gli originali non cambiano."))
        self.formato.setCurrentIndex(max(0, self.formato.findData(o.formato)))
        self.lato.setCurrentIndex(max(0, self.lato.findData(o.lato)))
        self.qualita.metti(o.qualita)
        self.qualita.setVisible(o.formato != "png")
        self.n_lato.setVisible(o.lato > 0)
        self.conserva.blockSignals(True)
        self.conserva.setChecked(o.conserva)
        self.conserva.blockSignals(False)
        self.colori.setVisible(f.ultimi_colori is not None)
        self.firma.setVisible(self.con_firma.isChecked())
        self.firma.mostra(f.filigrana)
        d = self.destinazione
        self.esempio.setText("Esempio: " + uscita.nomi(v[:1], d or "/", self.nome.text(), o.formato)[0] if v and not f.in_cassa else "")
        self.cartella.setText("Da scegliere." if d is None else self.dove or "«Copie», dentro questa cartella.")
        self.attento.setVisible(bool(self.dove and f.cartella and not f.in_cassa and not f.in_categoria and f.blocco.privata(f.cartella) and not f.blocco.privata(self.dove)))
        l = self.officina
        self.lavoro.setVisible(l is not None)
        if l:
            self.barra.setMaximum(max(1, l.totale))
            self.barra.setValue(l.fatti)
            self.detto.setText(f"{l.fatti} di {l.totale}" if not l.finito else self.riassunto())
        self.t_mostra.setVisible(bool(l and l.finito and l.copie))
        self.t_ferma.setVisible(self.al_lavoro)
        self.t_avvia.setVisible(not self.al_lavoro)
        self.t_avvia.setEnabled(bool(v) and not f.in_cassa)
        f.posa_pannello()
        QTimer.singleShot(0, f.posa_pannello)

    def riassunto(self):
        l, n = self.officina, len(self.officina.copie)
        s = ("Interrotto: " if l.interrotto else "") + ("1 copia pronta" if n == 1 else f"{n} copie pronte") + (f", {len(l.errori)} non riuscite:" if l.errori else ".")
        return "\n".join([s] + l.errori[:4] + ([f"e altre {len(l.errori) - 4}."] if len(l.errori) > 4 else []))

    def scegli(self):
        p = self.f.dialogo(QFileDialog.getExistingDirectory, self.f, "Dove mettere le copie?", self.dove or self.f.qui)
        if p:
            self.dove = p
            self.segna()

    def avvia(self):
        f, v, d = self.f, self.foto, self.destinazione
        if self.al_lavoro:
            return
        if f.in_cassa:
            return f.di("Per i lavori in serie porta prima le foto fuori dalla cassaforte.")
        if not v:
            return f.di("Qui non ci sono foto da copiare.")
        x = f.filigrana
        if self.con_firma.isChecked() and (x.vuota or not x.pronta):
            return f.di("Scrivi il testo della filigrana, o scegli un logo." if x.vuota else "Non trovo più il logo della filigrana.")
        if d is None:
            return f.di("Scegli prima la cartella delle copie, con «Cambia…».")
        r = (self.colori.isChecked() and f.ultimi_colori) or Ritocco()
        if self.con_firma.isChecked():
            r = r.con(firma=x)
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            return f.di("Non posso creare la cartella delle copie.")
        self.officina = uscita.Officina(f.cartella, d, len(v))
        self.officina.avvia(list(zip(v, uscita.nomi(v, d, self.nome.text(), self.o.formato))), r, self.o, self.avanza)
        self.segna()

    def avanza(self, l):
        """Una foto in più. Se nel frattempo il lavoro è stato chiuso, non interessa più."""
        for p in l.copie.values():
            if p not in l.viste:
                l.viste.add(p)
                self.f.nata(p)
        if l is not self.officina:
            return
        self.segna()
        if l.finito and not l.in_corso:
            self.f.rileggi_albero(l.cartella)
            if not self.isVisible():
                self.f.di(f"Copie pronte: {len(l.copie)}" + (f", non riuscite: {len(l.errori)}." if l.errori else "."))

    def ferma(self):
        if self.al_lavoro:
            self.officina.ferma()
            self.segna()

    def dimentica(self):
        """Le foto di questo lavoro sono tornate private: si ferma e sparisce dal pannello."""
        if self.officina:
            self.officina.ferma()
            self.officina = None
            self.segna()

    def mostra_cartella(self):
        apri_cartella(self.officina.cartella, self.f.di)
