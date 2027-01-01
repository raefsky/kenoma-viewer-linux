# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove di ritocco, copie, lavori in serie, stampa e video. Solo immagini create al momento."""
import faulthandler
import hashlib
import io
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import wave

base = tempfile.mkdtemp(prefix="kenoma-prove4-", dir=os.path.expanduser("~"))
for k in ("CONFIG", "DATA", "CACHE"):
    os.environ[f"XDG_{k}_HOME"] = os.path.join(base, k.lower())
sys.path[:0] = [os.environ.get("KENOMA", "/usr/share/kenoma-viewer"), os.path.dirname(os.path.abspath(__file__))]

import numpy as np
from PIL import Image, ImageCms, ImageDraw, PngImagePlugin
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

import immagini_finte
from kenoma_viewer import cassaforte, categorie, filmato, foto, immagini, regia, ritocco, scheda, sorgente, stampa, tocchi, uscita
from kenoma_viewer.finestra import Finestra
from kenoma_viewer.ritocco import INTERO, Filigrana, Ritocco, Tocco

cassaforte.GIRI_DI_PROVA = 1000
no, uscite, errori = 0, os.environ.get("USCITA", ""), []
faulthandler.dump_traceback_later(270, exit=True)


def ok(c, s):
    global no
    print("  ok  " if c else "  NO  ", s, flush=True)
    no += not c


def aspetta(f, s=15):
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
app = QApplication(["prove4"])
app.setStyle("Fusion")
c = os.path.join(base, "Foto")
immagini_finte.crea(c, 12)
P, B = lambda n: os.path.join(c, n), lambda *n: os.path.join(base, *n)
impronta = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
prima = {n: impronta(P(n)) for n in os.listdir(c) if os.path.isfile(P(n))}
vicini = lambda a, b, t: np.abs(np.asarray(a, float) - np.asarray(b, float)).max() <= t

print("Forma")
g = random.Random(5)
W, H = 400, 260
bene = True
for _ in range(40):
    r = Ritocco(quarti=g.randrange(4), specchio=g.random() < 0.5, angolo=g.choice([0, g.uniform(-15, 15)]), taglio=g.choice([INTERO, (0.1, 0.2, 0.7, 0.6)]))
    M, (w, h) = ritocco.mappa(r, W, H)
    x, y = (np.linalg.inv(M) @ (w * g.uniform(0.2, 0.8), h * g.uniform(0.2, 0.8), 1))[:2]
    a = np.zeros((H, W, 3), np.uint8)
    yy, xx = np.ogrid[:H, :W]
    a[np.hypot(xx + 0.5 - x, yy + 0.5 - y) < 5] = 255
    z = ritocco.forma(a, r)
    vy, vx = np.nonzero(z[..., 0] > 128)
    q = M @ (x, y, 1)
    bene &= z.shape[:2] == (h, w) and len(vx) > 0 and math.hypot(vx.mean() + 0.5 - q[0], vy.mean() + 0.5 - q[1]) < 0.7
ok(bene, "ogni punto finisce dove dice la mappa: 40 forme a caso")
z = ritocco.forma(np.full((H, W, 3), 200, np.uint8), Ritocco(angolo=11))
ok(z.min() == 200, f"raddrizzando non restano angoli neri ({z.min()})")
r = Ritocco(taglio=(0.1, 0.2, 0.3, 0.4), rapporto=1.5, angolo=4)
q = r
for _ in range(4):
    q = q.ruota(True)
ok(vicini(q.taglio, r.taglio, 1e-9) and q.quarti == 0 and vicini(r.rifletti().rifletti().taglio, r.taglio, 1e-9) and vicini(r.ruota(True).ruota(False).taglio, r.taglio, 1e-9), "quattro quarti, due specchi, avanti e indietro: si torna uguali")
a = (np.random.default_rng(1).random((60, 90, 3)) * 255).astype(np.uint8)
for r in (Ritocco(specchio=True), Ritocco(quarti=1), Ritocco(quarti=2, specchio=True)):
    bene &= np.array_equal(ritocco.forma(ritocco.forma(a, r), Ritocco()), ritocco.forma(a, r)) and np.array_equal(np.sort(ritocco.forma(a, r).ravel()), np.sort(a.ravel()))
r = Ritocco(specchio=True, taglio=(0.1, 0.1, 0.5, 0.5))
ok(bene and np.array_equal(ritocco.forma(a, r.ruota(True)), np.rot90(ritocco.forma(a, r), -1)), "ruotare dopo specchio e ritaglio gira proprio ciò che si vede")

print("Ritaglio")
for _ in range(3000):
    k, l = g.choice([0, 0, g.uniform(0.3, 3)]), g.choice([(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)])
    t = ritocco.centrato(k) if k else (g.uniform(0, 0.4), g.uniform(0, 0.4), g.uniform(0.1, 0.5), g.uniform(0.1, 0.5))
    for _ in range(3):
        t = ritocco.muovi(t, l, (g.uniform(-0.5, 1.5), g.uniform(-0.5, 1.5)), k)
    bene &= t[0] >= -1e-9 and t[1] >= -1e-9 and t[0] + t[2] <= 1 + 1e-9 and t[1] + t[3] <= 1 + 1e-9 and min(t[2:]) >= 0.0299 and (not k or abs(t[2] / t[3] - k) < 1e-6)
ok(bene, "non esce mai dalla foto, non sparisce e tiene il rapporto")

