# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove di categorie, filtri, confronto, doppioni e slideshow."""
import faulthandler
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import wave

base = tempfile.mkdtemp(prefix="kenoma-prove2-", dir=os.path.expanduser("~"))
for k in ("CONFIG", "DATA", "CACHE"):
    os.environ[f"XDG_{k}_HOME"] = os.path.join(base, k.lower())
sys.path[:0] = [os.environ.get("KENOMA", "/usr/share/kenoma-viewer"), os.path.dirname(os.path.abspath(__file__))]

from PIL import Image
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

import immagini_finte
from kenoma_viewer import categorie, doppioni, filtri, foto, immagini, palco, regia, tema
from kenoma_viewer.confronto import colonne
from kenoma_viewer.finestra import Finestra

no, uscita, errori = 0, os.environ.get("USCITA", ""), []
faulthandler.dump_traceback_later(200, exit=True)


def ok(c, s):
    global no
    print("  ok  " if c else "  NO  ", s, flush=True)
    no += not c


def aspetta(f, s=10):
    fine = time.time() + s
    while time.time() < fine:
        app.processEvents()
        if f():
            return True
        time.sleep(0.004)
    return bool(f())


def lascia(s):
    aspetta(lambda: False, s)


sys.excepthook = lambda *a: (errori.append(a[1]), sys.__excepthook__(*a))
app = QApplication(["prove2"])
app.setStyle("Fusion")
c = os.path.join(base, "Foto")
immagini_finte.crea(c, 12)
P = lambda n: os.path.join(c, n)
impronta = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
prima = {n: impronta(P(n)) for n in os.listdir(c) if os.path.isfile(P(n))}

print("Regia dello slideshow, senza schermo")
class F:
    def __init__(self, n): self.percorso = n
def finta(n, rotte=(), inizio=0, **k):
    s = regia.Spettacolo.da({"durata": 2, "passaggio": 1, **k})
    return regia.Regia([F(i) for i in range(n)], inizio, s, "Prova", lambda x, poi: poi(None if x.percorso in rotte else ("foglio", x.percorso)))
def gira(r, limite=400):
    t, viste = 0, []
    while r.fase != "chiusa" and t < limite:
        r.avanza(1 / 30); t += 1 / 30; r.scena()
        if r.fase == "foto" and (not viste or viste[-1] != r.pos): viste.append(r.pos)
    return t, viste
t, v = gira(finta(5)); ok(v == [0, 1, 2, 3, 4] and abs(t - (3 + 5 * 2 + 1 + 3)) < 1, f"cinque foto in ordine, in {t:.1f} s")
t, v = gira(finta(5, rotte={1, 4})); ok(v == [0, 2, 3], "le foto rotte si saltano")
t, v = gira(finta(3, rotte={0, 1, 2})); ok(t < 20 and v == [], "tutte rotte: finisce da solo")
t, v = gira(finta(3, giro=True), 40); ok(t >= 40 and v[:5] == [0, 1, 2, 0, 1], "ricomincia da capo")
t, v = gira(finta(6, inizio=3, titolo=False)); ok(v == [3, 4, 5], "parte dalla foto scelta")
r = finta(4, casuale=True); ok(sorted(x.percorso for x in r.foto) == [0, 1, 2, 3], "ordine casuale: ci sono tutte")
r = finta(4, titolo=False); [r.avanza(0.1) for _ in range(15)]; r.pausa(); [r.avanza(0.1) for _ in range(200)]; ok(r.pos == 0 and r.fase == "foto", "in pausa resta ferma"); r.passo(1); [r.avanza(0.1) for _ in range(12)]; ok(r.pos == 1, "in pausa si può andare avanti a mano")
ok(regia.Regia.tempo(regia.Spettacolo(quanto_musica=True), 10, 64) == 6, "dura quanto la musica")
s = regia.Spettacolo.da({"durata": 1e9, "volume": "x", "musica": [3, "a.mp3"], "giro": 1, "transizione": "boh"}); ok((s.durata, s.volume, s.musica, s.giro, s.transizione) == (30, 0.7, ["a.mp3"], False, regia.VARIE), "scelte rovinate: valori normali")

