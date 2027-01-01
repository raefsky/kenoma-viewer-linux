# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove automatiche: si lanciano con l'app installata e uno schermo (anche finto, con xvfb-run)."""
import faulthandler
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

base = tempfile.mkdtemp(prefix="kenoma-prove-", dir=os.path.expanduser("~"))
for k in ("CONFIG", "DATA", "CACHE"):
    os.environ[f"XDG_{k}_HOME"] = os.path.join(base, k.lower())
sys.path[:0] = [os.environ.get("KENOMA", "/usr/share/kenoma-viewer"), os.path.dirname(os.path.abspath(__file__))]

import numpy as np
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox

import immagini_finte
from kenoma_viewer import foto, immagini, scheda, tema
from kenoma_viewer.finestra import Finestra
from kenoma_viewer.pezzi import Tasto

no, uscita = 0, os.environ.get("USCITA", "")


def ok(c, s):
    global no
    print("  ok  " if c else "  NO  ", s, flush=True)
    no += not c


def aspetta(f, s=8):
    fine = time.time() + s
    while time.time() < fine:
        app.processEvents()
        if f():
            return True
        time.sleep(0.005)
    return bool(f())


def impronte():
    return {n: hashlib.sha256(open(os.path.join(c, n), "rb").read()).hexdigest() for n in os.listdir(c) if os.path.isfile(os.path.join(c, n))}


faulthandler.dump_traceback_later(150, exit=True)   # se qualcosa si blocca, dice dove
errori = []
sys.excepthook = lambda *a: (errori.append(a[1]), sys.__excepthook__(*a))
app = QApplication(["prove"])
app.setStyle("Fusion")
c = os.path.join(base, "Le mie foto è")
immagini_finte.crea(c)
prima = impronte()
P = lambda n: os.path.join(c, n)

print("Colori")
peggio = 99
for x in tema.KENOMA + tema.PRONTE:
    t = tema.Tema(x)
    ok(min(tema.contrasto(t.grezzi[k], t.grezzi["pan"]) for k in ("ink", "dim", "accT")) > 4.5 and tema.contrasto(t.grezzi["acc"], t.grezzi["accInk"]) > 4.5, f"{x.nome}: testo leggibile")
    if x.sfondo:
        i = QImage(os.path.join(os.path.dirname(tema.__file__), "risorse", x.sfondo + ".jpg")).scaledToWidth(320).convertToFormat(QImage.Format.Format_RGB888)
        b = i.constBits(); b.setsize(i.sizeInBytes())
        v = tema.vetro(np.frombuffer(b, np.uint8).reshape(i.height(), i.bytesPerLine())[:, :960].reshape(i.height(), 320, 3), t)
        lin = np.array([tema.lineare(q / 255) for q in range(256)])
        L = lin[v] @ np.array([0.2126, 0.7152, 0.0722])
        for k in ("ink", "dim", "accT"):
            q = tema.luminanza(t.grezzi[k])
            peggio = min(peggio, float(((np.maximum(L, q) + 0.05) / (np.minimum(L, q) + 0.05)).min()))
ok(peggio > 4.5, f"sul vetro il testo si legge in ogni punto: contrasto minimo {peggio:.2f}")
ok(tema.Colori.da({"tinta": "x", "luce": "boh", "accento": "#zzzzzz", "sfondo": "../x", "angoli": 999}) == tema.Colori(angoli=30), "impostazioni rovinate: valori normali")

print("Dati scritti nelle immagini")
s = scheda.leggi(P("con prompt.png"))
ok(s.prompt == "una donna romana, luce del tramonto" and s.negativo == "sfocato, brutto" and dict(s.impostazioni)["Seme"] == "12345", "Automatic1111")
s = scheda.leggi(P("comfy è qui.png"))
ok(s.prompt == "un tempio al mattino" and s.negativo == "pioggia" and dict(s.impostazioni)["Passi"] == "8", "ComfyUI, testo compresso")
s = scheda.leggi(P("draw things.png"))
ok(s.prompt == "una geisha a Kyoto" and s.negativo == "folla", "Draw Things")
s = scheda.leggi(P("girata.jpg"))
ok(dict(s.scatto).get("Fotocamera") == "Fotocamera di prova" and dict(s.scatto).get("Esposizione") == "1/250 s, f/2.8, ISO 200", f"dati di scatto: {s.scatto}")
ok(scheda.leggi(P("rotta.jpg")).prompt == "" and scheda.leggi(P("non c'è.jpg")).prompt == "", "file rotti o spariti: nessun errore")