print("Colore")
a = (np.random.default_rng(2).random((40, 50, 3)) * 255).astype(np.uint8)
ok(np.array_equal(ritocco.rifinisci(a, Ritocco()), a), "senza regolazioni i punti sono identici")
grigi = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, 2)
su, giu = ritocco.tinte(grigi, Ritocco(luce=0.5))[0, :, 0].astype(int), ritocco.tinte(grigi, Ritocco(luce=-0.5))[0, :, 0].astype(int)
ok((su >= np.arange(256)).all() and (giu <= np.arange(256)).all() and su[128] > 150 and giu[128] < 105 and (np.diff(su) >= 0).all() and su[0] == 0 and su[255] == 255, f"luce: sale, scende e non taglia i toni ({giu[128]}, {su[128]})")
t = ritocco.tinte(a, Ritocco(saturazione=-1))
ok(int((t.max(2).astype(int) - t.min(2)).max()) <= 1, "bianco e nero senza dominanti")
r = Ritocco(luce=0.3, contrasto=0.4, ombre=0.5, luci=-0.4, calore=0.6, saturazione=0.3)
esatto = ritocco.colore(r, a / 255) * 255
t8, t16 = ritocco.tinte(a, r), ritocco.tinte(a.astype(np.uint16) * 257, r)
ok(np.abs(t8 - esatto).mean() < 1 and np.abs(t8 - esatto).max() < 9 and vicini(t16 / 257, esatto, 0.02), f"8 e 16 bit danno lo stesso colore (scarto massimo {np.abs(t8 - esatto).max():.1f})")
t = ritocco.colore(Ritocco(calore=0.5), np.array([[[0.5, 0.5, 0.5]]]))[0, 0]
ok(t[0] > 0.52 and t[2] < 0.48, "il calore porta verso l'arancio")
buia = (a * 0.25).astype(np.uint8)
x = ritocco.automatico(Ritocco(angolo=3), buia)
ok(x.luce > 0.1 and x.contrasto > 0.1 and x.angolo == 3, f"automatico schiarisce una foto buia: {x.luce}, {x.contrasto}")
i = np.zeros((40, 40, 3), np.uint8) + 90
i[:, 20:] = 160
n8, n16 = ritocco.nitida(i, 1, 1), ritocco.nitida(i.astype(np.uint16) * 257, 1, 1)
ok(n8[20, 19, 0] < 88 and n8[20, 20, 0] > 162 and n8[20, 2, 0] == 90 and vicini(n16 / 257, n8, 1.6), "nitidezza: rinforza solo i contorni")
i = np.dstack([a, np.full(a.shape[:2], 77, np.uint8)])
ok((ritocco.rifinisci(i, r.con(nitidezza=0.5))[..., 3] == 77).all(), "la trasparenza non cambia")

print("Timbro e occhi rossi")
yy, xx = np.ogrid[:600, :800]
muro = np.zeros((600, 800, 3), np.uint8)
muro[:] = (120, 140, 160)
muro = np.clip(muro + np.random.default_rng(3).normal(0, 2, muro.shape) + (xx / 20)[..., None], 0, 255).astype(np.uint8)
mac = muro.copy()
mac[np.hypot(xx - 400, yy - 300) < 8] = (20, 10, 10)
p = (400 / 800, 300 / 600)
s = tocchi.vicino(mac, p, 0.02)
f = tocchi.applica((Tocco("timbro", (p,), 0.02, s, True),), mac)
ok(s is not None and np.abs(f[290:310, 390:410].astype(int) - muro[290:310, 390:410]).mean() < 4, "la macchia sparisce e il muro resta muro")
ok(np.array_equal(f[:, :370], mac[:, :370]) and mac[300, 400, 0] == 20, "il resto non cambia, e nemmeno l'immagine data")
f16 = tocchi.applica((Tocco("timbro", (p,), 0.02, s, True),), mac.astype(np.uint16) * 257)
ok(vicini(f16 / 257, f, 1.1), "a 16 bit è uguale")
ok(tocchi.vicino(mac, (0.5, 0.5), 0.4) is None, "se non c'è spazio da copiare lo dice")
f = tocchi.applica((Tocco("timbro", ((0.01, 0.01), (0.9, 0.02)), 0.05, (-0.5, -0.5)),), mac)
ok(np.array_equal(f[200:], mac[200:]), "un tratto oltre il bordo non fa danni")
def occhio(colore, lato=1000):
    i = Image.new("RGB", (lato, lato), (205, 160, 135))
    d = ImageDraw.Draw(i)
    d.ellipse((400, 440, 600, 560), (240, 238, 235)); d.ellipse((445, 445, 555, 555), (95, 70, 50)); d.ellipse((470, 470, 530, 530), colore); d.ellipse((485, 480, 493, 488), (255, 250, 250))
    return np.array(i)
i = occhio((200, 30, 35))
f = tocchi.applica((Tocco("occhio", ((0.5, 0.5),), 0.045),), i)
ok(f[515, 510].max() < 60 and np.array_equal(f[300:400], i[300:400]) and vicini(f[500, 420], i[500, 420], 0) and vicini(f[550, 500], i[550, 500], 3), f"la pupilla rossa diventa scura, il resto no {f[515, 510]}")
ok(tocchi.ce_pupilla_rossa(i, (0.5, 0.5), 0.045) and not tocchi.ce_pupilla_rossa(occhio((40, 25, 20)), (0.5, 0.5), 0.045) and not tocchi.ce_pupilla_rossa(i, (0.1, 0.1), 0.045), "un occhio marrone e la pelle non si toccano")
ok(f[484, 489].min() > 150, f"il riflesso bianco resta {f[484, 489]}")

