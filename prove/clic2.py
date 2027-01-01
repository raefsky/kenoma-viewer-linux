# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Clic veri su XFCE, seconda parte: ritocco, lavori in serie, stampa e video."""
import os
import struct
import wave

from mano import *
import immagini_finte
from PIL import Image, ImageDraw
from PyQt6.QtWidgets import QDialog, QMessageBox
from kenoma_viewer import filmato
from kenoma_viewer.banco import POSTI, RAPPORTI, Nome

I = os.path.join(CASA, "Immagini")
immagini_finte.crea(I, 6)
os.unlink(os.path.join(I, "grande.jpg"))
Image.new("RGBA", (200, 100), (255, 0, 0, 255)).save(os.path.join(CASA, "logo.png"))
i = Image.new("RGB", (1000, 1000), (205, 160, 135))
d = ImageDraw.Draw(i)
for q, c in (((400, 440, 600, 560), (240, 238, 235)), ((445, 445, 555, 555), (95, 70, 50)), ((470, 470, 530, 530), (200, 30, 35)), ((150, 150, 170, 170), (30, 20, 20))):
    d.ellipse(q, c)
i.save(os.path.join(I, "occhio.png"))
modale = QApplication.activeModalWidget


def prova(f):
    barra = lambda n, **k: clic(n, lambda: f, **k)

    def filigrana(P, x_, prefisso):
        """I comandi della filigrana, uguali nel ritocco e nei lavori in serie."""
        W = lambda: P().firma
        p(prefisso + "scrive il testo", lambda: scrivi_in("Testo della filigrana", "Kenoma", W), lambda: x_().testo == "Kenoma")
        p(prefisso + "Scuro", lambda: clic("Testo chiaro o scuro", W), lambda: x_().scura)
        p(prefisso + "Chiaro", lambda: clic("Testo chiaro o scuro", W), lambda: not x_().scura)
        for k, n in enumerate(POSTI):
            p(prefisso + n, lambda: clic(n, W), lambda: x_().posto == k)
        p(prefisso + "Ripetuta", lambda: clic("Ripetuta", W), lambda: x_().posto == 9)
        for n, k in (("Grandezza", "grandezza"), ("Forza", "forza")):
            p(prefisso + n, lambda: trascina(n, 0.7, W), lambda: 0.6 < getattr(x_(), k) < 0.8)
        if not gui(lambda: x_().logo):
            p(prefisso + "Logo, Annulla", lambda: (clic("Logo", W), file(None, "")), lambda: not x_().usa_logo and W().t_testo.isChecked() and not W().t_logo.isChecked())
            p(prefisso + "Logo", lambda: (clic("Logo", W), file(os.path.join(CASA, "logo.png"), "Apri")), lambda: x_().usa_logo and x_().pronta)
        else:
            p(prefisso + "Logo", lambda: clic("Logo", W), lambda: x_().usa_logo)
        p(prefisso + "Cambia…, Annulla", lambda: (clic("Scegli un altro logo", W), file(None, "")), lambda: x_().usa_logo and x_().logo)
        p(prefisso + "Testo", lambda: clic("Testo", W), lambda: not x_().usa_logo)

    def ritocco():
        b = lambda: f.banco
        r = lambda: f.banco.r
        fermo = lambda: aspetta(lambda: f.banco.immagine is not None and not f.banco.in_corso and not f.banco.da_rifare)
        p("Ritocca", lambda: (miniatura("foto 1.jpg"), barra("Ritocca")), lambda: f.banco.isActiveWindow() and f.banco.immagine is not None)
        p("Ruota a sinistra", lambda: clic("Ruota a sinistra"), lambda: r().quarti == 3)
        p("Ruota a destra", lambda: clic("Ruota a destra"), lambda: r().quarti == 0)
        p("Specchia", lambda: clic("Specchia"), lambda: r().specchio)
        p("Annulla", lambda: clic("Annulla (Ctrl"), lambda: not r().specchio)
        p("Ripeti", lambda: clic("Ripeti (Ctrl"), lambda: r().specchio)
        p("Ctrl+Z", lambda: tasto("ctrl+z"), lambda: not r().specchio)
        p("Ctrl+Maiusc+Z", lambda: tasto("ctrl+shift+z"), lambda: r().specchio)
        p("Ritaglia", lambda: clic("Ritaglia"), lambda: b().ritaglia)
        for n, k in RAPPORTI:
            p(f"rapporto {n}", lambda: clic(n), lambda: abs(r().rapporto - k) < 1e-6 and next(t for t, z in b().t_rapporti if z == k).isChecked())
        p("Orizzontale o verticale", lambda: clic("Orizzontale o verticale"), lambda: 0 < r().rapporto < 1)
        fermo()
        scatta("e1-ritaglio")
        prima = gui(lambda: r().taglio)

        def maniglia():
            def g():
                t = b().tela
                a, c = t.mapToGlobal(t.maniglia((1, 1)).toPoint()), t.mapToGlobal(t.maniglia((-1, -1)).toPoint())
                return (a.x(), a.y()), (round(a.x() + (c.x() - a.x()) * 0.3), round(a.y() + (c.y() - a.y()) * 0.3))
            tira(*gui(g))
        p("trascina la maniglia", maniglia, lambda: r().taglio[2] < prima[2] - 0.02)
        prima = gui(lambda: r().taglio)

        def dentro():
            g = gui(lambda: b().tela.mapToGlobal(b().tela.riquadro().center().toPoint()))
            tira((g.x(), g.y()), (g.x() + 40, g.y() + 20))
        p("sposta il riquadro", dentro, lambda: r().taglio[:2] != prima[:2] and abs(r().taglio[2] - prima[2]) < 1e-6)
        p("Tutto", lambda: clic("Toglie il ritaglio"), lambda: r().taglio == (0, 0, 1, 1))
        p("Fatto", lambda: clic("Fatto"), lambda: not b().ritaglia)
        for n, k in (("Raddrizza", "angolo"), ("Luminosità", "luce"), ("Contrasto", "contrasto"), ("Ombre", "ombre"), ("Luci", "luci"), ("Calore", "calore"), ("Saturazione", "saturazione"), ("Nitidezza", "nitidezza")):
            p(n, lambda: trascina(n, 0.7), lambda: getattr(r(), k) > 0.1)
        p("doppio clic sul nome lo azzera", lambda: clic_su(lambda: next(x for x in b().findChildren(Nome) if x.text() == "Calore"), volte=2), lambda: r().calore == 0)
        p("Automatico", lambda: clic("Automatico"), lambda: True)
        p("Bianco e nero", lambda: clic("Bianco e nero"), lambda: r().saturazione == -1 and b().t_bn.isChecked())
        p("di nuovo a colori", lambda: clic("Bianco e nero"), lambda: r().saturazione == 0)
        p("Vedi l'originale", lambda: clic("Vedi l'originale"), lambda: b().originale)
        scatta("e2-originale")
        p("torna al ritocco", lambda: clic(gui(lambda: nome(b().t_prima))), lambda: not b().originale)
        p("Ingrandisci", lambda: clic("Ingrandisci o torna"), lambda: b().zoom > 1)
        scatta("e3-ingrandita")
        p("torna intera", lambda: clic("Ingrandisci o torna"), lambda: b().zoom == 1)
        p("rotella", lambda: (clic_su(lambda: b().tela), x("click", 4)), lambda: b().zoom > 1)
        p("torna intera", lambda: clic("Ingrandisci o torna"), lambda: b().zoom == 1)
        p("Azzera tutto", lambda: clic("Azzera tutto"), lambda: r().neutro)
        p("Filigrana", lambda: clic("Filigrana"), lambda: r().firma is not None and b().firma.isVisible())
        filigrana(b, lambda: r().firma, "filigrana: ")
        fermo()
        scatta("e4-filigrana")
        for j in (1, 2, 0):
            p(f"formato {j}", lambda: scegli_in("Formato della copia", j), lambda: True)
        p("Conserva, spento", lambda: clic("Conserva prompt e dati"), lambda: not b().opzioni.conserva)
        p("Conserva, acceso", lambda: clic("Conserva prompt e dati"), lambda: b().opzioni.conserva)
        p("Salva una copia", lambda: clic("Salva una copia"), lambda: b().ultima and os.path.exists(b().ultima), 15)
        scatta("e5-salvata")
        p("Copri tutto", lambda: clic("Copri tutto"), lambda: f.coperto and not b().isVisible())
        p("Torna alle immagini", lambda: clic("Torna alle immagini", lambda: f), lambda: not f.coperto and b().isVisible() and b().isActiveWindow())
        p("Specchia e Chiudi, poi Annulla", lambda: (clic("Specchia"), clic("Chiudi"), aspetta(lambda: isinstance(modale(), QMessageBox)), scatta("e6-chiudere"), clic("Annulla")), lambda: f.banco is not None and modale() is None)
        p("Chiudi senza salvare", lambda: (clic("Chiudi"), aspetta(lambda: isinstance(modale(), QMessageBox)), clic("Chiudi senza salvare")), lambda: f.banco is None and f.isActiveWindow())
    sezione("Ritocco", ritocco)

    def correzioni():
        b = lambda: f.banco

        def tela(u, v, **k):
            clic_su(lambda: b().tela, None, **k) if u is None else premi(*gui(lambda: (lambda g: (g.x(), g.y()))(b().tela.mapToGlobal(b().tela.vista((u, v)).toPoint()))), **k)
        p("Ritocca", lambda: (miniatura("occhio.png"), barra("Ritocca")), lambda: b().isActiveWindow() and b().immagine is not None)
        p("Occhi rossi", lambda: clic("Occhi rossi"), lambda: b().strumento == "occhio" and b().r_raggio.isVisible())
        p("grandezza del cerchio", lambda: trascina("Grandezza", 0.55, lambda: b().r_raggio), lambda: 0.035 < b().r_raggio.c.value() / 1000 < 0.055)
        p("clic sull'occhio", lambda: tela(0.5, 0.5), lambda: len(b().r.tocchi) == 1)
        p("Timbro", lambda: clic("Timbro"), lambda: b().strumento == "timbro" and not b().t_occhi.isChecked())
        p("clic sulla macchia", lambda: tela(0.16, 0.16), lambda: len(b().r.tocchi) == 2)
        p("Ctrl-clic", lambda: tela(0.3, 0.8, con="ctrl"), lambda: b().fonte is not None)
        scatta("e7-correzioni")
        p("il timbro si spegne", lambda: clic("Timbro"), lambda: not b().strumento)
        p("Salva una copia", lambda: clic("Salva una copia"), lambda: b().ultima, 15)
        p("la X della finestra", lambda: tasto("alt+F4"), lambda: f.banco is None and f.isActiveWindow())
    sezione("Timbro e occhi rossi", correzioni)

    def serie():
        P = lambda: f.pan_serie
        o = lambda: f.pan_serie.o
        p("apre Lavori in serie", lambda: (miniatura("foto 1.jpg"), miniatura("foto 3.jpg", con="shift"), barra("Lavori in serie")), lambda: P().isVisible() and "3 immagini" in P().quante.text())
        scatta("f1-serie")
        for j in (2, 1, 0):
            p(f"formato {j}", lambda: scegli_in("Formato", j, P), lambda: P().formato.currentIndex() == j and o().formato == P().formato.itemData(j))
        prima = gui(lambda: o().qualita)
        p("Qualità", lambda: trascina("Qualità", 0.4, P), lambda: o().qualita != prima)
        p("Lato lungo", lambda: scegli_in("Lato lungo", 2, P), lambda: o().lato > 0 and P().n_lato.isVisible())
        p("Nuovo nome", lambda: scrivi_in("Nuovo nome", "Gita", P), lambda: "Gita 001" in P().esempio.text())
        p("Conserva, spento", lambda: clic("Conserva prompt e dati", P), lambda: not o().conserva)
        p("Conserva, acceso", lambda: clic("Conserva prompt e dati", P), lambda: o().conserva)
        if gui(lambda: P().colori.isVisible()):
            p("colori dell'ultimo ritocco", lambda: clic("Usa i colori dell'ultimo ritocco", P), lambda: P().colori.isChecked())
        p("Filigrana", lambda: clic("Filigrana", P), lambda: P().firma.isVisible())
        filigrana(P, lambda: f.filigrana, "serie: ")
        u = os.path.join(CASA, "Uscite")
        os.makedirs(u, exist_ok=True)
        p("Cambia…, Annulla", lambda: (clic("Dove mettere le copie", P), file(None, "")), lambda: P().dove is None)
        p("Cambia…", lambda: (clic("Dove mettere le copie", P), file(u, "Scegli")), lambda: P().dove == u)
        scatta("f2-serie-pronta")
        p("Crea le copie", lambda: clic("Crea le copie", P), lambda: P().officina.finito and len(os.listdir(u)) == 3, 20)
        scatta("f3-serie-fatta")
        p("Mostra", lambda: clic("Apri la cartella delle copie", P))
        p("si è aperto Thunar", lambda: None if gestore() else 1 / 0, lambda: True)
        p("Interrompi", lambda: (rallenta(True), clic("Crea le copie", P), clic("Interrompi", P)), lambda: P().officina.interrotto and P().officina.finito, 20)
        rallenta(False)
        p("chiude Lavori in serie", lambda: clic("Chiudi (Esc)", P), lambda: not P().isVisible())

    def rallenta(si):
        from kenoma_viewer import uscita
        if si:
            uscita.vera = uscita.copia
            uscita.copia = lambda *a: (time.sleep(1.2), uscita.vera(*a))[1]
        else:
            uscita.copia = uscita.vera
    sezione("Lavori in serie", serie)

    def stampa_():
        s = lambda: f.stampa
        o = lambda: f.stampa.o
        p("Stampa", lambda: (miniatura("foto 1.jpg"), miniatura("foto 5.jpg", con="shift"), barra("Stampa")), lambda: s().isActiveWindow())
        p("Tutte", lambda: clic("Tutte ("), lambda: s().usa_tutte)
        p("Scelte", lambda: clic("Scelte ("), lambda: not s().usa_tutte)
        for n in (20, 12, 9, 6, 4, 1, 2):
            p(f"{n} per foglio", lambda: clic(str(n)), lambda: o().per_foglio == n)
        for j in gui(lambda: list(range(s().carta.count())))[::-1]:
            p(f"carta {j}", lambda: scegli_in("Carta", j), lambda: o().carta == s().carta.itemText(j))
        for n in ("Verticale", "Orizzontale", "Automatico"):
            p(n, lambda: clic(n), lambda: o().verso == {"Automatico": "auto"}.get(n, n.lower()))
        p("Riempi lo spazio", lambda: clic("Riempi lo spazio"), lambda: o().riempi)
        p("Foto intera", lambda: clic("Foto intera"), lambda: not o().riempi)
        p("Margini", lambda: trascina("Margini", 0.6), lambda: 15 < o().margine < 21)
        p("Fra le foto", lambda: trascina("Fra le foto", 0.6), lambda: 9 < o().spazio < 15)
        p("Gira le foto", lambda: clic("Gira le foto"), lambda: o().gira)
        p("Nome sotto", lambda: clic("Nome sotto"), lambda: o().nomi)
        p("Foglio successivo", lambda: clic("Foglio successivo"), lambda: s().pagina == 1)
        p("Foglio precedente", lambda: clic("Foglio precedente"), lambda: s().pagina == 0)
        time.sleep(0.6)
        scatta("g1-stampa")
        u = os.path.join(CASA, "foto.pdf")
        p("Salva PDF, Annulla", lambda: (clic("Salva PDF…"), file(None, "")), lambda: modale() is None and not os.path.exists(u))
        p("Salva PDF", lambda: (clic("Salva PDF…"), file(u, "Salva")), lambda: os.path.exists(u) and s().lavoro is None, 15)
        p("Stampa…, Annulla", lambda: (clic("Stampa…"), aspetta(lambda: isinstance(modale(), QDialog)), time.sleep(0.5), scatta("g2-finestra-stampante"), clic("Annulla")), lambda: modale() is None and s().lavoro is None)
        p("Chiudi", lambda: clic("Chiudi"), lambda: f.stampa is None and f.isActiveWindow())
    sezione("Stampa", stampa_)

    def video():
        P = lambda: f.pan_show
        with wave.open(os.path.join(CASA, "nota.wav"), "wb") as w:
            w.setparams((1, 2, 8000, 0, "NONE", ""))
            w.writeframes(struct.pack("<h", 900) * 8000 * 3)

        def corto():
            f.spettacolo.durata, f.spettacolo.passaggio, f.spettacolo.titolo, f.spettacolo.musica = 2, 0.5, False, [os.path.join(CASA, "nota.wav")]
            f.scrivi_show()
        gui(corto)
        p("apre Slideshow", lambda: (miniatura("foto 1.jpg"), miniatura("foto 2.jpg", con="shift"), barra("Slideshow")), lambda: P().isVisible())
        for j in (1, 2, 3, 0):
            p(f"misura {j}", lambda: scegli_in("Misura del video", j, P), lambda: f.video.misura == list(filmato.MISURE)[j])
        for n, k in (("Più fluido", "fluido"), ("File più leggero", "leggero")):
            p(n, lambda: clic(n, P), lambda: getattr(f.video, k))
            p(n + ", spento", lambda: clic(n, P), lambda: not getattr(f.video, k))
        u = os.path.join(CASA, "prova.mp4")
        gui(lambda: filmato.MISURE.update({"Full HD": (480, 270)}))
        p("Esporta video, Annulla", lambda: (clic("Ctrl+E", P), file(None, "")), lambda: f.ripresa is None)
        p("Esporta video", lambda: (clic("Ctrl+E", P), file(u, "Salva")), lambda: f.video_in_corso or os.path.exists(u))
        scatta("h1-video")
        p("il video è pronto", lambda: None, lambda: os.path.exists(u) and not f.video_in_corso, 60)
        time.sleep(0.5)
        scatta("h2-video-pronto")
        p("Mostra", lambda: clic("Apri la cartella del video", P))
        p("si è aperto Thunar", lambda: None if gestore() else 1 / 0, lambda: True)
        gui(lambda: filmato.MISURE.update({"Full HD": (1920, 1080)}))
        v = os.path.join(CASA, "fermato.mp4")
        p("esporta e Interrompi", lambda: (clic("Ctrl+E", P), file(v, "Salva"), aspetta(lambda: P().isVisible() and f.v_ferma.isVisible()), clic("Interrompi", P)), lambda: f.ripresa.finito and f.ripresa.interrotto and not os.path.exists(v), 20)
        p("chiude Slideshow", lambda: clic("Chiudi (Esc)", P), lambda: not P().isVisible())
    sezione("Video", video)


if __name__ == "__main__":
    parti(prova, "2")