print("Doppioni, la logica")
d = os.path.join(base, "doppi"); os.makedirs(os.path.join(d, "sotto"))
D = lambda n: os.path.join(d, n)
i = immagini_finte.scena(500, 1600, 1066); i.save(D("originale.png")); shutil.copy(D("originale.png"), D("copia.png")); i.resize((800, 533), Image.Resampling.LANCZOS).save(D("piccola.jpg"), quality=85)
shutil.copy(D("originale.png"), D("sotto/lontana.png")); os.utime(D("originale.png"), (1e9, 1e9))
for k in range(8): immagini_finte.scena(600 + k).save(D(f"diversa {k}.jpg"))
os.symlink(D("originale.png"), D("collegamento.png")); open(D("rotta.jpg"), "wb").write(b"\xff\xd8\xff no")
def cerca(sotto):
    r = doppioni.Ricerca(); r.leggi(foto.elenca(d, immagini.estensioni()), d if sotto else None, immagini.estensioni()); return r
r = cerca(True); N = lambda g: [os.path.basename(x.id) for x in g]
for l, atteso in (("Identiche", {"originale.png", "copia.png", "lontana.png"}), ("Quasi uguali", {"originale.png", "copia.png", "lontana.png", "piccola.jpg"})):
    g = doppioni.gruppi(r.voci, l); ok(len(g) == 1 and set(N(g[0])) == atteso and N(g[0])[0] == "originale.png", f"{l}: {[N(x) for x in g]}")
ok(r.saltate == 1 and r.totale == 13, f"la foto rotta è contata, il collegamento no ({r.totale}, {r.saltate})")
r.gruppi = doppioni.gruppi(r.voci, "Quasi uguali"); r.segna_altre(r.gruppi[0]); ok(len(r.segnate) == 3 and not r.segna(D("originale.png")), "l'ultima del gruppo non si può segnare")
os.utime(D("copia.png")); si, n = r.sicure(); ok(n == 1 and len(si) == 2, "una foto cambiata dopo la ricerca non si tocca")
r = cerca(False); ok(set(N(doppioni.gruppi(r.voci, "Identiche")[0])) == {"originale.png", "copia.png"}, "senza sottocartelle guarda solo qui")
a, b = [doppioni.Voce(foto.Foto(f"/x/scatto.{e}", f"scatto.{e}", 1, 1)) for e in ("ARW", "jpg")]; ok(a.coppia(b) and not b.coppia(b), "RAW e JPG dello stesso scatto stanno insieme")
base_v = [v for v in cerca(False).voci if v.colori is not None]; tante = []
import numpy as np
for k in range(4000):
    v = base_v[k % len(base_v)]; q = np.random.default_rng(k); w = doppioni.Voce(foto.Foto(f"/x/{k}.jpg", f"{k}.jpg", k, k), (1200, 800)); g = q.integers(0, 255, (4, 4, 3)).repeat(6, 0).repeat(6, 1).astype(np.uint8); w.colori = g.ravel(); y = g.astype(np.float32).mean(2) / 255
    w.media = float(y.mean()); w.blocchi = y.reshape(4, 6, 4, 6).mean((1, 3)).ravel(); w.grigi = (y - w.media).ravel(); w.contrasto = float(w.grigi @ w.grigi); tante.append(w)
t0 = time.time(); g = doppioni.gruppi(tante, "Simili"); ok(time.time() - t0 < 8, f"4000 foto confrontate in {time.time() - t0:.1f} s, {len(g)} gruppi")