print("Filigrana")
i = np.zeros((600, 900, 3), np.uint8) + 128
bene = True
for posto in range(9):
    d = np.argwhere(np.abs(ritocco.firma(i, Filigrana("© Prova", posto=posto)).astype(int) - 128).max(2) > 30)
    y, x = d.mean(0)
    bene &= len(d) > 100 and abs(x / 900 - (0.15, 0.5, 0.85)[posto % 3]) < 0.16 and abs(y / 600 - (0.1, 0.5, 0.9)[posto // 3]) < 0.16 and d.min() > 5
ok(bene, "sta dove si chiede, nei nove posti")
d = np.abs(ritocco.firma(i, Filigrana("© Prova", posto=9)).astype(int) - 128).max(2) > 30
ok(all(d[y:y + 300, x:x + 300].any() for y in (0, 300) for x in (0, 300, 600)), "ripetuta copre tutta la foto")
d = np.abs(ritocco.firma(i, Filigrana("parole " * 60, posto=4, grandezza=0.6)).astype(int) - 128).max(2) > 30
ok(d.any() and not d[:, :8].any() and not d[:, -8:].any() and not d[:4].any() and not d[-4:].any(), "un testo lungo va a capo e ci sta tutto")
Image.new("RGBA", (200, 100), (255, 0, 0, 255)).save(B("logo.png"))
f = ritocco.firma(i, Filigrana(logo=B("logo.png"), usa_logo=True, posto=0, forza=1, grandezza=0.5))
ok(vicini(f[60, 60], (255, 0, 0), 1) and f[400, 600, 0] == 128, "il logo")
ok(Filigrana(logo=B("sparito.png"), usa_logo=True).pronta is False and Filigrana().vuota and Filigrana.da({"posto": 44, "forza": "x", "testo": 3}) == Filigrana(), "logo sparito e impostazioni rovinate")
i4 = np.zeros((300, 300, 4), np.uint8)
ok(ritocco.firma(i4, Filigrana("Ciao", forza=1))[..., 3].max() > 200, "anche sopra il trasparente")

print("Le copie")
os.makedirs(B("Copie"))
def fai(n, r=Ritocco(), o=uscita.Opzioni(), nome=None):
    return uscita.copia(P(n), B("Copie"), uscita.libero(B("Copie"), nome or os.path.splitext(n)[0], uscita.tipo(n, o.formato)), r, o)
gira = Ritocco(quarti=1)
p = fai("con prompt.png", gira)
s, v = scheda.leggi(p), scheda.leggi(P("con prompt.png"))
ok(Image.open(p).size == (800, 1200) and s == v and s.prompt.startswith("una donna"), "PNG: girato, e il prompt è identico")
s, v = scheda.leggi(fai("comfy è qui.png", gira)), scheda.leggi(P("comfy è qui.png"))
ok(s == v and s.prompt == "un tempio al mattino", "PNG di ComfyUI: lo schema resta")
s, v = scheda.leggi(fai("draw things.png", gira)), scheda.leggi(P("draw things.png"))
ok(s == v and "geisha" in s.prompt, "PNG di Draw Things: i dati XMP restano")
J = uscita.Opzioni("jpg")
for n in ("con prompt.png", "comfy è qui.png", "draw things.png"):
    s, v = scheda.leggi(fai(n, gira, J)), scheda.leggi(P(n))
    ok(s.prompt == v.prompt and s.negativo == v.negativo and dict(v.impostazioni).items() <= dict(s.impostazioni).items(), f"da PNG a JPEG il prompt passa: {n} {s.impostazioni}")
p = fai("girata.jpg", Ritocco(luce=0.1))
s, v, i = scheda.leggi(p), scheda.leggi(P("girata.jpg")), Image.open(p)
ok(i.size == (400, 600) and i.getexif().get(0x0112) == 1 and s.scatto == v.scatto and i.getpixel((200, 50))[0] > 150 and i.getpixel((200, 550))[2] > 150, f"JPEG coricato: la copia è diritta e tiene i dati di scatto {s.scatto}")
s = scheda.leggi(fai("girata.jpg", Ritocco(luce=0.1), uscita.Opzioni("png")))
ok(s.scatto == v.scatto, "anche passando a PNG")
p = fai("girata.jpg", Ritocco(luce=0.1), uscita.Opzioni(conserva=False))
d = open(p, "rb").read()
ok(not scheda.leggi(p).scatto and b"Exif" not in d and b"Fotocamera" not in d, "senza «Conserva» non passa niente")
d = open(fai("con prompt.png", o=uscita.Opzioni(conserva=False)), "rb").read()
ok(b"donna" not in d and b"parameters" not in d, "nemmeno il prompt")
ok(impronta(fai("foto 1.jpg")) == prima["foto 1.jpg"] and impronta(fai("con prompt.png", o=uscita.Opzioni(lato=3000))) == prima["con prompt.png"], "se non c'è niente da cambiare la copia è identica, byte per byte")
ok(max(Image.open(fai("foto 1.jpg", o=uscita.Opzioni(lato=1080))).size) == 1080 and Image.open(fai("foto 1.jpg", o=uscita.Opzioni(lato=1600))).size == (1200, 800), "lato lungo: riduce e non ingrandisce")
i = Image.open(fai("trasparente.png", gira))
j = Image.open(fai("trasparente.png", gira, J))
ok(i.mode == "RGBA" and i.getpixel((2, 2))[3] == 0 and vicini(j.getpixel((2, 2)), (255, 255, 255), 2), "trasparenza: resta nel PNG, diventa bianca nel JPEG")
def rifiuto(n, r=gira, o=uscita.Opzioni()):
    try:
        fai(n, r, o)
    except uscita.ErroreCopia as e:
        return str(e)
for n in ("foto 1.jpg", "con prompt.png"):
    d = open(P(n), "rb").read()
    open(B("a metà" + n[-4:]), "wb").write(d[:len(d) // 2])
P_, P = P, lambda n: B(n) if n.startswith("a metà") or n == "sedici.png" or n == "viva.jpg" else P_(n)
ok(all(rifiuto(n) == "è incompleta o rovinata" for n in ("a metà.jpg", "a metà.png", "rotta.jpg")), "le foto scaricate a metà si rifiutano, con il motivo")
ok(rifiuto("foto 1.jpg", Ritocco(firma=Filigrana(logo="/niente.png", usa_logo=True))) == "manca l'immagine della filigrana", "e anche se manca il logo")
quanti = len(os.listdir(B("Copie")))
try:
    uscita.copia(P("foto 1.jpg"), B("Copie"), "foto 1.jpg", gira, uscita.Opzioni()); ok(False, "nome già usato")
except uscita.ErroreCopia as e:
    ok(str(e) == "il nome è già usato" and impronta(B("Copie", "foto 1.jpg")) == prima["foto 1.jpg"] and len(os.listdir(B("Copie"))) == quanti, "non sostituisce mai un file, e non lascia resti")
a = np.zeros((50, 70, 3), np.uint16) + np.arange(70, dtype=np.uint16)[None, :, None] * 900
ritocco.immagine(a).save(B("sedici.png"))
b, _ = ritocco.apri(fai("sedici.png", Ritocco(specchio=True)))
ok(b.dtype == np.uint16 and np.array_equal(b, a[:, ::-1]), "16 bit restano 16 bit, precisi")
largo = [x for x in ("/usr/share/color/icc/ghostscript/a98.icc", "/usr/share/color/icc/colord/AdobeRGB1998.icc") if os.path.exists(x)]
from PyQt6.QtGui import QColorSpace
icc = open(largo[0], "rb").read() if largo else bytes(QColorSpace(QColorSpace.NamedColorSpace.AdobeRgb).iccProfile())
Image.new("RGB", (60, 40), (200, 40, 40)).save(B("viva.jpg"), icc_profile=icc, quality=98)
i = Image.open(fai("viva.jpg", gira))
ok(ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(i.info.get("icc_profile", b"")))) == ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))) and vicini(i.getpixel((20, 30)), (200, 40, 40), 3), "il profilo dei colori resta")
mini = struct.pack("<H", 2) + struct.pack("<HHII", 0x0201, 4, 1, 200) + struct.pack("<HHII", 0x0202, 4, 1, 20) + b"\0\0\0\0"
e = b"II*\0" + struct.pack("<I", 8) + struct.pack("<H", 1) + struct.pack("<HHIHH", 0x0112, 3, 1, 6, 0) + struct.pack("<I", 26) + mini
e = e.ljust(200, b"\0") + b"MINIATURASEGRETISSIM"
x = uscita.pulisci_exif(e, 10, 10)
ok(x and b"MINIATURA" not in x and struct.unpack_from("<H", x, 18)[0] == 1 and uscita.pulisci_exif(b"II*\0\xff\xff\xff\xff", 1, 1) is None, "la miniatura della foto di prima si cancella; i dati rovinati si scartano")
P = P_
t = time.time()
z, _ = ritocco.apri(P("grande.jpg"))
z = ritocco.applica(z, r.con(angolo=2.5, nitidezza=0.5, firma=Filigrana("© Prova", posto=9)))
print(f"        24 megapixel con tutto: {time.time() - t:.1f} s")
ok(max(z.shape) > 5000, "una foto da 24 megapixel")
foto.scrivi_voto(P("foto 2.jpg"), 4); categorie.scrivi(P("foto 2.jpg"), ("Gita",))
p = fai("foto 2.jpg", gira)
ok(foto.leggi_voto(p) == 4 and categorie.leggi(p) == ("Gita",), "stelle e categorie passano alla copia")
v = [foto.Foto(P(f"foto {k}.jpg"), f"foto {k}.jpg", 1, 1) for k in (1, 2, 3)] + [foto.Foto("/altro/foto 1.jpg", "foto 1.jpg", 1, 1)]
ok(uscita.nomi(v, "/niente", "", "") == ["foto 1.jpg", "foto 2.jpg", "foto 3.jpg", "foto 1 2.jpg"] and uscita.nomi(v[:2], "/niente", " ../gi/ta ", "png") == ["-gi-ta 001.png", "-gi-ta 002.png"], f"nomi sempre diversi {uscita.nomi(v[:2], '/niente', ' ../gi/ta ', 'png')}")
print("La finestra del ritocco")
risposte, vere = [], (QMessageBox.exec, QMessageBox.clickedButton)
def rispondi(*v):
    """La prossima domanda riceve il pulsante con questo nome."""
    risposte.extend(v)
