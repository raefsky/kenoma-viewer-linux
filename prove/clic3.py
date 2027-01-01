# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Clic veri su XFCE, terza parte: privacy, blocco, cassaforte finta; alla fine l'uscita."""
import os

from mano import *
import immagini_finte
from PyQt6.QtWidgets import QCheckBox, QDialog, QMessageBox, QRadioButton
from kenoma_viewer import cassaforte
from kenoma_viewer.pezzi import Domanda

cassaforte.GIRI_DI_PROVA = 1000
I = os.path.join(CASA, "Immagini")
immagini_finte.crea(I, 5)
os.unlink(os.path.join(I, "grande.jpg"))
modale = QApplication.activeModalWidget
BLOCCO, UNA, DUE = "blocco finto", "cassa finta di prova", "altra cassa finta di prova"


def prova(f):
    barra = lambda n, **k: clic(n, lambda: f, **k)
    domanda = lambda: aspetta(lambda: isinstance(modale(), Domanda) and modale().isActiveWindow())
    S = lambda n: lambda: f.cassa.schermata == n and f.in_cassa
    C = lambda: f.cassa

    def password(*v, pulsante):
        domanda()
        for n, s in zip(("Password", "Scrivila di nuovo"), v):
            scrivi_in(n, s)
        clic(pulsante)

    def privacy():
        P = lambda: f.pan_privacy
        p("apre Privacy", lambda: barra("Privacy"), lambda: P().isVisible())
        scatta("i1-privacy")
        p("Nascondi subito", lambda: clic("Nascondi subito", P), lambda: f.coperto)
        scatta("i2-coperto")
        p("Torna alle immagini", lambda: clic("Torna alle immagini"), lambda: not f.coperto and len(f.foto) > 5)
        p("Nascondi, dalla barra", lambda: barra("Nascondi"), lambda: f.coperto)
        p("Invio per tornare", lambda: tasto("Return"), lambda: not f.coperto)
        barra("Privacy")
        for n, k in (("Miniature sfocate", "sfocate"), ("Modalità riservata", "riservata"), ("Nascondi se cambio programma", "cambio")):
            p(n, lambda: clic(n, P), lambda: f.privacy[k])
            if k == "cambio":
                p("cambio programma: si copre", lambda: subprocess.Popen(["thunar", CASA]), lambda: f.coperto, 12)
                gestore()
                p("si scopre", lambda: clic("Torna alle immagini", lambda: f), lambda: not f.coperto)
                if not gui(lambda: P().isVisible()):
                    barra("Privacy")
            p(n + ", spento", lambda: clic(n, P), lambda: not f.privacy[k])
        N = "Chiedi la password per tornare"
        p(N + ", Annulla", lambda: (clic(N, P), domanda(), scatta("i3-password"), clic("Annulla")), lambda: not f.privacy["chiedi"] and not f.p_scelte["chiedi"].isChecked())
        p(N + ", password diverse", lambda: (clic(N, P), password(BLOCCO, "altra", pulsante="Salva")), lambda: modale().male.text())
        p("poi giusta", lambda: password(BLOCCO, BLOCCO, pulsante="Salva"), lambda: modale() is None and f.privacy["chiedi"])
        p("Nascondi e torna con la password", lambda: (clic("Nascondi subito", P), clic("Torna alle immagini"), password("sbagliata", pulsante="Continua")), lambda: f.coperto and modale().male.text())
        p("password giusta", lambda: password(BLOCCO, pulsante="Continua"), lambda: not f.coperto)
        barra("Privacy")
        p(N + ", spento", lambda: clic(N, P), lambda: not f.privacy["chiedi"])
        p("Cambia la password del blocco", lambda: (clic("Cambia la password", P), password(BLOCCO, pulsante="Continua"), time.sleep(0.4), password(BLOCCO, BLOCCO, pulsante="Salva")), lambda: modale() is None and f.avviso.isVisible())
        p("chiude Privacy", lambda: clic("Chiudi (Esc)", P), lambda: not P().isVisible())
    sezione("Privacy", privacy)

    def private():
        P = lambda: f.pan_privacy
        s = os.path.join(I, "Sottocartella")

        def apri_ramo():
            def g():
                i = next(i for i in f.voci_albero() if i.text(0) == "Immagini")
                r = f.albero.visualItemRect(i)
                return punto(f.albero.viewport(), QPoint(r.left() - 8, r.center().y()))
            premi(*gui(g))
        p("la freccia apre il ramo", apri_ramo, lambda: any(i.text(0) == "Sottocartella" for i in f.voci_albero()))
        p("Rendi privata", lambda: (cartella("Sottocartella", b=3), voce("Rendi privata")), lambda: s in f.blocco.private)
        p("clic: è chiusa", lambda: cartella("Sottocartella"), lambda: f.t_sblocca.isVisible() and not f.foto)
        scatta("i4-privata")
        p("Sblocca, Annulla", lambda: (clic("Apri questa cartella privata"), domanda(), clic("Annulla")), lambda: modale() is None and not f.foto)
        p("Sblocca", lambda: (clic("Apri questa cartella privata"), password(BLOCCO, pulsante="Continua")), lambda: len(f.foto) == 1)
        barra("Privacy")
        scatta("i5-privacy-cartelle")
        p("Richiudi adesso", lambda: clic("Richiudi adesso", P), lambda: not f.foto and f.t_sblocca.isVisible())
        p("Togli…", lambda: (clic("Togli la protezione", P), password(BLOCCO, pulsante="Continua")), lambda: not f.blocco.private and len(f.foto) == 1)
        p("chiude Privacy", lambda: clic("Chiudi (Esc)", P), lambda: not P().isVisible())
        p("privata di nuovo, e Togli protezione dal menu", lambda: (cartella("Sottocartella", b=3), voce("Rendi privata"), time.sleep(0.4), cartella("Sottocartella", b=3), voce("Togli protezione…"), password(BLOCCO, pulsante="Continua")), lambda: not f.blocco.private)
        p("torna", lambda: cartella("Immagini"), lambda: len(f.foto) > 5)
    sezione("Cartelle private", private)

    chiave = {}

    def crea():
        p("Cassaforte", lambda: barra("Cassaforte"), S("inizio"))
        scatta("j1-inizio")
        p("Ne ho già una, Annulla", lambda: (clic("Ne ho già una…", C), file(None, "")), S("inizio"))
        p("una cartella qualunque non va", lambda: (clic("Ne ho già una…", C), file(I, "Scegli")), lambda: f.avviso.isVisible() and f.cassa.schermata == "inizio")
        p("Crea la cassaforte", lambda: clic("Crea la cassaforte", C), S("password"))
        p("Indietro", lambda: clic("Indietro", C), S("inizio"))
        p("Crea la cassaforte", lambda: clic("Crea la cassaforte", C), S("password"))
        p("Cambia…, Annulla", lambda: (clic("Cambia…", C), file(None, "")), S("password"))
        p("Cambia…", lambda: (clic("Cambia…", C), file(CASA, "Scegli")), lambda: os.path.dirname(f.cassa.nuova["dove"]) == CASA)
        p("password corta", lambda: (scrivi_in("Password", "corta", C), clic("Continua", C)), lambda: f.cassa.l_errore.isVisible())
        scatta("j2-password")
        p("Mostra quello che scrivo", lambda: clic("Mostra quello che scrivo", C), lambda: f.cassa.a.echoMode() == QLineEdit.EchoMode.Normal)
        p("password buona", lambda: (scrivi_in("Password", UNA, C), scrivi_in("Scrivila di nuovo", UNA, C), clic("Continua", C)), S("chiave"))
        scatta("j3-chiave")
        chiave["v"] = gui(lambda: f.cassa.nuova["chiave"])
        p("Stampa…, Annulla", lambda: (clic("Stampa…", C), aspetta(lambda: isinstance(modale(), QDialog)), time.sleep(0.4), clic("Annulla")), lambda: modale() is None and f.cassa.schermata == "chiave")
        p("L'ho messa al sicuro", lambda: clic("L'ho messa al sicuro", C), S("verifica"))
        p("Rivedi la chiave", lambda: clic("Rivedi la chiave", C), S("chiave"))
        clic("L'ho messa al sicuro", C)
        g = chiave["v"].split()
        p("gruppi sbagliati", lambda: (scrivi_in("Gruppo 3", "AAAA", C), scrivi_in("Gruppo 7", g[6], C), clic("Crea la cassaforte", C)), lambda: f.cassa.l_errore.isVisible())
        p("gruppi giusti", lambda: (scrivi_in("Gruppo 3", g[2].lower(), C), clic("Crea la cassaforte", C)), lambda: f.cassa.x is not None and not f.cassa.occupata, 15)
        scatta("j4-vuota")
    sezione("Creare la cassaforte", crea)

    def usa():
        B = lambda: f.b_cassa
        barra("Cassaforte") if not gui(lambda: f.in_cassa) else None
        p("Aggiungi foto, Annulla", lambda: (clic("Aggiungi foto…", B), file(None, "")), lambda: modale() is None)
        due = f'"{I}/foto 1.jpg" "{I}/con prompt.png"'
        p("Aggiungi foto", lambda: (clic("Aggiungi foto…", B), file(due, "Apri")), lambda: f.cassa.aggiunta.finito and f.cassa.schermata == "aggiungi", 15)
        scatta("j5-aggiunte")
        p("Sposta gli originali", lambda: clic("Sposta gli originali nel Cestino", C), lambda: f.cassa.aggiunta.cestina)
        p("Lasciali dove sono", lambda: clic("Lasciali dove sono", C), lambda: not f.cassa.aggiunta.cestina)
        p("Fatto", lambda: clic("Fatto", C), lambda: len(f.foto) == 2 and os.path.exists(os.path.join(I, "foto 1.jpg")))
        scatta("j6-foto")
        u = os.path.join(CASA, "Fuori")
        os.makedirs(u, exist_ok=True)
        p("Porta fuori", lambda: (miniatura("foto 1.jpg"), clic("Porta fuori…", B), file(u, "Scegli")), lambda: os.listdir(u) == ["foto 1.jpg"])
        p("menu: Porta fuori, Annulla", lambda: (miniatura("foto 1.jpg", b=3), voce("Porta fuori…"), file(None, "")), lambda: modale() is None)
        p("menu: Togli, Annulla", lambda: (miniatura("foto 1.jpg", b=3), voce("Togli dalla cassaforte…"), aspetta(lambda: modale() is not None), clic("Annulla")), lambda: modale() is None and len(f.foto) == 2)
        p("menu: Togli", lambda: (miniatura("foto 1.jpg", b=3), voce("Togli dalla cassaforte…"), aspetta(lambda: modale() is not None), clic("Togli")), lambda: len(f.foto) == 1)
        p("Impostazioni", lambda: clic("Impostazioni", B), S("opzioni"))
        scatta("j7-impostazioni")
        for j in (0, 2):
            p(f"si chiude da sola, voce {j}", lambda: scegli_in("Si chiude da sola dopo", j, C), lambda: C().findChild(QComboBox).currentIndex() == j)
        p("Controlla", lambda: clic("Controlla", C), lambda: "sane" in f.cassa.l_errore.text(), 15)
        p("Elimina, Annulla", lambda: (clic("Elimina…", C), aspetta(lambda: modale() is not None), clic("Annulla")), lambda: modale() is None and f.cassa.tolte == 1)
        p("Rimetti", lambda: clic("Rimetti", C), lambda: f.cassa.tolte == 0)
        p("Torna alle foto", lambda: clic("Torna alle foto", C), lambda: len(f.foto) == 2)
        p("togli ed elimina per sempre", lambda: (miniatura("foto 1.jpg", b=3), voce("Togli dalla cassaforte…"), aspetta(lambda: modale() is not None), clic("Togli"), aspetta(lambda: len(f.foto) == 1), clic("Impostazioni", B), clic("Elimina…", C), aspetta(lambda: modale() is not None), clic("Elimina per sempre")), lambda: modale() is None and f.cassa.tolte == 0)
        p("Mostra", lambda: clic("Mostra", C))
        p("si è aperto Thunar", lambda: None if gestore() else 1 / 0, lambda: True)
    sezione("Usare la cassaforte", usa)

    def opzioni():
        vai = lambda: gui(lambda: f.cassa.vai("opzioni"))
        r = os.path.join(CASA, "Disco")
        os.makedirs(r, exist_ok=True)
        if not gui(lambda: f.in_cassa):
            barra("Cassaforte")
        vai()
        p("Copia di riserva", lambda: clic("Apri…", C), S("riserva"))
        scatta("j8-riserva")
        p("Scegli il disco, Annulla", lambda: (clic("Scegli il disco…", C), file(None, "")), S("riserva"))
        p("Scegli il disco", lambda: (clic("Scegli il disco…", C), file(r, "Scegli"), aspetta(lambda: isinstance(modale(), QMessageBox), 3) and clic("Copia lo stesso")), lambda: f.cassa.riserva.finito and f.cassa.riserva.esito, 15)
        scatta("j9-riserva-fatta")
        p("Aggiorna la copia", lambda: clic("Aggiorna la copia", C), lambda: f.cassa.riserva.finito and f.cassa.riserva.esito, 15)
        p("Altro disco, Annulla", lambda: (clic("Altro disco…", C), file(None, "")), S("riserva"))
        p("Indietro", lambda: clic("Indietro", C), S("opzioni"))
        p("Password: Cambia…", lambda: clic("Cambia…", C), S("cambia"))
        p("Annulla", lambda: clic("Annulla", C), S("opzioni"))
        p("cambia davvero", lambda: (clic("Cambia…", C), scrivi_in("Password attuale", UNA, C), scrivi_in("Nuova password", DUE, C), scrivi_in("Scrivila di nuovo", DUE, C), scatta("j10-cambia"), clic("Cambia", C)), S("opzioni"), 15)
        p("Creane una nuova, Annulla", lambda: (clic("Creane una nuova…", C), clic("Annulla", C)), S("opzioni"))
        p("chiave nuova", lambda: (clic("Creane una nuova…", C), scrivi_in("La tua password", DUE, C), clic("Continua", C)), S("chiave"), 15)
        p("Annulla", lambda: clic("Annulla", C), S("opzioni"))
        p("chiave nuova davvero", lambda: (clic("Creane una nuova…", C), scrivi_in("La tua password", DUE, C), clic("Continua", C), aspetta(S("chiave")), chiave.update(v=gui(lambda: f.cassa.nuova["chiave"])), clic("L'ho messa al sicuro", C),
                                           scrivi_in("Gruppo 3", chiave["v"].split()[2], C), scrivi_in("Gruppo 7", chiave["v"].split()[6], C), clic("Usa questa chiave", C)), S("opzioni"), 15)
        p("Torna alle foto", lambda: clic("Torna alle foto", C), lambda: len(f.foto) == 1)
        p("Chiudi", lambda: clic("Chiudi la cassaforte", lambda: f.b_cassa), lambda: f.cassa.x is None)
    sezione("Impostazioni della cassaforte", opzioni)

    def riapre():
        if not gui(lambda: f.in_cassa):
            barra("Cassaforte")
        aspetta(S("chiusa"))
        scatta("j11-chiusa")
        p("Mostra quello che scrivo", lambda: clic("Mostra quello che scrivo", C), lambda: f.cassa.a.echoMode() == QLineEdit.EchoMode.Normal)
        p("password sbagliata", lambda: (scrivi_in("Password", "non questa", C), clic("Apri", C)), lambda: "sbagliata" in f.cassa.l_errore.text(), 15)
        p("Password dimenticata?", lambda: clic("Password dimenticata?", C), S("recupero"))
        p("Non ho più nemmeno la chiave", lambda: clic("Non ho più nemmeno la chiave", C), S("persa"))
        p("Torna alla password", lambda: clic("Torna alla password", C), S("chiusa"))
        p("Indietro", lambda: (clic("Password dimenticata?", C), clic("Indietro", C)), S("chiusa"))
        p("apre con la chiave", lambda: (clic("Password dimenticata?", C), scrivi_in("Chiave di recupero", chiave["v"], C), clic("Continua", C)), S("nuova"), 15)
        p("nuova password", lambda: (scrivi_in("Nuova password", UNA, C), scrivi_in("Scrivila di nuovo", UNA, C), clic("Salva e apri", C)), lambda: len(f.foto) == 1, 15)
        p("Nascondi la richiude", lambda: barra("Nascondi"), lambda: f.coperto and f.cassa.x is None)
        p("Torna alle immagini", lambda: clic("Torna alle immagini"), S("chiusa"))
        p("apre con la password", lambda: (scrivi_in("Password", UNA, C), clic("Apri", C)), lambda: len(f.foto) == 1, 15)
        clic("Chiudi la cassaforte", lambda: f.b_cassa)
        q = gui(lambda: f.cassa.posto)
        os.rename(q, q + "-via")
        p("la cassaforte è sparita", lambda: (cartella("Immagini"), barra("Cassaforte")), S("manca"))
        scatta("j12-manca")
        p("Riprova", lambda: clic("Riprova", C), S("manca"))
        p("Creane un'altra e Indietro", lambda: (clic("Creane un'altra", C), aspetta(S("password")), clic("Indietro", C)), S("manca"))
        os.rename(q + "-via", q)
        p("Cerca…", lambda: (clic("Cerca…", C), file(q, "Scegli")), S("chiusa"))
    sezione("Riaprire la cassaforte", riapre)

    def esce():
        cartella("Immagini")
        p("Ritocco a metà e si chiude la finestra: chiede", lambda: (miniatura("foto 2.jpg"), barra("Ritocca"), aspetta(lambda: f.banco.immagine is not None), clic("Specchia"), tasto("alt+F4"), aspetta(lambda: isinstance(modale(), QMessageBox)), clic("Chiudi senza salvare")), lambda: f.banco is None and f.isActiveWindow())
        p("Alt+F4 chiude il programma", lambda: tasto("alt+F4"), lambda: not f.isVisible())
    gui(lambda: QApplication.setQuitOnLastWindowClosed(False))
    T["sezione"] = "Uscita"
    print("\nUscita", flush=True)
    esce()


if __name__ == "__main__":
    parti(prova, "3")