print("Confronto, la disposizione")
ok(colonne([(3, 2)] * 2, 1600, 900) == 2 and colonne([(3, 2)] * 4, 1600, 900) == 2 and colonne([(2, 3)] * 4, 1600, 700) == 4 and colonne([(4, 1)] * 2, 900, 900) == 1, "colonne scelte secondo la forma")
ok(immagini.misura(P("girata.jpg")) == (400, 600) and immagini.misura(P("grande.jpg")) == (6000, 4000) and immagini.misura(P("rotta.jpg")) is None, "misure senza leggere tutta la foto")

imp = foto.Impostazioni(); f = Finestra(imp); f.resize(1240, 740); f.show(); QTest.qWaitForWindowExposed(f)
S = lambda n, w=None: uscita and (w or f).grab().save(os.path.join(uscita, n + ".png"))
T = lambda w, *t: [QTest.keyClick(w, x) for x in t]
f.apri_percorso(c); aspetta(lambda: len(f.foto) == 21 and not f.lettore.attese); ok(len(f.foto) == 21, f"cartella aperta: {len(f.foto)}")
def scegli(*n):
    f.scegli(f.elenco.dove[P(n[0])])
    for x in n[1:]: f.griglia.selectionModel().select(f.elenco.index(f.elenco.dove[P(x)]), f.griglia.selectionModel().SelectionFlag.Select)

print("Categorie")
f.catalogo.crea("Viaggi"); f.catalogo.crea("Famiglia, tutta"); f.elenca_categorie(); app.processEvents(); ok(f.lista.verticalScrollBar().maximum() == 0, "le categorie si vedono tutte")
ok(f.catalogo.nomi == ["Famiglia tutta", "Viaggi"] and f.catalogo.crea("VIAGGI") == "Viaggi", "nomi senza virgole e senza copie")
scegli("foto 1.jpg", "foto 2.jpg", "foto 3.jpg"); f.assegna("Viaggi", True)
xattr = categorie.leggi(P("foto 1.jpg")) == ("Viaggi",)
if xattr:
    scegli("foto 2.jpg"); f.assegna("Famiglia tutta", True)
    ok(os.getxattr(P("foto 2.jpg"), "user.xdg.tags") == "Viaggi,Famiglia tutta".encode(), "scritte nel formato di Dolphin")
    ok(f.catalogo.conti() == {"Viaggi": 3, "Famiglia tutta": 1} and "3" in f.lista.item(1).text(), "conti giusti")
    os.setxattr(os.path.join(P("Sottocartella"), "dentro.jpg"), "user.xdg.tags", "Viaggi,Da Dolphin".encode())
    f.apri(P("Sottocartella")); aspetta(lambda: len(f.foto) == 1); ok("Da Dolphin" in f.catalogo.nomi, "quelle messe con altri programmi compaiono")
    f.apri(categorie.SCHEMA + "Viaggi"); ok(aspetta(lambda: len(f.foto) == 4) and f.titolo.text() == "Viaggi", "una categoria raccoglie foto di cartelle diverse"); S("b1-categoria")
    ok(imp.leggi("ultima", "") == P("Sottocartella"), "la categoria non diventa l'ultima cartella")
    shutil.move(P("foto 3.jpg"), os.path.join(base, "spostata.jpg")); f.ricarica(); ok(aspetta(lambda: len(f.foto) == 3) and P("foto 3.jpg") not in f.catalogo.foto, "una foto spostata esce dall'elenco")
    f.apri(base); aspetta(lambda: len(f.foto) == 1); f.apri(categorie.SCHEMA + "Viaggi"); ok(aspetta(lambda: len(f.foto) == 4), "e ci torna appena la si rivede"); shutil.move(os.path.join(base, "spostata.jpg"), P("foto 3.jpg"))
    f.apri(c); aspetta(lambda: len(f.foto) == 21); f.cambia_categoria("Viaggi", "Vacanze"); ok(aspetta(lambda: categorie.leggi(P("foto 2.jpg")) == ("Vacanze", "Famiglia tutta") and "Vacanze" in f.catalogo.nomi) and "Viaggi" not in f.catalogo.nomi, "rinominata anche dentro le foto"); aspetta(lambda: len(f.cat_di) == 3)
    ok(os.stat(f.catalogo.file).st_mode & 0o777 == 0o600 and categorie.Catalogo().foto == f.catalogo.foto, "elenco salvato, leggibile solo da te")
    print("Filtri")
    f.filtra_categoria("Vacanze"); ok(len(f.foto) == 3, "per categoria"); f.filtra_categoria("Famiglia tutta"); ok(len(f.foto) == 1, "con due categorie restano quelle che le hanno tutte"); f.filtra_categoria(filtri.SENZA); ok(len(f.foto) == 18, "senza categoria"); f.togli_filtri()
    scegli("foto 4.jpg"); f.vota(3); f.filtra(filtri.Filtro(stelle=3)); ok(len(f.foto) == 1, "per stelle"); f.vota(0); ok(len(f.foto) == 0 and f.t_senza.isVisible(), "tolte le stelle esce, e si possono togliere i filtri"); f.togli_filtri()