domande = []
def finta(self):
    domande.append(self.text())
    r = risposte.pop(0)
    b = next(b for b in self.buttons() if b.text() == r)
    self._scelto = b
    return 0
QMessageBox.exec, QMessageBox.clickedButton = finta, lambda self: self._scelto
imp = foto.Impostazioni()
f = Finestra(imp)
f.resize(1240, 740)
f.show()
QTest.qWaitForWindowExposed(f)
S = lambda n, w=None: uscite and (lascia(0.15), (w or f).grab().save(os.path.join(uscite, n + ".png")))
scegli = lambda n: f.scegli(next(k for k, x in enumerate(f.foto) if x.nome == n))
f.apri(c)
aspetta(lambda: len(f.foto) > 10)
S("e01-finestra")
scegli("foto 1.jpg")
QTest.keyClick(f, Qt.Key.Key_R)
b = f.banco
ok(b is not None and aspetta(lambda: b.immagine is not None) and f.davanti is b, "R apre il ritocco")
lascia(0.3)
S("e02-ritocco", b)
b.regole["luce"].c.setValue(30)
b.regole["calore"].c.setValue(40)
b.r_angolo.c.setValue(-35)
ok(aspetta(lambda: not b.in_corso) and b.r.luce == 0.3 and b.r.angolo == -3.5 and b.da_salvare, "i cursori cambiano la foto")
t = time.time()
b.regole["luce"].c.setValue(31)
aspetta(lambda: not b.in_corso and not b.da_rifare)
print(f"        anteprima rifatta in {(time.time() - t) * 1000:.0f} ms")
n = len(b.indietro)
b.regole["luce"].c.setValue(32); b.regole["luce"].c.setValue(33)
ok(len(b.indietro) == n, "un movimento solo, un passo solo da annullare")
b.annulla()   # Ctrl+Z vero si prova su XFCE: qui senza gestore di finestre la scorciatoia non arriva
lascia(0.1)
ok(b.r.luce < 0.33 and b.avanti, "annulla")
b.ripeti()
ok(b.r.luce == 0.33 and b.regole["luce"].c.value() == 33, "e ripeti")
QTest.keyClick(b, Qt.Key.Key_T)
aspetta(lambda: not b.in_corso and not b.da_rifare)
b.scegli_rapporto(1)
a = b.tela.riquadro()
ok(abs(a.width() - a.height()) < 2, "ritaglio quadrato, quadrato davvero")
q = b.tela.maniglia((1, 1)).toPoint()
QTest.mousePress(b.tela, Qt.MouseButton.LeftButton, pos=q); QTest.mouseMove(b.tela, q + QPointF(-90, -60).toPoint()); QTest.mouseRelease(b.tela, Qt.MouseButton.LeftButton)
lascia(0.1)
a2 = b.tela.riquadro()
ok(a2.width() < a.width() - 40 and abs(a2.width() - a2.height()) < 2, "la maniglia stringe e tiene il rapporto")
S("e03-ritaglio", b)
QTest.keyClick(b, Qt.Key.Key_T)
ok(aspetta(lambda: not b.in_corso and not b.da_rifare and abs(b.immagine.width() - b.immagine.height()) < 3), "fatto: si vede solo il quadrato")
b.s_firma.setChecked(True)
b.firma.campo.setText("© Kenoma"); b.firma.campo.textEdited.emit("© Kenoma")
aspetta(lambda: not b.in_corso and not b.da_rifare)
S("e04-filigrana", b)
QTest.keyClick(b, Qt.Key.Key_Space)
aspetta(lambda: not b.in_corso and not b.da_rifare)
ok(b.originale and b.immagine.width() > b.immagine.height(), "Spazio fa vedere l'originale")
QTest.keyClick(b, Qt.Key.Key_Space)
b.salva()
ok(aspetta(lambda: b.ultima is not None) and os.path.basename(b.ultima) == "foto 1 ritocco.jpg" and not b.da_salvare, f"copia accanto all'originale: {b.ultima}")
i = Image.open(b.ultima)
ok(abs(i.width - i.height) < 3 and impronta(P("foto 1.jpg")) == prima["foto 1.jpg"], f"con il ritaglio visto {i.size}; originale intatto")
b.close()
ok(f.banco is None and aspetta(lambda: f.scelta and f.scelta.nome == "foto 1 ritocco.jpg"), "chiudendo, la copia è scelta nella griglia")

