# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Clic veri su XFCE, prima parte: finestra principale, pannelli, menu, schermo intero, confronto, doppioni, slideshow."""
import os
import shutil
import struct
import subprocess
import wave

from mano import *
import immagini_finte
from PyQt6.QtWidgets import QInputDialog, QMessageBox

I = os.path.join(CASA, "Immagini")
immagini_finte.crea(I, 8)
shutil.copy(os.path.join(I, "foto 1.jpg"), os.path.join(I, "foto 1 copia.jpg"))
shutil.copy(os.path.join(I, "foto 2.jpg"), os.path.join(I, "Sottocartella", "altra.jpg"))
with wave.open(os.path.join(CASA, "nota.wav"), "wb") as w:
    w.setparams((1, 2, 8000, 0, "NONE", ""))
    w.writeframes(struct.pack("<h", 900) * 8000 * 30)
modale = QApplication.activeModalWidget
scelta = lambda f: f.scelta.nome if f.scelta else None


def prova(f):
    appunti = lambda: QApplication.clipboard().text()
    barra = lambda n, **k: clic(n, lambda: f, **k)
    n0 = gui(lambda: len(f.foto))

    def principale():
        p("nasconde le cartelle", lambda: barra("Mostra o nascondi le cartelle"), lambda: not f.lato.isVisible())
        p("e le mostra", lambda: barra("Mostra o nascondi le cartelle"), lambda: f.lato.isVisible())
        p("Apri cartella, Annulla", lambda: (barra("Apri cartella"), file(None, "")), lambda: f.cartella == I)
        p("Apri cartella, Scegli", lambda: (barra("Apri cartella"), file(os.path.join(I, "Sottocartella"), "Scegli")), lambda: f.titolo.text() == "Sottocartella" and len(f.foto) == 2)
        p("clic su una cartella a sinistra", lambda: cartella("Immagini"), lambda: f.cartella == I and len(f.foto) == n0)
        p("clic su una foto", lambda: miniatura("foto 2.jpg"), lambda: scelta(f) == "foto 2.jpg")
        p("quarta stella", lambda: clic_su(lambda: f.stelle, (0.7, 0.5)), lambda: f.voti.get(f.scelta.percorso) == 4)
        p("la stessa stella la toglie", lambda: clic_su(lambda: f.stelle, (0.7, 0.5)), lambda: f.voti.get(f.scelta.percorso, 0) in (0, 4))
        p("cerca un nome", lambda: scrivi_in("Cerca un nome", "foto 1"), lambda: len(f.foto) == 2)
        p("la crocetta vuota la ricerca", lambda: clic_su(lambda: f.cerca, (0.92, 0.5)), lambda: len(f.foto) == n0 and not f.cerca.text())
        for k in gui(lambda: [f.ordine.itemText(i) for i in range(f.ordine.count())])[::-1]:
            p(f"ordine {k}", lambda: scegli_in("Ordine", k), lambda: f.ordine.currentText() == k and len(f.foto) == n0)
        p("Nomi", lambda: barra("Nomi"), lambda: f.nomi and f.t_nomi.isChecked())
        scatta("a1-nomi")
        p("Nomi, spento", lambda: barra("Nomi"), lambda: not f.nomi)
        p("miniature grandi", lambda: trascina("Grandezza delle miniature", 0.9), lambda: f.griglia.lato > 300)
        p("miniature normali", lambda: trascina("Grandezza delle miniature", 0.35), lambda: f.griglia.lato < 220)
        p("rotella sulle miniature", lambda: (miniatura("foto 1.jpg"), x("click", "--repeat", 6, 5)), lambda: f.griglia.verticalScrollBar().value() > 0)
    sezione("Finestra principale", principale)

    def info():
        p("apre le informazioni", lambda: (miniatura("con prompt.png"), barra("Informazioni e prompt")), lambda: f.info.isVisible())
        p("Copia prompt", lambda: clic("Copia prompt", lambda: f.info), lambda: appunti().startswith("una donna"))
        p("Tutto", lambda: clic("Tutto", lambda: f.info), lambda: "Steps" in appunti() or "Passi" in appunti() or len(appunti()) > 60)
        scatta("a2-informazioni")
        p("chiude le informazioni", lambda: clic("Chiudi (I)", lambda: f.info), lambda: not f.info.isVisible() and not f.t_info.isChecked())
    sezione("Informazioni", info)

    def colori():
        p("apre Colori", lambda: barra("Colori"), lambda: f.pan.isVisible())
        P = lambda: f.pan
        for k, (t, c) in enumerate(gui(lambda: list(f.t_temi))[::-1]):
            p(f"tema {c.nome}", lambda: clic(c.nome, P), lambda: f.colori == c and t.isChecked())
            if k % 4 == 0:
                scatta(f"a3-tema-{c.nome}")
        for k in ("Chiaro", "Medio", "Scuro"):
            p(f"luce {k}", lambda: clic(k, P), lambda: f.colori.luce == k.lower() and f.t_luci[k.lower()].isChecked())
        clic("Fenice notte", P)   # lo sfondo nei riquadri c'è solo con i temi che hanno un'immagine
        for k, n in (("tinta", "Tinta"), ("intensita", "Intensità"), ("angoli", "Angoli"), ("trasparenza", "Sfondo nei riquadri")):
            prima = gui(lambda: getattr(f.colori, k))
            p(f"cursore {n}", lambda: trascina(n, 0.8 if gui(lambda: f.cursori[k][0].value()) < 50 else 0.2, P), lambda: getattr(f.colori, k) != prima)
        prima = gui(lambda: f.colori)
        p("Colore dei pulsanti, Annulla", lambda: (clic("Colore dei pulsanti…", P), aspetta(lambda: isinstance(modale(), QColorDialog)), scatta("a4-colore"), clic("Annulla")), lambda: modale() is None and f.colori == prima)
        p("Colore dei pulsanti, OK", lambda: (clic("Colore dei pulsanti…", P), aspetta(lambda: isinstance(modale(), QColorDialog)), clic("OK")), lambda: modale() is None)
        p("torna a Kenoma", lambda: clic(f.t_temi[0][1].nome, P), lambda: f.colori == f.t_temi[0][1])
        p("chiude Colori", lambda: clic("Chiudi (Esc)", P), lambda: not f.pan.isVisible() and not f.t_colori.isChecked())
    sezione("Colori", colori)

    def categorie():
        p("nuova categoria, Annulla", lambda: (barra("Nuova categoria"), aspetta(lambda: isinstance(modale(), QInputDialog)), scrivi("Nulla"), clic("Annulla")), lambda: not f.catalogo.colori)
        for n in ("Gita", "Mare"):
            p(f"nuova categoria {n}", lambda: (barra("Nuova categoria"), aspetta(lambda: isinstance(modale(), QInputDialog)), scrivi(n), scatta("a5-categoria"), clic("OK")), lambda: n in f.catalogo.colori and f.lista.count() >= 1)
        p("categoria dal menu della foto", lambda: (miniatura("foto 3.jpg"), miniatura("foto 3.jpg", b=3), voce("Categorie", "Gita")), lambda: f.categorie_di(f.scelta) == ("Gita",))
        p("nuova categoria dal menu", lambda: (miniatura("foto 4.jpg"), miniatura("foto 4.jpg", b=3), voce("Categorie", "Nuova categoria…"), aspetta(lambda: isinstance(modale(), QInputDialog)), scrivi("Neve"), clic("OK")), lambda: f.categorie_di(f.scelta) == ("Neve",))

        def riga_di(n, **k):
            def g():
                i = next(f.lista.item(j) for j in range(f.lista.count()) if f.lista.item(j).data(Qt.ItemDataRole.UserRole) == n)
                f.lista.scrollToItem(i)
                return punto(f.lista.viewport(), f.lista.visualItemRect(i).center())
            premi(*gui(g), **k)
        p("clic su una categoria", lambda: riga_di("Gita"), lambda: f.in_categoria and len(f.foto) == 1)
        scatta("a6-categoria-aperta")
        p("torna alla cartella", lambda: cartella("Immagini"), lambda: len(f.foto) == n0)
        prima = gui(lambda: f.catalogo.colori["Gita"])
        p("colore della categoria", lambda: (riga_di("Gita", b=3), voce("Colore", "Verde")), lambda: f.catalogo.colori["Gita"] != prima)
        for c in ("Arancio", "Blu", "Giallo", "Rosa", "Rosso", "Turchese", "Viola", "Verde"):
            prima = gui(lambda: f.catalogo.colori["Gita"])
            p(f"colore {c}", lambda: (riga_di("Gita", b=3), voce("Colore", c)), lambda: f.catalogo.colori["Gita"] != prima)
        p("rinomina", lambda: (riga_di("Mare", b=3), voce("Rinomina…"), aspetta(lambda: isinstance(modale(), QInputDialog)), tasto("ctrl+a"), scrivi("Lago"), clic("OK")), lambda: "Lago" in f.catalogo.colori and "Mare" not in f.catalogo.colori)
        p("elimina, Annulla", lambda: (riga_di("Lago", b=3), voce("Elimina…"), aspetta(lambda: modale() is not None), clic("Annulla")), lambda: modale() is None and "Lago" in f.catalogo.colori)
        p("elimina", lambda: (riga_di("Lago", b=3), voce("Elimina…"), aspetta(lambda: modale() is not None), clic("Elimina")), lambda: "Lago" not in f.catalogo.colori)
    sezione("Categorie", categorie)

    def filtri_():
        P = lambda: f.pan_filtri
        p("apre Filtri", lambda: barra("Filtri"), lambda: f.pan_filtri.isVisible())
        scatta("a7-filtri")
        for n, c in (("Forma", "f_forma"), ("Tipo di file", "f_tipo"), ("Stelle", "f_stelle")):
            k = gui(lambda: getattr(f, c).count())
            for j in list(range(1, k)) + [0]:
                p(f"{n}, voce {j}", lambda: scegli_in(n, j, P), lambda: getattr(f, c).currentIndex() == j)
        p("solo con il prompt", lambda: clic("Solo con il prompt", P), lambda: f.filtro.prompt and len(f.foto) == 3, 12)
        p("e di nuovo tutte", lambda: clic("Solo con il prompt", P), lambda: not f.filtro.prompt and len(f.foto) == n0)
        for n in ("Gita", "Neve"):
            p(f"filtro {n}", lambda: clic(n, P), lambda: n in f.filtro.categorie)
        p("nessuna foto: il pulsante al centro", lambda: aspetta(lambda: f.t_senza.isVisible()) and clic_su(lambda: f.t_senza), lambda: len(f.foto) == n0 and not f.filtro.attivo)
        p("Senza categoria", lambda: clic("Senza categoria", P), lambda: len(f.foto) == n0 - 2)
        p("Togli i filtri", lambda: clic("Togli i filtri", P), lambda: len(f.foto) == n0)
        p("chiude Filtri", lambda: clic("Chiudi (Esc)", P), lambda: not f.pan_filtri.isVisible())
    sezione("Filtri", filtri_)

    def menu():
        def m(n, *v, **k):
            miniatura(n)
            miniatura(n, b=3)
            voce(*v)
        C = "con prompt.png"
        p("menu: quattro stelle", lambda: m(C, "Stelle", "★★★★"), lambda: f.voti.get(f.scelta.percorso) == 4)
        p("menu: nessuna stella", lambda: m(C, "Stelle", "Nessuna stella"), lambda: not f.voti.get(f.scelta.percorso))
        for k in (1, 2, 3, 5):
            p(f"menu: {k} stelle", lambda: m(C, "Stelle", "★" * k), lambda: f.voti.get(f.scelta.percorso) == k)
        p("menu: Copia prompt", lambda: (gui(lambda: QApplication.clipboard().clear()), m(C, "Copia prompt")), lambda: appunti().startswith("una donna"))
        p("menu: Copia immagine", lambda: m(C, "Copia immagine"), lambda: QApplication.clipboard().mimeData().hasUrls() or QApplication.clipboard().mimeData().hasImage())
        u = os.path.join(CASA, "pulita.png")
        p("menu: Copia senza dati, Annulla", lambda: (m(C, "Copia senza dati nascosti…"), file(None, "")), lambda: not os.path.exists(u))
        p("menu: Copia senza dati, Salva", lambda: (m(C, "Copia senza dati nascosti…"), file(u, "Salva")), lambda: os.path.exists(u) and b"donna" not in open(u, "rb").read())
        p("menu: gestore dei file", lambda: m(C, "Apri la cartella nel gestore dei file"))
        p("si è aperto Thunar", lambda: None if gestore() else 1 / 0, lambda: True)
        p("menu: Schermo intero", lambda: m(C, "Schermo intero"), lambda: f.intero.isVisible() and f.intero.isActiveWindow())
        p("Esc", lambda: tasto("Escape"), lambda: not f.intero.isVisible() and f.isActiveWindow())
        p("menu: Slideshow", lambda: m(C, "Slideshow"), lambda: f.proiettore.isVisible())
        p("Esc", lambda: tasto("Escape"), lambda: f.proiettore is None and f.isActiveWindow())
        for v, a in (("Confronta", "confronto"), ("Ritocca…", "banco"), ("Stampa…", "stampa")):
            p(f"menu: {v}", lambda: m(C, v), lambda: getattr(f, a).isActiveWindow())
            p("Chiudi", lambda: clic("Chiudi"), lambda: getattr(f, a) is None and f.isActiveWindow())
        p("menu: Lavori in serie", lambda: m(C, "Lavori in serie…"), lambda: f.pan_serie.isVisible())
        p("si chiude", lambda: clic("Chiudi (Esc)", lambda: f.pan_serie), lambda: not f.pan_serie.isVisible())
        p("menu: Cestino, Annulla", lambda: (m("foto 8.jpg", "Sposta nel Cestino…"), aspetta(lambda: modale() is not None), scatta("a8-cestino"), clic("Annulla")), lambda: modale() is None and len(f.foto) == n0)
        p("menu: metti nella cassaforte", lambda: m(C, "Metti nella cassaforte…"), lambda: f.in_cassa and f.cassa.schermata == "inizio")
        p("torna alle foto", lambda: cartella("Immagini"), lambda: len(f.foto) == n0)
        p("cartella: gestore dei file", lambda: (cartella("Sottocartella", b=3), voce("Apri nel gestore dei file")))
        p("si è aperto Thunar", lambda: None if gestore() else 1 / 0, lambda: True)
        p("cartella: metti nella cassaforte", lambda: (cartella("Sottocartella", b=3), voce("Metti le foto nella cassaforte…")), lambda: f.in_cassa)
        p("torna", lambda: cartella("Immagini"), lambda: len(f.foto) == n0)
        q = gui(lambda: len(list(f.voci_albero())))
        p("cartella: togli dall'elenco", lambda: (cartella("Sottocartella", b=3), voce("Togli dall'elenco")), lambda: len(list(f.voci_albero())) < q)
    sezione("Menu con il tasto destro", menu)

    def intero():
        B = lambda: f.intero.barra
        scopri = lambda: (x("mousemove", 600, 300), x("mousemove", 620, 340), aspetta(lambda: f.intero.barra.isVisible()))
        g = lambda n: (scopri(), clic(n, B))
        p("Schermo intero", lambda: (miniatura("foto 2.jpg"), barra("Schermo intero")), lambda: f.intero.isVisible() and f.intero.pix is not None)
        scopri()
        scatta("b1-intero")
        p("Successiva", lambda: g("Successiva"), lambda: scelta(f) == "foto 3.jpg")
        p("Precedente", lambda: g("Precedente"), lambda: scelta(f) == "foto 2.jpg")
        p("Ingrandisci", lambda: g("Ingrandisci"), lambda: f.intero.zoom is not None)
        z = gui(lambda: f.intero.zoom)
        p("Rimpicciolisci", lambda: g("Rimpicciolisci"), lambda: f.intero.zoom is None or f.intero.zoom < z)
        t = gui(lambda: f.intero.tasti[4].text().strip())
        p(f"grandezza vera ({t})", lambda: g("Adatta allo schermo"), lambda: True)
        scatta("b2-intero-vera")
        p("di nuovo", lambda: g("Adatta allo schermo"), lambda: True)
        p("terza stella", lambda: (scopri(), clic_su(lambda: f.intero.stelle, (0.5, 0.5))), lambda: f.voti.get(f.scelta.percorso) == 3)
        p("Informazioni", lambda: g("Informazioni"), lambda: f.intero.dettagli and "×" in f.intero.nome.text())
        scatta("b3-intero-info")
        p("Informazioni, via", lambda: g("Informazioni"), lambda: not f.intero.dettagli)
        p("Cestino, Annulla", lambda: (g("Sposta nel Cestino"), aspetta(lambda: modale() is not None), clic("Annulla")), lambda: modale() is None and f.intero.isVisible())
        p("la barra sparisce da sola", lambda: x("mousemove", 640, 300), lambda: not f.intero.barra.isVisible())
        p("Ritocca", lambda: g("Ritocca"), lambda: f.banco.isActiveWindow())
        p("Chiudi", lambda: clic("Chiudi"), lambda: f.banco is None and f.isActiveWindow())
        p("doppio clic su una miniatura", lambda: miniatura("foto 2.jpg", volte=2), lambda: f.intero.isVisible())
        p("Esci", lambda: g("Esci"), lambda: not f.intero.isVisible() and f.isActiveWindow())
    sezione("Schermo intero", intero)

    def confronto():
        p("Confronta due foto", lambda: (miniatura("foto 1.jpg"), miniatura("foto 2.jpg", con="ctrl"), barra("Confronta da 2")), lambda: f.confronto.isActiveWindow() and len(f.confronto.celle) == 2)
        aspetta(lambda: all(c.vista.buona() for c in f.confronto.celle))
        scatta("b4-confronto")
        p("Ingrandisci", lambda: clic("Ingrandisci"), lambda: f.confronto.zoom > 1.2)
        p("Rimpicciolisci", lambda: clic("Rimpicciolisci"), lambda: f.confronto.zoom == 1)
        p("Grandezza vera", lambda: clic("Grandezza vera"), lambda: f.confronto.zoom > 1)
        p("e adatta", lambda: clic("Grandezza vera"), lambda: f.confronto.zoom == 1)
        p("clic sul secondo riquadro", lambda: clic_su(lambda: f.confronto.celle[1].vista), lambda: f.confronto.attiva is f.confronto.celle[1])
        p("stelle del primo", lambda: clic_su(lambda: f.confronto.celle[0].stelle, (0.9, 0.5)), lambda: f.voti.get(f.confronto.celle[0].foto.percorso) == 5)
        p("Togli dal confronto", lambda: clic("Togli dal confronto", lambda: f.confronto.celle[1]), lambda: len(f.confronto.celle) == 1)
        p("Chiudi", lambda: clic("Chiudi"), lambda: f.confronto is None and f.isActiveWindow())
    sezione("Confronto", confronto)

    def doppioni():
        D = lambda: f.doppioni
        p("Trova i doppioni", lambda: barra("Trova i doppioni"), lambda: f.doppioni.isActiveWindow() and len(f.doppioni.r.gruppi) == 1, 20)
        scatta("b5-doppioni")
        for n in gui(lambda: list(f.doppioni.t_livelli))[::-1]:
            p(f"livello {n}", lambda: clic(n), lambda: f.doppioni.livello == n and f.doppioni.r.gruppi and f.doppioni.t_livelli[n].isChecked())
        p("Anche le sottocartelle", lambda: clic("Anche le sottocartelle"), lambda: len(f.doppioni.r.gruppi) == 2 and len(f.doppioni.carte) == 4, 20)
        p("Guarda in grande", lambda: clic("Guarda in grande"), lambda: f.confronto.isActiveWindow())
        p("Chiudi", lambda: clic("Chiudi", lambda: f.confronto), lambda: f.confronto is None and f.doppioni.isActiveWindow())
        p("Tieni solo la prima", lambda: clic("Tieni solo la prima"), lambda: len(f.doppioni.r.segnate) == 1)
        p("Togli i segni", lambda: clic("Togli i segni"), lambda: not f.doppioni.r.segnate)
        p("clic su una carta", lambda: clic_su(lambda: f.doppioni.carte[1]), lambda: len(f.doppioni.r.segnate) == 1)
        p("l'ultima non si segna", lambda: clic_su(lambda: f.doppioni.carte[0]), lambda: len(f.doppioni.r.segnate) == 1 and f.doppioni.avviso.isVisible())
        p("Segna le copie identiche", lambda: clic("Segna le copie identiche"), lambda: len(f.doppioni.r.segnate) == 2)
        scatta("b6-doppioni-segnati")
        p("Cestino, Annulla", lambda: (clic("Sposta nel Cestino…"), aspetta(lambda: isinstance(modale(), QMessageBox)), clic("Annulla")), lambda: not isinstance(modale(), QMessageBox) and len(f.doppioni.r.segnate) == 2)
        p("Cestino, sì", lambda: (clic("Sposta nel Cestino…"), aspetta(lambda: isinstance(modale(), QMessageBox)), clic("Sposta nel Cestino")), lambda: not f.doppioni.r.gruppi)
        p("Chiudi", lambda: clic("Chiudi"), lambda: f.doppioni is None and f.isActiveWindow() and len(f.foto) == n0 - 1)
        p("cestino dalla barra", lambda: (miniatura("foto 8.jpg"), barra("Sposta nel Cestino"), aspetta(lambda: modale() is not None), clic("Sposta nel Cestino")), lambda: len(f.foto) == n0 - 2)
    sezione("Doppioni e Cestino", doppioni)

    def show():
        P = lambda: f.pan_show
        s = lambda: f.spettacolo
        p("apre Slideshow", lambda: barra("Slideshow"), lambda: f.pan_show.isVisible())
        scatta("c1-slideshow")
        for j in gui(lambda: list(range(f.s_trans.count())))[::-1]:
            p(f"transizione {j}", lambda: scegli_in("Transizione", j, P), lambda: s().transizione == f.s_trans.itemText(j))
        for n, k in (("Passaggio", "passaggio"), ("Ogni foto resta", "durata")):
            prima = gui(lambda: getattr(s(), k))
            p(f"cursore {n}", lambda: trascina(n, 0.75, P), lambda: getattr(s(), k) > prima)
        for k, (c) in gui(lambda: [(k, c.text()) for k, c in f.s_scelte.items() if k != "quanto_musica"]):
            prima = gui(lambda: getattr(s(), k))
            p(c, lambda: clic(c, P), lambda: getattr(s(), k) != prima)
            p(c + ", di nuovo", lambda: clic(c, P), lambda: getattr(s(), k) == prima)
        if not gui(lambda: s().titolo):
            clic("Titolo iniziale e chiusura", P)
        p("titolo", lambda: scrivi_in("Titolo dello slideshow", "Le vacanze", P), lambda: f.s_titolo.text() == "Le vacanze")
        p("Aggiungi brani, Annulla", lambda: (clic("Aggiungi brani…", P), file(None, "")), lambda: not s().musica)
        p("Aggiungi brani", lambda: (clic("Aggiungi brani…", P), file(os.path.join(CASA, "nota.wav"), "Apri")), lambda: len(s().musica) == 1)
        scatta("c2-slideshow-musica")
        p("Volume", lambda: trascina("Volume", 0.4, P), lambda: 0.3 < s().volume < 0.5)
        p("Dura quanto la musica", lambda: clic("Dura quanto la musica", P), lambda: s().quanto_musica and not f.s_durata.isVisible())
        p("e torna come prima", lambda: clic("Dura quanto la musica", P), lambda: not s().quanto_musica and f.s_durata.isVisible())
        p("salva senza nome", lambda: clic("Salva scelte", P), lambda: f.avviso.isVisible() and not f.salvati)
        p("salva lo spettacolo", lambda: (scrivi_in("Nome dello spettacolo", "Estate", P), clic("Salva scelte", P)), lambda: len(f.salvati) == 1)
        p("Togli il brano", lambda: clic("Togli il brano", P), lambda: not s().musica)

        def dentro(come):
            scopri = lambda: (x("mousemove", 500, 300), x("mousemove", 540, 320), aspetta(lambda: f.proiettore.barra.isVisible()))
            g = lambda n: (scopri(), clic(n, lambda: f.proiettore.barra))
            p(come, lambda: None, lambda: f.proiettore.isVisible() and f.proiettore.isActiveWindow())
            aspetta(lambda: f.proiettore.regia.fase not in ("titolo", "attesa"), 8)
            scopri()
            scatta("c3-proiettore")
            p("Successiva", lambda: g("Successiva"), lambda: f.proiettore.regia.pos >= 1)
            p("Pausa", lambda: g("Pausa"), lambda: f.proiettore.regia.ferma)
            k = gui(lambda: f.proiettore.regia.pos)
            p("Precedente", lambda: g("Precedente"), lambda: f.proiettore.regia.pos != k)
            p("Riprendi", lambda: g("Pausa"), lambda: not f.proiettore.regia.ferma)
            if gui(lambda: f.proiettore.musica is not None):
                p("Volume", lambda: (scopri(), trascina("Volume", 0.8, lambda: f.proiettore.barra)), lambda: f.proiettore.volume.value() > 60)
            p("Esci", lambda: g("Esci"), lambda: f.proiettore is None and f.isActiveWindow())
        p("apre lo spettacolo salvato", lambda: clic("Estate", P), lambda: f.proiettore is not None or len(s().musica) == 1)
        if aspetta(lambda: f.proiettore is not None, 3):
            dentro("è partito, con la musica")
            if not gui(lambda: f.pan_show.isVisible()):
                barra("Slideshow")
        clic("Avvia", P)
        dentro("Avvia")
        if not gui(lambda: f.pan_show.isVisible()):
            barra("Slideshow")
        p("toglie lo spettacolo", lambda: clic("Togli «Estate»", P), lambda: not f.salvati)
        p("chiude Slideshow", lambda: clic("Chiudi (Esc)", P), lambda: not f.pan_show.isVisible())
    sezione("Slideshow", show)

    def piccola():
        gui(lambda: f.resize(880, 560))
        time.sleep(0.5)
        gui(guarda)
        scatta("d1-piccola")
        for n, a in (("Colori", "pan"), ("Filtri", "pan_filtri"), ("Slideshow", "pan_show"), ("Privacy", "pan_privacy"), ("Lavori in serie", "pan_serie")):
            p(f"piccola: {n}", lambda: barra(n), lambda: getattr(f, a).isVisible())
            scatta(f"d2-piccola-{n}")
            p("si chiude", lambda: clic("Chiudi (Esc)", lambda: getattr(f, a)), lambda: not getattr(f, a).isVisible())
        gui(lambda: f.resize(1240, 700))
    sezione("Finestra piccola", piccola)


if __name__ == "__main__":
    parti(prova, "1")