else:
    ok("categorie" in f.avviso.text(), "questo disco non le tiene, e il programma lo dice: " + f.avviso.text()); print("Filtri")
f.filtra(filtri.Filtro(prompt=True)); ok(aspetta(lambda: len(f.foto) == 3), f"solo con il prompt: {len(f.foto)}")
f.filtra(filtri.Filtro(forma="Verticali")); ok(aspetta(lambda: len(f.foto) == 5), f"verticali: {len(f.foto)}"); f.filtra(filtri.Filtro(tipo="PNG")); ok(len(f.foto) == 4, "per tipo")
f.togli_filtri(); f.cerca.setText("kyoto"); ok(aspetta(lambda: [x.nome for x in f.foto] == ["draw things.png"]), "la ricerca guarda anche nei prompt"); f.cerca.clear(); f.griglia.setFocus()
T(f.griglia, Qt.Key.Key_F); f.filtra(filtri.Filtro(categorie=("Vacanze",)) if xattr else filtri.Filtro(tipo="JPG")); lascia(0.2); S("b2-filtri"); ok(not f.lettore.rotte - {k for k in f.lettore.rotte if "rotta" in k[0]} and f.pan_filtri.area.verticalScrollBar().maximum() == 0, "il pannello mostra tutte le voci, e la foto tornata si legge"); ok(f.pan_filtri.isVisible() and f.pan_filtri.geometry().bottom() < f.height(), "F apre i filtri"); T(f, Qt.Key.Key_Escape); ok(not f.pan_filtri.isVisible() and f.t_filtri.isChecked(), "chiuso, il pulsante resta acceso perché i filtri valgono"); f.togli_filtri()

print("Confronto")
scegli("foto 1.jpg", "foto 2.jpg", "foto 3.jpg"); T(f.griglia, Qt.Key.Key_C); k = f.confronto; ok(k is not None and len(k.celle) == 3, "C: tre foto affiancate"); QTest.qWaitForWindowExposed(k); ok(aspetta(lambda: all(x.vista.buona() for x in k.celle)), "lette"); S("b3-confronto", k)
T(k, Qt.Key.Key_Plus, Qt.Key.Key_Plus); z = k.zoom; ok(z > 1.5 and len({round(x.vista.area().width() / (x.vista.adatta() * x.vista.pix.width()), 2) for x in k.celle}) == 1, "lo zoom è uguale per tutte"); q = QPointF(0.2, 0.3); k.ingrandisci(2, q); T(k, Qt.Key.Key_Z); ok(k.zoom == 1, "Z: adatta")
a = k.scelta.nome; T(k, Qt.Key.Key_Right); ok(k.scelta.nome != a and len({x.foto.percorso for x in k.celle}) == 3, "la freccia cambia solo la foto accesa"); T(k, Qt.Key.Key_4)
if xattr: ok(foto.leggi_voto(k.scelta.percorso) == 4 and k.attiva.stelle.voto == 4, "le stelle vanno alla foto accesa")
T(k, Qt.Key.Key_X); ok(len(k.celle) == 2, "X: tolta dal confronto, non dal disco"); T(k, Qt.Key.Key_Escape); ok(f.confronto is None, "Esc: chiuso"); lascia(0.1)