Image.fromarray(mac).save(P("macchia.png"))
Image.fromarray(occhio((200, 30, 35))).save(P("occhio.png"))
f.ricarica()
aspetta(lambda: any(x.nome == "occhio.png" for x in f.foto))
scegli("macchia.png"); f.apri_ritocco(); b = f.banco
aspetta(lambda: b.immagine is not None)
QTest.keyClick(b, Qt.Key.Key_S)
QTest.mouseClick(b.tela, Qt.MouseButton.LeftButton, pos=b.tela.vista((0.5, 0.5)).toPoint())
ok(aspetta(lambda: not b.in_corso and not b.da_rifare) and len(b.r.tocchi) == 1 and b.immagine.pixelColor(400, 300).red() > 100, "timbro: un clic e la macchia non c'è più")
b.ruota()
aspetta(lambda: not b.in_corso and not b.da_rifare)
QTest.mouseClick(b.tela, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, b.tela.vista((0.2, 0.3)).toPoint())
ok(b.fonte is not None and vicini(b.fonte, (0.2, 0.3), 0.01), f"Ctrl-clic sceglie da dove copiare, anche a foto girata {b.fonte}")
q = [b.tela.vista(z).toPoint() for z in ((0.6, 0.6), (0.65, 0.62), (0.7, 0.66))]
n = len(b.indietro)
QTest.mousePress(b.tela, Qt.MouseButton.LeftButton, pos=q[0]); [QTest.mouseMove(b.tela, z) for z in q[1:]]; lascia(0.05); S("e05-timbro", b); QTest.mouseRelease(b.tela, Qt.MouseButton.LeftButton, pos=q[-1])
ok(len(b.r.tocchi) == 2 and len(b.r.tocchi[1].punti) >= 2 and len(b.indietro) == n + 1, "un tratto è un passo solo")
rispondi("Annulla"); b.close()
ok(f.banco is b and domande[-1] == "Chiudere senza salvare?", "chiudendo senza salvare chiede, e «Annulla» resta lì")
QTest.keyClick(b, Qt.Key.Key_N)
ok(f.coperto and not b.isVisible(), "N copre anche il ritocco")
S("e06-coperto")
f.scopri()
ok(b.isVisible() and len(b.r.tocchi) == 2, "e scoprendo il lavoro è ancora lì")
rispondi("Chiudi senza salvare"); b.close()
ok(f.banco is None, "chiuso senza salvare")
aspetta(lambda: len(f.foto) > 10)
scegli("occhio.png"); f.apri_ritocco(); b = f.banco
aspetta(lambda: b.immagine is not None)
b.usa("occhio"); b.r_raggio.c.setValue(45)
QTest.mouseClick(b.tela, Qt.MouseButton.LeftButton, pos=b.tela.vista((0.2, 0.2)).toPoint())
ok(not b.r.tocchi and b.avviso.isVisible(), "dove non c'è rosso avvisa")
QTest.mouseClick(b.tela, Qt.MouseButton.LeftButton, pos=b.tela.vista((0.5, 0.5)).toPoint())
ok(len(b.r.tocchi) == 1 and aspetta(lambda: not b.in_corso and not b.da_rifare and b.immagine.pixelColor(510, 515).red() < 60), "occhi rossi: un clic")
S("e07-occhio", b)
b.salva(); aspetta(lambda: b.ultima)
ok(scheda.leggi(b.ultima) is not None and Image.open(b.ultima).getpixel((510, 515))[0] < 60, "anche nella copia")
b.resize(900, 560); lascia(0.2); S("e08-ritocco-piccolo", b); b.close()
aspetta(lambda: len(f.foto) > 10)
scegli("rotta.jpg") if any(x.nome == "rotta.jpg" for x in f.foto) else None
f.apri_ritocco(); b = f.banco
ok(aspetta(lambda: b.rovinata) and not b.t_salva.isEnabled(), "una foto rotta non si ritocca, e lo dice"); b.close()