print("Lettura")
e = immagini.estensioni()
print("       formati:", " ".join(sorted(e)))
ok({"jpg", "png", "webp", "tiff", "gif", "bmp"} <= e and "svg" not in e, "i formati comuni ci sono")
i, m = immagini.leggi(P("girata.jpg"), 200)
ok((m.width(), m.height()) == (400, 600) and i.pixelColor(i.width() // 2, 10).red() > 200 and i.pixelColor(i.width() // 2, i.height() - 10).blue() > 200, "raddrizzata secondo lo scatto")
ok(immagini.leggi(P("rotta.jpg"))[0].isNull(), "foto rotta: nessuna immagine")

h = os.path.join(base, "iphone.heic")
if shutil.which("heif-enc") and subprocess.run(["heif-enc", "-o", h, P("foto 1.jpg")], capture_output=True).returncode == 0:
    i, m = immagini.leggi(h, 300)
    if i.isNull():
        try:
            from gi.repository import GdkPixbuf
            GdkPixbuf.Pixbuf.new_from_file(h)
        except Exception as x:
            print("       motivo:", x)
        print("       ", subprocess.run("heif-info " + h + "; dpkg -l | grep -i heif | awk '{print $2,$3}'", shell=True, capture_output=True, text=True).stdout)
    ok("heic" in e and (m.width(), m.height()) == (1200, 800) and i.width() == 300, f"foto HEIC dell'iPhone ({'Qt' if 'heic' in {bytes(x).decode() for x in immagini.QImageReader.supportedImageFormats()} else 'GdkPixbuf'})")
else:
    print("       HEIC non provato: manca chi lo crea")

print("Finestra")
imp = foto.Impostazioni()
f = Finestra(imp)
f.resize(1240, 760)
f.show()
QTest.qWaitForWindowExposed(f)
f.apri_percorso(c)
ok(aspetta(lambda: len(f.foto) == 33), f"cartella letta: {len(f.foto)} immagini, senza il file di testo")
ok([x.nome for x in f.foto if x.nome.startswith("foto")][:3] == ["foto 1.jpg", "foto 2.jpg", "foto 3.jpg"] and [x.nome for x in f.foto].index("foto 9.jpg") < [x.nome for x in f.foto].index("foto 10.jpg"), "ordine naturale: 9 prima di 10")
ok(aspetta(lambda: len(f.lettore.mini) > 8 and not f.lettore.attese), "miniature pronte")
N = lambda n: f.elenco.dove[P(n)]
S = lambda n: uscita and f.grab().save(os.path.join(uscita, n + ".png"))
f.scegli(N("con prompt.png"))
f.griglia.setFocus()
QTest.keyClick(f.griglia, Qt.Key.Key_I)
ok(aspetta(lambda: any("donna romana" in w.text() for w in f.info.findChildren(QLabel))), "I: informazioni e prompt")
S("1-notte")
ok(f.campo.minimumSizeHint().width() <= f.info.width() - 24, "informazioni: niente tagliato a destra")
QTest.keyClick(f.griglia, Qt.Key.Key_4)
if f.voti.get(P("con prompt.png")) == 4:
    ok(foto.leggi_voto(P("con prompt.png")) == 4 and os.getxattr(P("con prompt.png"), "user.baloo.rating") == b"8", "tasto 4: quattro stelle, nel formato di Gwenview")
    QTest.mouseClick(f.stelle, Qt.MouseButton.LeftButton, pos=QPoint(13 + 26, 13))
    ok(foto.leggi_voto(P("con prompt.png")) == 2, "clic sulla seconda stella")
    f.ordine.setCurrentText("Più stelle")
    ok(f.foto[0].nome == "con prompt.png", "ordine per stelle")
    f.ordine.setCurrentText("Per nome")
else:
    ok("stelle" in f.avviso.text(), "questo disco non tiene le stelle, e il programma lo dice: " + f.avviso.text())
f.copia_prompt()
ok(app.clipboard().text().startswith("una donna romana"), "copia prompt")
f.cerca.setText("FOTO 1")
ok(len(f.foto) == 11, "cerca per nome"); f.cerca.setText("zzz"); ok(f.pila.currentIndex() == 0 and f.scelta is None, "ricerca senza risultati")
f.cerca.clear(); ok(len(f.foto) == 33, "ricerca tolta")
f.griglia.setFocus(); f.griglia.selectAll(); ok(len(f.bersaglio()) == 33, "seleziona tutto"); f.scegli(0)
for n, x in (("2-giorno", tema.KENOMA[3]), ("3-alba", tema.KENOMA[1]), ("4-petalo", tema.PRONTE[4])):
    f.usa(x); app.processEvents(); S(n)
f.pannello_colori(); app.processEvents(); S("5-colori")
ok(f.pan.isVisible() and f.pan.geometry().bottom() < f.height(), "il pannello Colori sta nella finestra")
f.usa(tema.KENOMA[0]); f.t_luci["chiaro"].click(); ok(f.colori == tema.KENOMA[3], "luce chiara: passa allo sfondo di giorno"); f.usa(tema.KENOMA[0])
QTest.keyClick(f, Qt.Key.Key_Escape); ok(not f.pan.isVisible(), "Esc chiude i colori")
f.resize(860, 520); app.processEvents(); S("6-piccola")
for k in range(860, 1240, 7): f.resize(k, 520 + k % 90); app.processEvents()
f.resize(860, 520); app.processEvents(); app.processEvents(); S("6-piccola")
v = [w for w in (f.titolo, f.cerca, f.ordine, f.t_nomi, f.grandezza) if w.isVisible()]
ok(all(a.geometry().right() < b.geometry().left() for a, b in zip(v, v[1:])) and v[-1].geometry().right() <= f.mezzo.width(), f"finestra piccola: i comandi non si accavallano ({len(v)})")
ok(f.width() <= 900, f"finestra piccola: {f.width()} × {f.height()}"); f.resize(1240, 760)
senza = [t.toolTip() for t in f.findChildren(Tasto) if not t.accessibleName()]
ok(not senza, "ogni pulsante ha un nome per chi usa la voce")

print("Schermo intero")
f.scegli(N("grande.jpg")); QTest.keyClick(f.griglia, Qt.Key.Key_Return)
g = f.intero
ok(g is not None and aspetta(lambda: g.pix is not None and not g.pix.isNull()) and g.pix.width() == 6000, "Invio: foto intera")
app.processEvents()
if uscita: g.grab().save(os.path.join(uscita, "7-intero.png"))
q = QPointF(300, 200); a = g.area(); u = (q.x() - a.x()) / a.width()
g.ingrandisci(3, q); a = g.area(); ok(abs((q.x() - a.x()) / a.width() - u) < 0.01, "lo zoom tiene fermo il punto sotto il mouse")
QTest.keyClick(g, Qt.Key.Key_Z); ok(g.zoom is None, "Z: adatta"); QTest.keyClick(g, Qt.Key.Key_Z); ok(g.zoom == 1, "Z: grandezza vera")
n = f.corrente; QTest.keyClick(g, Qt.Key.Key_Right); ok(f.corrente == n + 1 and g.zoom is None, "freccia: successiva")
f.scegli(N("rotta.jpg")); ok(aspetta(lambda: g.pix is not None and g.pix.isNull()), "foto rotta: lo dice senza fermarsi")
f.scegli(N("piccola.jpg") if P("piccola.jpg") in f.elenco.dove else N("trasparente.png")); aspetta(lambda: g.pix is not None and not g.pix.isNull()); ok(g.adatta() == 1, "le foto piccole non si gonfiano")
QTest.keyClick(g, Qt.Key.Key_Escape); ok(not g.isVisible() and f.isVisible(), "Esc: torna alle miniature")

print("Cestino")
risposta = []
def finto(self):
    risposta.append(self.text()); self.findChildren(type(self.defaultButton()))
    (self.defaultButton() if len(risposta) > 1 else [b for b in self.buttons() if b.text() == "Annulla"][0]).click(); return 0
vero, QMessageBox.exec = QMessageBox.exec, finto
f.scegli(N("foto 5.jpg")); f.cestina(); ok(os.path.exists(P("foto 5.jpg")) and "foto 5.jpg" in risposta[0], "«Annulla» non tocca niente")
f.cestina(); ok(not os.path.exists(P("foto 5.jpg")) and aspetta(lambda: len(f.foto) == 32), "spostata nel Cestino")
trovata = [os.path.join(d, n) for d, _, v in os.walk(base) for n in v if n.startswith("foto 5") and "Trash" in d and n.endswith(".jpg")]
ok(len(trovata) == 1 and hashlib.sha256(open(trovata[0], "rb").read()).hexdigest() == prima["foto 5.jpg"], "nel Cestino è intatta")
QMessageBox.exec = vero

print("Cambiamenti e memoria")
shutil.copy(P("foto 1.jpg"), P("nuova.jpg")); ok(aspetta(lambda: P("nuova.jpg") in f.elenco.dove), "una foto aggiunta compare da sola"); os.remove(P("nuova.jpg")); aspetta(lambda: P("nuova.jpg") not in f.elenco.dove)
f.apri_percorso(os.path.join(P("Sottocartella"), "dentro.jpg")); ok(aspetta(lambda: g.isVisible() and f.scelta and f.scelta.nome == "dentro.jpg"), "aperta dal gestore dei file: si vede a schermo intero"); g.close()
f.apri(os.path.join(base, "mai esistita")); ok(aspetta(lambda: "non c'è più" in f.detto.text()), "cartella sparita: lo dice")
f.close(); d = json.load(open(imp.file)); ok(d["colori"]["nome"] == "Fenice notte" and os.stat(imp.file).st_mode & 0o777 == 0o600, "impostazioni ricordate, leggibili solo da te")
dopo = impronte(); ok(set(prima) - set(dopo) == {"foto 5.jpg"} and all(prima[k] == v for k, v in dopo.items()), "tutte le altre foto sono identiche a prima")
scritte = [os.path.join(d, n) for d, _, v in os.walk(base) for n in v if not d.startswith(c) and "Trash" not in d and "impostazioni" not in n and n.lower().endswith((".jpg", ".png", ".webp"))]
ok(not scritte, "nessuna miniatura scritta sul disco")

print("Disegno e lettura insieme")
f.show(); f.apri(c); t0 = time.time()
for k in range(60):
    f.resize(900 + k * 5, 560 + k); f.vai(1); f.scrivi_info(); app.processEvents()
    if k % 10 == 0: f.apri_intero(); app.processEvents(); g.close()
ok(True, f"nessun blocco, in {time.time() - t0:.1f} s"); f.close()

print("Velocità")
grande = os.path.join(base, "tante"); os.makedirs(grande)
for k in range(5000): os.link(P(f"foto {k % 4 + 1}.jpg"), os.path.join(grande, f"n{k}.jpg"))
f.show(); t0 = time.time(); f.apri(grande); ok(aspetta(lambda: len(f.foto) == 5000, 20), f"5000 foto elencate in {time.time() - t0:.1f} s"); t0 = time.time(); aspetta(lambda: f.lettore.mini and not f.lettore.attese, 20); print(f"       prime miniature in {time.time() - t0:.1f} s"); f.close()
ok(not errori, f"nessun errore nascosto: {errori[:3]}")
shutil.rmtree(base, ignore_errors=True)
print("TUTTO BENE" if not no else f"ERRORI: {no}", flush=True)
os._exit(1 if no else 0)