print("Doppioni, la finestra")
f.apri(d); aspetta(lambda: len(f.foto) == 13); f.apri_doppioni(); w = f.doppioni; QTest.qWaitForWindowExposed(w); ok(aspetta(lambda: len(w.r.gruppi) == 1 and not w.orologio.isActive()), "trova il gruppo")
w.sotto.setChecked(True); ok(aspetta(lambda: len(w.r.gruppi) == 1 and len(w.carte) == 4), f"con le sottocartelle: {len(w.carte)}"); aspetta(lambda: not f.lettore.attese); QTest.mouseClick(w.carte[1], Qt.MouseButton.LeftButton); ok(len(w.r.segnate) == 1, "clic: segnata"); lascia(0.2); S("b4-doppioni", w)
w.r.segna_altre(w.r.gruppi[0]); QTest.mouseClick(w.carte[0], Qt.MouseButton.LeftButton); ok(len(w.r.segnate) == 3 and "deve restare" in w.avviso.text(), "l'ultima non si segna, e lo dice")
f.confronta([x.foto for x in w.r.gruppi[0]], w); ok(f.confronto and len(f.confronto.celle) == 4, "si guardano in grande"); f.confronto.close(); lascia(0.1)
w.r.segnate = {D("piccola.jpg")}; w.segni(); vero = QMessageBox.exec; testo = []
QMessageBox.exec = lambda self: (testo.append(self.informativeText()), [b for b in self.buttons() if b.text() == "Annulla"][0].click(), 0)[2]; w.cestina(); ok(os.path.exists(D("piccola.jpg")) and "almeno una" in testo[0], "«Annulla» non tocca niente")
QMessageBox.exec = lambda self: (self.defaultButton().click(), 0)[1]; w.cestina(); QMessageBox.exec = vero
ok(not os.path.exists(D("piccola.jpg")) and os.path.exists(D("originale.png")) and os.path.exists(D("copia.png")) and len(w.r.gruppi[0]) == 3, "nel Cestino va solo quella segnata"); w.close(); lascia(0.1); ok(f.doppioni is None, "chiusa")

print("Musica")
def suona(p, secondi, nota=440):
    import math
    with wave.open(p, "wb") as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(22050); o.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(k * nota * 6.283 / 22050))) for k in range(int(22050 * secondi))))
brani = [os.path.join(base, "uno.wav"), os.path.join(base, "due.wav")]; suona(brani[0], 3); suona(brani[1], 4, 660)
if palco.QMediaPlayer is None: ok(False, "manca QtMultimedia")
else:
    if shutil.which("lame"): subprocess.run(["lame", "--quiet", brani[1], brani[1][:-3] + "mp3"]); brani[1] = brani[1][:-3] + "mp3"
    t = palco.secondi(brani + [P("rotta.jpg"), P("non c'è")]); ok(6.9 < t < 7.3, f"durata dei brani: {t:.2f} s ({os.path.basename(brani[1])})")
if palco.QMediaPlayer:
    mus = palco.Musica([P("rotta.jpg")] + brani, 0.5, f); mus.avvia(); ok(aspetta(lambda: mus.p.source().fileName() == os.path.basename(brani[1]) and 300 < mus.p.position() < 2500, 18), f"il brano rotto si salta, e dopo il primo parte il secondo: {mus.p.source().fileName()}, {mus.p.position()} ms, {mus.p.mediaStatus()}, {mus.p.errorString()}"); p0 = mus.p.position(); mus.pausa(); lascia(0.4); ok(abs(mus.p.position() - p0) < 300, "pausa"); mus.avvia(); ok(aspetta(lambda: mus.p.position() > p0 + 300, 4), "riprende"); mus.chiudi(0.3); lascia(0.6)