print("Lavori in serie")
f.ricarica(); lascia(0.5)
QTest.keyClick(f, Qt.Key.Key_L)
s = f.pan_serie
ok(s.isVisible(), "L apre il pannello")
lascia(0.2); S("e09-serie")
f.griglia.clearSelection()
for k, x in enumerate(f.foto):
    if x.nome in ("foto 3.jpg", "foto 4.jpg", "con prompt.png", "rotta.jpg", "foto 2.jpg"):
        f.griglia.selectionModel().select(f.elenco.index(k), f.griglia.selectionModel().SelectionFlag.Select)
lascia(0.1)
s.cambia(formato="jpg", lato=1080); s.nome.setText("Gita"); s.con_firma.setChecked(True); s.colori.setChecked(True)
ok("5 immagini" in s.quante.text() and s.esempio.text() == "Esempio: Gita 001.jpg" and s.colori.isVisible(), f"{s.quante.text()} {s.esempio.text()}")
lascia(0.2); S("e10-serie-scelte")
s.avvia(); ok(aspetta(lambda: not s.al_lavoro, 30), "finito")
v = sorted(os.listdir(P("Copie")))
ok(len(s.officina.copie) == 4 and len(s.officina.errori) == 1 and "rotta" in s.officina.errori[0] and len(v) == 4 and sorted(max(Image.open(os.path.join(P("Copie"), x)).size) for x in v) == [900, 1080, 1080, 1080], f"quattro copie e un errore spiegato: {v} {s.officina.errori}")
lascia(0.2); S("e11-serie-fatta")
ok(any(foto.leggi_voto(x) == 4 for x in s.officina.copie.values()) and all(x in f.catalogo.foto for x in s.officina.copie.values() if categorie.leggi(x)), "le stelle passano, le categorie entrano nell'elenco")
ok(not [x for x in os.listdir(P("Copie")) if x.startswith(".")], "nessun resto provvisorio")
s.con_firma.setChecked(False); s.colori.setChecked(False); s.cambia(formato="png", lato=0); f.griglia.selectAll(); s.nome.setText("Tante"); s.avvia(); s.ferma()
ok(aspetta(lambda: s.officina.in_corso == 0, 30) and s.officina.interrotto and len(s.officina.copie) < len(f.foto) and "Interrotto" in s.riassunto(), f"interrotto: {s.riassunto()}")
QTest.keyClick(f, Qt.Key.Key_Escape)

print("La stampa")
o = stampa.Foglio(per_foglio=6, margine=10, spazio=5)
v = stampa.celle((595, 842), o)
ok(len(v) == 6 and all(x.left() > 28 and x.right() < 567 and x.top() > 28 and x.bottom() < 814 for x in v) and not any(a.intersects(b) for k, a in enumerate(v) for b in v[k + 1:]), "sei riquadri dentro i margini, senza sovrapporsi")
ok(stampa.foglio(stampa.Foglio(), [(1200, 800)] * 3)[0] > 800 and stampa.foglio(stampa.Foglio(), [(800, 1200)])[0] < 600, "il verso automatico segue le foto")
q = stampa.posto(v[0], (1200, 800), o)
ok(abs(q[0].width() / q[0].height() - 1.5) < 0.001 and not q[3] and stampa.posto(v[0], (400, 1200), stampa.Foglio(per_foglio=6, gira=True))[3], "proporzioni giuste; gira se conviene")
ok(stampa.Foglio.da({"carta": "B7", "per_foglio": 5, "margine": "x"}) == stampa.Foglio(), "impostazioni rovinate")
f.griglia.clearSelection()
for k, x in enumerate(f.foto):
    if x.nome in ("foto 3.jpg", "foto 4.jpg", "foto 5.jpg", "girata.jpg", "trasparente.png"):
        f.griglia.selectionModel().select(f.elenco.index(k), f.griglia.selectionModel().SelectionFlag.Select)
QTest.keyClick(f, Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier); lascia(0.1)
s = f.stampa
ok(s is not None and len(s.scelte) == 5 and aspetta(lambda: not s.attese), "Ctrl+P apre la stampa")
lascia(0.3); S("e12-stampa", s)
s.cambia(per_foglio=4, nomi=True); aspetta(lambda: not s.attese); lascia(0.3); S("e13-stampa-quattro", s)
ok(s.quanti == 2, "cinque foto, quattro per foglio: due fogli")
def pdf(p):
    r = B("pagina"); shutil.rmtree(r, ignore_errors=True); os.makedirs(r)
    subprocess.run(["pdftoppm", "-r", "50", "-png", p, os.path.join(r, "p")], check=True)
    return [Image.open(os.path.join(r, x)).convert("RGB") for x in sorted(os.listdir(r))], subprocess.run(["pdfinfo", p], capture_output=True, text=True).stdout
s.scrivi_pdf(B("uno.pdf")); ok(aspetta(lambda: s.lavoro is None and os.path.exists(B("uno.pdf")), 30), "PDF salvato")
v, t = pdf(B("uno.pdf"))
ok(len(v) == 2 and "A4" in t and "foto" not in " ".join(t.lower().split()).replace("title: foto", ""), f"due pagine A4, senza nomi nei dati: {t.split('Page size:')[-1].split(chr(10))[0].strip()}")
a = np.asarray(v[0]).astype(int)
ok((a.min(2) < 200).mean() > 0.3 and a[2, 2].min() == 255, "le foto ci sono e il margine è bianco")
if uscite:
    v[0].save(os.path.join(uscite, "e14-pdf.png"))
s.cambia(per_foglio=1, nomi=False, carta="10 × 15 cm", margine=0.0, riempi=True); aspetta(lambda: not s.attese); lascia(0.2); S("e15-stampa-riempi", s)
prima_pdf = impronta(B("uno.pdf")); s.scrivi_pdf(B("uno.pdf")); aspetta(lambda: s.lavoro is None, 30)
v, t = pdf(B("uno.pdf"))
ok(len(v) == 5 and np.asarray(v[0])[3:-3, 3:-3].min(2).mean() < 250 and impronta(B("uno.pdf")) != prima_pdf and os.path.exists(B("data", "Trash", "files", "uno.pdf")), f"10 × 15 senza margini, cinque fogli; il PDF di prima è nel Cestino {t.split('Page size:')[-1].split(chr(10))[0].strip()}")
from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
vero = QPrintDialog.exec
def su_file(self):
    self.printer().setOutputFormat(QPrinter.OutputFormat.PdfFormat); self.printer().setOutputFileName(B("stampante.pdf")); return 1
QPrintDialog.exec = su_file
s.cambia(carta="A4", margine=10.0, riempi=False, per_foglio=2); aspetta(lambda: not s.attese); s.stampa()
ok(aspetta(lambda: s.lavoro is None and os.path.exists(B("stampante.pdf")), 30), "la stampante finta riceve il lavoro")
QPrintDialog.exec = vero
ok(aspetta(lambda: f.sistema == 0, 3), "chiusa la finestra del sistema, il programma lo sa")
v, t = pdf(B("stampante.pdf")); ok(len(v) == 3 and (np.asarray(v[0]).min(2) < 200).mean() > 0.3, "tre fogli, con le foto")
if uscite: v[0].save(os.path.join(uscite, "e16-stampante.png"))
s.close(); ok(f.stampa is None and not [x for x in os.listdir(base) if x.startswith(".kenoma")], "chiusa, senza resti")

print("Il video")
f.griglia.clearSelection()
f.resize(1240, 900)
f.pannello_show(); lascia(0.3); f.pan_show.area.verticalScrollBar().setValue(99999); S("e17-video")
with wave.open(B("nota.wav"), "wb") as w:
    w.setparams((1, 2, 22050, 0, "NONE", "")); w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(k / 8))) for k in range(22050)))
f.spettacolo = regia.Spettacolo.da({"durata": 2, "passaggio": 0.6, "titolo": True, "musica": [B("nota.wav"), B("sparita.mp3")], "giro": True, "volume": 1, "barra": True})
v = [x for x in f.foto if x.nome in ("foto 1.jpg", "foto 2.jpg", "rotta.jpg", "foto 3.jpg")]
def sonda(p):
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames", "-of", "json", p], capture_output=True, text=True).stdout)
    return {x["codec_type"]: x for x in d["streams"]}, d["format"]