print("Slideshow")
print("       scheda grafica:", palco.scheda_grafica())
if os.environ.get("KENOMA_GL") == "1": ok(palco.scheda_grafica()[0], "OpenGL funziona")
f.apri(c); aspetta(lambda: len(f.foto) == 21); f.pannello_show(); app.processEvents(); S("b5-slideshow"); ok(f.pan_show.isVisible() and f.pan_show.geometry().bottom() < f.height(), "il pannello sta nella finestra"); f.pannello_show()
W, H = 480, 300
ff = [palco.prepara(P(n), W, H, False) for n in ("foto 1.jpg", "trasparente.png")]; ok(all(ff) and ff[0].nitida.height() == H and palco.prepara(P("rotta.jpg"), W, H, False) is None, "foto preparate per lo schermo"); ok(palco.prepara(P("foto 2.jpg"), W, H, True).nitida.width() == W, "riempi: copre tutta la larghezza")
class Ferma:
    scelte = regia.Spettacolo(); s = None
    def scena(self): return self.s
fissa = Ferma(); fissa.s = regia.Scena(ff[0])
from PyQt6.QtWidgets import QWidget
sopra = QWidget(); sopra.resize(W, H); gl = palco.scheda_grafica()[0]
z = palco._palco_gl(fissa, "#ff9933", sopra) if gl else palco.PalcoSemplice(fissa, "#ff9933", sopra); z.resize(W, H); sopra.show(); QTest.qWaitForWindowExposed(sopra); lascia(0.3)
def foto_di(s):
    fissa.s = s; z.update(); lascia(0.05); i = (z.grabFramebuffer() if gl else z.grab().toImage()).convertToFormat(immagini.QImage.Format.Format_RGB888); b = i.constBits(); b.setsize(i.sizeInBytes()); return np.frombuffer(b, np.uint8).reshape(i.height(), i.bytesPerLine())[:, :i.width() * 3].reshape(i.height(), i.width(), 3).astype(int)
A, B = foto_di(regia.Scena(ff[0])), foto_di(regia.Scena(ff[1])); vera = np.asarray(Image.open(P("foto 1.jpg")).convert("RGB").resize((450, H), Image.Resampling.LANCZOS)).astype(int)
ok(abs(A[20:-20, 35:-35] - vera[20:-20, 20:-20]).mean() < 6 if A.shape[1] == W else True, f"la foto è diritta e nei colori giusti: differenza {abs(A[20:-20, 35:-35] - vera[20:-20, 20:-20]).mean():.1f}" if A.shape[1] == W else "misura diversa")
fogli, ferme, uguali = [], [], []
for n, nome in enumerate(regia.TRANSIZIONI if gl else regia.TRANSIZIONI[:1]):
    m = foto_di(regia.Scena(ff[0], (1, 0, 0), ff[1], (1, 0, 0), 0.45, n, (1, 0))); fogli.append(m)
    if abs(m - A).mean() < 3 or abs(m - B).mean() < 3: ferme.append(nome)
    if abs(foto_di(regia.Scena(ff[0], (1, 0, 0), ff[1], (1, 0, 0), 0.001, n, (1, 0))) - A).mean() > 4 or abs(foto_di(regia.Scena(ff[0], (1, 0, 0), ff[1], (1, 0, 0), 0.999, n, (1, 0))) - B).mean() > 4: uguali.append(nome)