def quadro(p, t):
    return np.asarray(Image.open(io.BytesIO(subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", p, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout)).convert("RGB")).astype(int)
def gira(p, tempo=100):
    t = time.time(); f.gira_video(v, p, "Le mie foto"); r = f.ripresa; aspetta(lambda: r.finito, tempo)
    print(f"        {r.fatti} fotogrammi in {time.time() - t:.0f} s, con OpenGL: {r.con_scheda}"); return r
f.video = filmato.Scelte("Quadrato")
filmato.MISURE["Quadrato"] = (540, 540)   # più piccolo: le prove devono finire presto
r = gira(B("video.mp4"))
ok(r.finito and not r.errore and os.path.exists(B("video.mp4")), f"video pronto {r.errore}")
f.segna_video(); lascia(0.2); f.pan_show.area.verticalScrollBar().setValue(99999); S("e18-video-pronto")
q, g1 = sonda(B("video.mp4"))
atteso = 3 * 2 + 0.6 + 6
ok(q["video"]["codec_name"] == "h264" and q["video"]["width"] == 540 and abs(int(q["video"]["nb_read_frames"]) - atteso * 30) < 6 and abs(float(g1["duration"]) - atteso) < 0.3, f"h264, {q['video']['nb_read_frames']} fotogrammi per {atteso:.1f} s")
ok("audio" in q and abs(float(q["audio"]["duration"]) - atteso) < 0.3 and "nota" not in json.dumps(g1) and "foto" not in json.dumps(g1.get("tags", {})), "musica fino alla fine, nessun nome nei dati")
n = quadro(B("video.mp4"), 1.5)
ok(n.max() > 200 and (n > 200).mean() < 0.2, "il titolo su fondo nero")
if uscite:
    for k, t in enumerate((1.5, 4.2, 5.3, atteso - 1.5)):
        Image.fromarray(quadro(B("video.mp4"), t).astype(np.uint8)).save(os.path.join(uscite, f"e19-quadro{k}.png"))
n, vera = quadro(B("video.mp4"), 4.4), np.asarray(Image.open(P("foto 1.jpg")).convert("RGB")).astype(int)
ok(np.abs(n[200:340, 60:480].mean((0, 1)) - vera[300:500, 130:1070].mean((0, 1))).max() < 22, f"i colori sono quelli della foto {n[200:340, 60:480].mean((0, 1)).round()} {vera[300:500, 130:1070].mean((0, 1)).round()}")
f.spettacolo.musica, f.video = [], filmato.Scelte("Quadrato", True, True); v = v[:2]
r = gira(B("video.mp4")); q, g1 = sonda(B("video.mp4"))
ok(not r.errore and q["video"]["codec_name"] == "hevc" and q["video"]["r_frame_rate"] == "60/1" and "audio" not in q, f"leggero e fluido: hevc a 60, senza musica {r.errore}")
f.gira_video(v, B("fermo.mp4"), "x"); aspetta(lambda: f.ripresa.fatti > 20); f.ripresa.ferma()
ok(aspetta(lambda: f.ripresa.finito) and f.ripresa.interrotto and not os.path.exists(B("fermo.mp4")) and not [x for x in os.listdir(base) if x.startswith(".kenoma")], "interrotto: non resta niente")
f.gira_video(v, "/proc/no.mp4", "x"); ok(aspetta(lambda: f.ripresa.finito) and "scrivere" in f.ripresa.errore, f"cartella vietata: {f.ripresa.errore}")
f.spettacolo = regia.Spettacolo()
f.pannello_show()

print("Con la cassaforte e le cartelle private")
x = cassaforte.crea(B("Cassa"), "cassa finta di prova", "7KQM R4TX 9HWP 2VCD N6JF 8YBA E3GS M5ZK")
f.cassa.posto = B("Cassa")
y = x.aggiungi(P("con prompt.png")); x.aggiungi(P("foto 4.jpg"))
f.vai_cassaforte(); f.cassa.entrata(x)
ok(aspetta(lambda: len(f.foto) == 2), "due foto dentro")
foto.scrivi_voto(sorgente.percorso(y.id, y.nome), 5); categorie.scrivi(sorgente.percorso(y.id, y.nome), ("Segreta",))
scegli("con prompt.png"); f.apri_ritocco(); b = f.banco; aspetta(lambda: b.immagine is not None); b.ruota(); b.salva()
ok(aspetta(lambda: b.ultima) and sorgente.in_cassa(b.ultima), "la copia ritoccata resta nella cassaforte")
ok(scheda.leggi(b.ultima).prompt.startswith("una donna") and foto.leggi_voto(b.ultima) == 5 and categorie.leggi(b.ultima) == ("Segreta",) and immagini.misura(b.ultima) == (800, 1200), "con prompt, stelle e categorie")
b.close(); ok(aspetta(lambda: len(f.foto) == 3 and f.scelta and f.scelta.nome == "con prompt ritocco.png"), "ed è scelta")
f.pan_serie.avvia(); ok(f.pan_serie.officina is None or not f.pan_serie.al_lavoro, "in serie dalla cassaforte: no")
f.apri_stampa(); s = f.stampa; aspetta(lambda: not s.attese); lascia(0.2)
ok(s.n_privata.isVisible(), "la stampa avvisa che sono private"); S("e20-stampa-privata", s)
rispondi("Annulla"); s.salva_pdf(); ok(domande[-1] == "Queste foto stanno nella cassaforte" and s.lavoro is None, "il PDF chiede prima")
s.close()
f.apri_ritocco(); b = f.banco; aspetta(lambda: b.immagine is not None); b.ruota()
f.chiudi_cassaforte(); ok(f.banco is None and not risposte, "chiudendo la cassaforte il ritocco sparisce senza domande")
p = P("Sottocartella"); f.apri(p); aspetta(lambda: len(f.foto) == 1)
f.blocco.scegli("prova1234"); f.blocco.rendi(p); f.blocco.sblocca(p); f.apri(p); aspetta(lambda: len(f.foto) == 1)
f.apri_ritocco(); b = f.banco; aspetta(lambda: b.immagine is not None); b.ruota(); f.richiudi_private()
ok(f.banco is None, "richiudendo le cartelle private anche"); f.apri(c); aspetta(lambda: len(f.foto) > 10)

print("Fine")
scegli("foto 5.jpg"); f.apri_intero(); lascia(0.3); S("e21-intero", f.intero); ok(f.intero.stelle.geometry().right() < f.intero.tasti[5].x() and f.intero.barra.width() >= f.intero.barra.sizeHint().width(), "a schermo intero stelle e pulsanti non si toccano"); QTest.keyClick(f.intero, Qt.Key.Key_R); ok(f.banco is not None and not f.intero.isVisible(), "R anche a schermo intero")
aspetta(lambda: f.banco.immagine is not None); f.banco.ruota(); rispondi("Annulla"); f.close(); ok(f.isVisible() and f.banco is not None, "uscendo con un ritocco non salvato chiede prima")
rispondi("Chiudi senza salvare"); f.close(); ok(not f.isVisible(), "e poi si chiude")
ok({n: impronta(P(n)) for n in prima} == prima, "gli originali sono identici a prima")
resti = [os.path.join(a, x) for a, _, v in os.walk(base) for x in v if x.startswith(".kenoma")]
ok(not resti, f"nessun file provvisorio {resti}")
ok(not errori, f"nessun errore nascosto: {errori[:3]}")
shutil.rmtree(base, ignore_errors=True)
print("TUTTO BENE" if not no else f"ERRORI: {no}", flush=True)
os._exit(1 if no else 0)