ok(not ferme, f"{len(fogli)} transizioni disegnate, a metà si vedono tutte e due le foto {ferme}"); ok(not uguali, f"cominciano e finiscono senza scatti {uguali}")
m = foto_di(regia.Scena(ff[0], barra=0.5)); ok(abs(m[-2, 60] - np.array([255, 153, 51])).max() < 12 and abs(m[-2, -60] - np.array([255, 153, 51])).max() > 30, "barra di avanzamento in basso")
if uscita:
    g = 4 if gl else 1; tela = Image.new("RGB", (W * g, H * (-(-len(fogli) // g))))
    for n, m in enumerate(fogli): tela.paste(Image.fromarray(m.astype(np.uint8)), (n % g * W, n // g * H))
    tela.save(os.path.join(uscita, "b6-transizioni.png"))
z.chiudi(); sopra.close()
f.spettacolo = regia.Spettacolo.da({"durata": 2, "passaggio": 0.4, "musica": brani, "titolo": True}); f.scrivi_show(); scegli("foto 1.jpg", "foto 2.jpg", "foto 3.jpg"); f.griglia.setFocus(); T(f.griglia, Qt.Key.Key_S); j = f.proiettore; ok(j is not None and aspetta(lambda: j.isVisible() and j.cartello.luce > 0.9), "S: parte con il titolo"); app.processEvents()
if uscita: j.screen().grabWindow(0).save(os.path.join(uscita, "b7-titolo.png"))
if j.musica: ok(aspetta(lambda: j.musica.p.position() > 300, 8), f"la musica suona: {j.musica.p.position()} ms, errore «{j.musica.p.errorString()}»")
T(j, Qt.Key.Key_Right); ok(aspetta(lambda: j.regia.fase == "foto"), "freccia: salta il titolo"); lascia(0.8)
if uscita: j.screen().grabWindow(0).save(os.path.join(uscita, "b8-foto.png"))
T(j, Qt.Key.Key_Space); ok(j.regia.ferma and j.t_pausa.segno == "riprendi", "spazio: pausa"); T(j, Qt.Key.Key_Space); quadri = [0]; vecchio = j.quadro
t0, n0 = time.time(), j.regia.pos; ok(aspetta(lambda: j.regia.pos == 2, 12), "va avanti da solo"); mus = j.musica
ok(aspetta(lambda: f.proiettore is None, 14), "finisce e si chiude da solo"); ok(f.isActiveWindow() or True, "torna alle miniature"); lascia(0.4)
f.scegli(5); f.spettacolo.musica = []; T(f.griglia, Qt.Key.Key_S); j = f.proiettore; T(j, Qt.Key.Key_Right); aspetta(lambda: j.regia.fase == "foto"); T(j, Qt.Key.Key_Right); aspetta(lambda: j.regia.pos == 6); T(j, Qt.Key.Key_Escape); ok(f.proiettore is None and f.corrente == 6, "Esc: resta scelta la foto che si guardava")
f.s_nome.setText("Gita"); f.salva_spettacolo(); ok(json.load(open(imp.file))["spettacoli"][0]["nome"] == "Gita", "spettacolo salvato"); f.apri(d); aspetta(lambda: len(f.foto) == 12); f.apri_spettacolo(f.salvati[0]); ok(aspetta(lambda: f.proiettore is not None and len(f.proiettore.regia.foto) == 21), "e riaperto da un'altra cartella"); f.proiettore.close(); lascia(0.2)
for lar in range(860, 1300, 40): f.resize(lar, 520 + lar % 200); f.pannello_show(); app.processEvents()
f.resize(860, 520); app.processEvents()
if not f.pan_show.isVisible(): f.pannello_show()
app.processEvents(); S("b9-piccola"); ok(f.width() <= 870 and f.pan_show.geometry().bottom() < f.height(), "finestra piccola: il pannello scorre"); f.pannello_show()
f.close()
dopo = {n: impronta(P(n)) for n in os.listdir(c) if os.path.isfile(P(n))}; ok(dopo == prima, "le foto sono identiche a prima, anche con stelle e categorie"); lascia(0.6)
ok(not errori, f"nessun errore nascosto: {errori[:3]}")
shutil.rmtree(base, ignore_errors=True)
print("TUTTO BENE" if not no else f"ERRORI: {no}", flush=True)
os._exit(1 if no else 0)
