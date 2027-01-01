# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove di «Nascondi», cartelle private e cassaforte. Solo casseforti finte, con foto create al momento."""
import faulthandler
import hashlib
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata

sys.path[:0] = [os.environ.get("KENOMA", "/usr/share/kenoma-viewer"), os.path.dirname(os.path.abspath(__file__))]
from kenoma_viewer import cassaforte
from kenoma_viewer.cassaforte import Guaio

cassaforte.GIRI_DI_PROVA = 1000
PW, REC = "cassa finta di prova", "7KQM R4TX 9HWP 2VCD N6JF 8YBA E3GS M5ZK"
if len(sys.argv) > 1:   # parte «figlia»: lavora finché qualcuno non la uccide
    x = cassaforte.apri(sys.argv[2], password=PW)
    print("via", flush=True)
    i = 0
    while True:
        if sys.argv[1] == "aggiungi":
            print(x.aggiungi(sys.argv[3]).id, flush=True)
        else:
            x.cambia(recupero=REC)
            i += 1

base = tempfile.mkdtemp(prefix="kenoma-prove3-", dir=os.path.expanduser("~"))
for k in ("CONFIG", "DATA", "CACHE"):
    os.environ[f"XDG_{k}_HOME"] = os.path.join(base, k.lower())
os.makedirs(os.path.join(base, "config"))
with open(os.path.join(base, "config", "user-dirs.dirs"), "w") as f:
    f.write(f'XDG_PICTURES_DIR="{base}/Immagini"\n')

from PIL import Image
from PyQt6.QtCore import QByteArray, QMimeData, QPointF, Qt, QTimer, QUrl
from PyQt6.QtGui import QDropEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QFileDialog, QLineEdit, QMenu, QMessageBox

import immagini_finte
from kenoma_viewer import blocco, cassa, categorie, foto, immagini, pezzi, scheda, sorgente
from kenoma_viewer.finestra import Finestra

no, uscita, errori = 0, os.environ.get("USCITA", ""), []
faulthandler.dump_traceback_later(220, exit=True)


def ok(c, s):
    global no
    print("  ok  " if c else "  NO  ", s, flush=True)
    no += not c


def perche(f, *a, **k):
    """Il motivo per cui si rifiuta, o nullo se accetta."""
    try:
        f(*a, **k)
    except Guaio as e:
        return e.perche


def aspetta(f, s=12):
    fine = time.time() + s
    while time.time() < fine:
        app.processEvents()
        if f():
            return True
        time.sleep(0.004)
    return bool(f())


def lascia(s):
    aspetta(lambda: False, s)


B = lambda *n: os.path.join(base, *n)
byte = lambda p: open(p, "rb").read()
impronta = lambda p: hashlib.sha256(byte(p)).hexdigest()
qui = os.path.dirname(os.path.abspath(__file__))

print("Il motore")
os.makedirs(B("M"))
g = random.Random(3)
fatti = {n: g.randbytes(k) for n, k in {"vuota.jpg": 0, "una.jpg": 1, "però è.png": 5000, "bordo.jpg": 1 << 20, "grande.tif": (1 << 20) * 3 + 77}.items()}
for n, d in fatti.items():
    open(B("M", n), "wb").write(d)
ok(perche(cassaforte.crea, B("C"), "corta", REC) == "corta" and not os.path.exists(B("C")), "password corta rifiutata, niente resti")
x = cassaforte.crea(B("C"), PW, REC)
v = {n: x.aggiungi(B("M", n)) for n in fatti}
ok(all(x.leggi(v[n].id) == fatti[n] for n in fatti), "ogni foto torna identica, anche vuota e da 3 MB")
ok(x.elenco()[1] == [] and {y.nome for y in x.elenco()[0]} == set(fatti) and x.controlla() == [], "elenco giusto e controllo pulito")
ok(perche(cassaforte.apri, B("C"), PW) == "usata", "due programmi insieme: no")
x.chiudi()
ok(perche(x.leggi, v["una.jpg"].id) == "chiusa" and perche(x.elenco) == "chiusa", "chiusa: non si legge più")
ok(perche(cassaforte.apri, B("C"), PW + "x") == "segreto" and perche(cassaforte.apri, B("C"), None, REC[:-1] + "A") == "segreto", "segreti sbagliati rifiutati")
x = cassaforte.apri(B("C"), recupero=REC.lower().replace(" ", "-"))
x.cambia(password=unicodedata.normalize("NFC", "così è più sicura"))
x.chiudi()
x = cassaforte.apri(B("C"), password=unicodedata.normalize("NFD", "così è più sicura"))
ok(x.giusto(password="così è più sicura") and not x.giusto(password=PW), "cambio password, accenti scritti in due modi")
x.cambia(password=PW)
ok(all(len(cassaforte.nuova_chiave().split()) == 8 and cassaforte.pulita(cassaforte.nuova_chiave()) for _ in range(50)) and cassaforte.pulita("0" * 32) is None, "chiavi nuove ben fatte")
os.symlink(B("M", "una.jpg"), B("M", "filo.jpg"))
ok(perche(x.aggiungi, B("M", "filo.jpg")) == "nonfile", "un collegamento non entra")
tutto = b"".join(byte(os.path.join(r, n)) + n.encode() for r, _, f in os.walk(B("C")) for n in f)
ok(b"grande.tif" not in tutto and "però".encode() not in tutto and fatti["grande.tif"][:64] not in tutto and fatti["grande.tif"][-64:] not in tutto, "nei file cifrati non c'è niente in chiaro")
ok(all(os.stat(os.path.join(r, n)).st_mode & 0o077 == 0 for r, _, f in os.walk(B("C")) for n in f if n != "LEGGIMI.txt" and n != ".blocco"), "file leggibili solo da chi usa il PC")

print("Manomissioni")
p = B("C", "dati", v["però è.png"].id + ".vis")
sano, male = byte(p), 0
for i in [0, 8, 30, 56, 57, 61, 300, len(sano) // 2, len(sano) - 60, len(sano) - 1]:
    d = bytearray(sano)
    d[i] ^= 1
    open(p, "wb").write(d)
    male += perche(x.leggi, v["però è.png"].id) != "rovinata"
for d in (sano[:-1], sano[:60], sano + b"x", b""):
    open(p, "wb").write(d)
    male += perche(x.leggi, v["però è.png"].id) != "rovinata"
ok(male == 0, "un solo bit cambiato, tagliata o allungata: sempre scoperta")
ok(x.controlla() and len(x.elenco()[0]) == 4, "le altre si vedono ancora")
q = B("C", "dati", v["una.jpg"].id + ".vis")
altra = byte(q)
open(p, "wb").write(altra)
ok(perche(x.leggi, v["però è.png"].id) == "rovinata", "una foto al posto di un'altra: scoperta")
open(p, "wb").write(sano)

print("Fuori, tolte, contorno")
os.makedirs(B("F"))
open(B("F", "una.jpg"), "wb").write(b"mia")
u = x.porta_fuori(v["una.jpg"].id, B("F"))
ok(os.path.basename(u) == "una 2.jpg" and byte(u) == fatti["una.jpg"] and byte(B("F", "una.jpg")) == b"mia" and os.stat(u).st_mode & 0o777 == 0o644, "portata fuori senza sovrascrivere")
ok(abs(os.stat(u).st_mtime - os.stat(B("M", "una.jpg")).st_mtime) < 1, "con la sua data")
cattivo = x._aggiungi(B("M", "una.jpg"), {"nome": "../../fuga.jpg", "grandezza": 1, "creata": None, "modificata": None, "aggiunta": 1.0}, lambda: False)
ok(os.path.dirname(x.porta_fuori(cattivo.id, B("F"))) == B("F") and not os.path.exists(B("fuga.jpg")), "un nome furbo non esce dalla cartella")
x.metti(bytes([5]), "stelle", v["una.jpg"].id)
ok(x.prendi("stelle", v["una.jpg"].id) == b"\5" and x.prendi("stelle", v["bordo.jpg"].id) is None, "stelle cifrate accanto")
x.togli(cattivo.id)
x.togli(v["una.jpg"].id)
ok(len(x.elenco()[0]) == 4 and len(x.elenco(True)[0]) == 2, "tolte, ma recuperabili")
x.rimetti(v["una.jpg"].id)
x.svuota_tolte()
ok(len(x.elenco()[0]) == 5 and not x.elenco(True)[0] and x.prendi("stelle", v["una.jpg"].id) == b"\5", "rimessa; svuotate solo le altre")
ok(perche(x.aggiungi, B("M", "grande.tif"), lambda: True) == "interrotto" and not [n for n in os.listdir(B("C", "dati")) if n.startswith(".")], "interrotta: niente resti")

print("Copia di riserva")
os.makedirs(B("Disco"))
ok(perche(x.copia_riserva, B("C", "dati")) == "dentro", "non dentro sé stessa")
r = x.copia_riserva(B("Disco"))
ok(r.nuove == 5 and not r.rovinate and cassaforte.e_riserva(r.cartella), "cinque foto copiate")
n = x.aggiungi(B("M", "bordo.jpg"))
p2 = os.path.join(r.cartella, "dati", v["grande.tif"].id + ".vis")
d = bytearray(byte(p2))
d[5000] ^= 1
open(p2, "wb").write(d)
x.togli(v["vuota.jpg"].id)
r = x.copia_riserva(B("Disco"))
ok((r.nuove, r.riparate, r.spostate, r.gia) == (1, 1, 1, 4), f"aggiornata: {r}")
x.chiudi()
shutil.move(B("C"), B("persa"))
ok(perche(cassaforte.ripristina, r.cartella, B("M")) == "esiste", "non sovrascrive niente")
cassaforte.ripristina(r.cartella, B("C"))
x = cassaforte.apri(B("C"), password=PW)
ok(x.controlla() == [] and x.leggi(v["grande.tif"].id) == fatti["grande.tif"] and not cassaforte.e_riserva(B("C")), "riportata: tutto sano")
y = cassaforte.crea(B("C2"), PW, REC)
ok(perche(y.copia_riserva, B("Disco")) == "altra", "la copia di un'altra cassaforte non si tocca")
y.chiudi()
x.chiudi()

print("Spegnimenti improvvisi")
mal = 0
for k in range(8):
    z = subprocess.Popen([sys.executable, __file__, "aggiungi" if k < 6 else "cambia", B("C"), B("M", "grande.tif")], stdout=subprocess.PIPE, text=True)
    z.stdout.readline()
    time.sleep(0.05 + 0.07 * k)
    z.send_signal(signal.SIGKILL)
    detti = z.stdout.read().split()
    z.wait()
    x = cassaforte.apri(B("C"), password=PW)
    e, rotte = x.elenco()
    ids = {y.id for y in e}
    mal += bool(rotte) or not set(detti) <= ids or any(i.startswith(".prov-") for i in os.listdir(B("C", "dati"))) or any(x.leggi(y.id) != fatti["grande.tif"] for y in e if y.nome == "grande.tif") or not x.giusto(recupero=REC)
    for y in e:
        if y.nome == "grande.tif" and y.id != v["grande.tif"].id:
            x.togli(y.id)
    x.svuota_tolte()
    x.chiudi()
ok(mal == 0, "otto interruzioni: niente di rovinato, niente resti")

print("La cassaforte fatta dal Mac")
shutil.copytree(os.path.join(qui, "cassa-del-mac"), B("Mac"))
ATTESE = {"rossa però.png": "176f0e42b0dc9522e3db32e852a190f95eda485f67925e98c71b67ef5e3c75aa", "scatto.heic": None, "verde.png": "91099dcf3350cab0261d2f5109bd5bce7106c3b9e99024f9c32485ad5fb07f47"}
for s in ({"password": PW}, {"recupero": REC}):
    x = cassaforte.apri(B("Mac"), **s)
    e, rotte = x.elenco()
    N = {unicodedata.normalize("NFC", y.nome): y for y in e}
    ok(not rotte and set(N) == set(ATTESE) and all(h is None or hashlib.sha256(x.leggi(N[n].id)).hexdigest() == h for n, h in ATTESE.items()) and len(x.elenco(True)[0]) == 1, f"si apre con la {list(s)[0]}: foto identiche")
    x.chiudi()


def indipendente(c, modo, segreto):
    o = subprocess.run([sys.executable, os.path.join(qui, "apri-cassaforte.py"), c, modo], input=segreto, capture_output=True, text=True)
    return {r.split(" ", 2)[2]: r.split(" ")[1] for r in o.stdout.splitlines()}, o.stderr[-300:]


app = QApplication(["prove3"])
app.setStyle("Fusion")
sys.excepthook = lambda *a: (errori.append(a[1]), sys.__excepthook__(*a))

x = cassaforte.apri(B("Mac"), password=PW)
sorgente.aperta = x
for y in x.elenco()[0]:
    q = sorgente.percorso(y.id, y.nome)
    i, _ = immagini.leggi(q)
    ok(i.size().width() * i.size().height() == 60000, f"{y.nome} dal Mac: si vede, letta dalla memoria")
    if y.nome.startswith("rossa"):
        ok(foto.leggi_voto(q) == 4 and categorie.leggi(q) == ("Segreta",) and categorie.di_cassa["Segreta"]["colore"] == "#57ab5a", "con le stelle e le categorie del Mac")
x.chiudi()
sorgente.aperta = None
categorie.di_cassa.clear()

print("Nascondi e cartelle private")
c = B("Foto")
immagini_finte.crea(c, 12)
P = lambda n: os.path.join(c, n)
priv = B("Foto", "Sottocartella")
prima = {n: impronta(P(n)) for n in os.listdir(c) if os.path.isfile(P(n))}
imp = foto.Impostazioni()
f = Finestra(imp)
f.resize(1240, 740)
f.show()
QTest.qWaitForWindowExposed(f)
S = lambda n, w=None: uscita and (w or f).grab().save(os.path.join(uscita, n + ".png"))
T = lambda w, *t: [QTest.keyClick(w, k) for k in t]
K = Qt.Key
f.apri_percorso(c)
aspetta(lambda: len(f.foto) == 21 and not f.lettore.attese)


def rispondi(*scritto, poi=None, annulla=False):
    """Alla prossima finestrella con password scrive e conferma."""
    visti = []

    def fai():
        w = QApplication.activeModalWidget()
        if not isinstance(w, pezzi.Domanda):
            return QTimer.singleShot(30, fai)
        visti.append(w)
        for a, b in zip(w.campi, scritto):
            a.setText(b)
        if annulla:
            return w.reject()
        w.si.click()
        if w.isVisible():
            visti.append(w.male.text())
            if poi:
                S(poi, w)
            w.reject()
    QTimer.singleShot(30, fai)
    return visti


f.scegli(3)
T(f.griglia, K.Key_N)
ok(f.coperto and f.tenda.isVisible() and not f.griglia.isVisible() and not f.anteprima.isVisible() and not f.titolo.isVisible(), "N: tutto coperto, sotto è nascosto davvero")
S("c1-coperto")
T(f, K.Key_Return, K.Key_S, K.Key_C, K.Key_I, K.Key_Delete)
app.processEvents()
ok(f.coperto and not f.proiettore and not f.confronto and not (f.intero and f.intero.isVisible()) and not f.avviso.isVisible(), "coperto, i tasti non aprono niente")
T(f.tenda, K.Key_Return)
ok(aspetta(lambda: not f.coperto and f.griglia.isVisible() and len(f.foto) == 21), "Invio: si torna")
f.scegli(2)
T(f.griglia, K.Key_Return)
aspetta(lambda: f.intero and f.intero.isVisible())
T(f.intero, K.Key_N)
ok(f.coperto and not f.intero.isVisible(), "N dallo schermo intero")
f.scopri()
aspetta(lambda: len(f.foto) == 21)
f.griglia.selectAll()
f.scegli(0)
f.griglia.setFocus()
T(f.griglia, K.Key_S)
aspetta(lambda: f.proiettore is not None, 4)
T(f.proiettore, K.Key_N)
ok(f.coperto and f.proiettore is None, "N dallo slideshow")
f.scopri()
aspetta(lambda: len(f.foto) == 21)
m = QMenu(f)
m.addAction("prova")
m.popup(f.mapToGlobal(f.rect().center()))
f.copri()
ok(not m.isVisible(), "anche i menu si chiudono")
f.scopri()
lascia(0.2)
visti = rispondi("abc", "abc", poi=None)
f.rendi_privata(priv)
ok("almeno 4" in visti[1] and not f.blocco.private, "password troppo corta: niente")
rispondi("blocco1", "blocco1")
f.rendi_privata(priv)
ok(f.blocco.chiusa(priv) and f.blocco.pronto, "cartella privata")
t = open(f.blocco.file).read()
ok("blocco1" not in t and os.stat(f.blocco.file).st_mode & 0o777 == 0o600, "della password solo l'impronta")
f.apri_percorso(os.path.join(priv, "dentro.jpg"))
lascia(0.3)
ok(not f.foto and f.t_sblocca.isVisible() and "privata" in f.detto.text(), "una foto aperta da fuori: si ferma alla porta")
S("c2-privata")
visti = rispondi("sbagliata")
f.sblocca()
ok(visti[1] == "Password sbagliata." and not f.foto, "password sbagliata")
rispondi("blocco1")
f.sblocca()
ok(aspetta(lambda: len(f.foto) == 1 and f.scelta) and imp.leggi("ultima", "") == "", "sbloccata: riprende da lì, e non resta ricordata")
if f.intero and f.intero.isVisible():
    f.intero.close()
link = B("scorciatoia")
os.symlink(priv, link)
ok(not f.blocco.chiusa(link) and blocco.Blocco().chiusa(link), "vale anche passando da un collegamento; riaprendo il programma è chiusa")
f.pannello_privacy()
lascia(0.3)
S("c3-privacy")
ok(f.pan_privacy.isVisible() and f.p_richiudi.isVisible(), "pannello Privacy")
f.richiudi_private()
ok(not f.foto and f.t_sblocca.isVisible() and not f.schede, "Richiudi adesso")
f.p_scelte["chiedi"].setChecked(True)
f.p_scelte["sfocate"].setChecked(True)
f.p_scelte["riservata"].setChecked(True)
f.pannello_privacy()
f.apri(c)
aspetta(lambda: len(f.foto) == 21 and not f.lettore.attese)
lascia(0.2)
S("c4-sfocate")
ok(imp.leggi("ultima", "x") == "" and foto.Impostazioni().leggi("privacy", {})["sfocate"] is True, "modalità riservata: non ricorda la cartella")
f.copri()
rispondi("boh")
f.scopri()
ok(f.coperto, "per tornare serve la password")
rispondi("blocco1")
f.scopri()
ok(not f.coperto, "giusta: si torna")
if os.path.exists(P("foto 1.jpg")) and not categorie.scrivi(os.path.join(priv, "dentro.jpg"), ("Gita",)):
    categorie.scrivi(P("foto 1.jpg"), ("Gita",))
    f.catalogo.visti({os.path.join(priv, "dentro.jpg"): ("Gita",), P("foto 1.jpg"): ("Gita",)})
    f.elenca_categorie()
    ok(f.catalogo.conti(f.blocco.chiusa)["Gita"] == 1, "nelle categorie le private chiuse non si contano")
    f.apri(categorie.SCHEMA + "Gita")
    ok(aspetta(lambda: len(f.foto) == 1) and f.foto[0].nome == "foto 1.jpg", "né si vedono")
    from kenoma_viewer.doppioni import sfoglia
    ok(not any("dentro" in str(y) for y in sfoglia(c, f.est, lambda: False, f.blocco.chiusa)) and any("dentro" in str(y) for y in sfoglia(c, f.est, lambda: False)), "né si cercano i doppioni lì dentro")
rispondi("blocco1")
f.togli_privata(os.path.realpath(priv))
ok(not f.blocco.private and os.path.exists(os.path.join(priv, "dentro.jpg")), "protezione tolta, la foto è sempre lì")
for k in ("chiedi", "sfocate", "riservata"):
    f.p_scelte[k].setChecked(False)
d = B("pulita.jpg")
ok(immagini.copia_pulita(P("girata.jpg"), d) and Image.open(d).size == (400, 600) and not Image.open(d).getexif() and impronta(P("girata.jpg")) == prima["girata.jpg"], "copia pulita: dritta e senza dati di scatto")
d = B("pulita.png")
ok(immagini.copia_pulita(P("con prompt.png"), d) and not Image.open(d).text and b"Seed" not in byte(d) and not immagini.copia_pulita(d, d), "e senza prompt; mai sopra l'originale")

print("La cassaforte nella finestra")
os.makedirs(B("Immagini"), exist_ok=True)
ok(os.path.dirname(cassa.posto_normale()) == B("Immagini"), "starà in Immagini: " + cassa.posto_normale())
z = f.cassa
z.posto = ""
f.vai_cassaforte()
lascia(0.2)
ok(z.isVisible() and z.schermata == "inizio" and not f.b_cassa.isVisible(), "la prima volta si presenta")
S("d1-inizio")
z.comincia()
z.a.setText("corta")
z.b.setText("corta")
z.password_scelta()
ok(z.schermata == "password" and "troppo corta" in z.l_errore.text(), "password corta: lo dice")
z.a.setText(PW)
z.b.setText(PW + "!")
z.password_scelta()
ok("uguali" in z.l_errore.text(), "due diverse: lo dice")
lascia(0.1)
S("d2-password")
z.b.setText(PW)
T(z.b, K.Key_Return)
ok(z.schermata == "chiave", "Invio porta alla chiave")
lascia(0.1)
S("d3-chiave")
chiave = z.nuova["chiave"]
z.vai("verifica")
z.a.setText(chiave.split()[2])
z.b.setText("AAAA")
z.conferma_chiave()
ok("gruppo 7" in z.l_errore.text() and not os.path.exists(cassa.posto_normale()), "un gruppo sbagliato: non crea niente")
z.b.setText(chiave.split()[6].lower())
T(z.b, K.Key_Return)
ok(aspetta(lambda: z.x is not None and z.schermata is None) and f.in_cassa and cassaforte.esiste(z.posto), "creata e aperta")
lascia(0.2)
ok(f.b_cassa.isVisible() and "vuota" in f.detto.text(), "barra della cassaforte, e dice che è vuota")
S("d4-vuota")

seg = B("Segrete")
os.makedirs(seg)
immagini_finte.scena(900).save(os.path.join(seg, "segretissima.jpg"), quality=90)
shutil.copy(P("con prompt.png"), os.path.join(seg, "con prompt.png"))
shutil.copy(P("girata.jpg"), os.path.join(seg, "girata.jpg"))
open(os.path.join(seg, "rotta.jpg"), "wb").write(b"\xff\xd8\xff no")
open(os.path.join(seg, "appunti.txt"), "w").write("niente")
segno = byte(os.path.join(seg, "segretissima.jpg"))[2000:2048]
stelle = not foto.scrivi_voto(os.path.join(seg, "segretissima.jpg"), 4)
heic = next((os.path.join(r, n) for r, _, v2 in os.walk("/usr/share/doc") for n in v2 if n.endswith(".heic")), None)
if heic:
    shutil.copy(heic, os.path.join(seg, "scatto.heic"))
m = hashlib.md5(QUrl.fromLocalFile(os.path.join(seg, "segretissima.jpg")).toEncoded().data()).hexdigest()
mini = B("cache", "thumbnails", "normal", m + ".png")
os.makedirs(os.path.dirname(mini))
open(mini, "wb").write(b"miniatura in chiaro")
quanti = 4 + bool(heic)
md = QMimeData()
md.setUrls([QUrl.fromLocalFile(seg)])
f.dropEvent(QDropEvent(QPointF(400, 300), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
ok(aspetta(lambda: z.aggiunta and z.aggiunta.finito), "trascinate dentro")
app.processEvents()
a = z.aggiunta
ok(len(a.riuscite) == quanti and not a.errori, f"{len(a.riuscite)} al sicuro {a.errori}")
S("d5-aggiunte")
a.cestina = True
z.fine_aggiunta()
ok(aspetta(lambda: len(f.foto) == quanti), "si vedono nella cassaforte")
resta = [n for n in os.listdir(seg)]
ok(resta == ["appunti.txt"] or "non spostati" in f.avviso.text(), f"originali nel Cestino: resta {resta}")
ok(not os.path.exists(mini), "via anche la miniatura del gestore dei file")
ok(aspetta(lambda: not f.lettore.attese), "miniature lette dalla memoria")
lascia(0.3)
S("d6-foto")
dove = {y.nome: y for y in f.foto}
ok(immagini.leggi(dove["girata.jpg"].percorso)[0].size().height() == 600 and immagini.misura(dove["segretissima.jpg"].percorso) == (1200, 800), "si leggono, dritte")
if heic:
    ok(not immagini.leggi(dove["scatto.heic"].percorso)[0].isNull(), "anche HEIC dalla memoria")
ok("romana" in str(scheda.leggi(dove["con prompt.png"].percorso)), "e i prompt")
if stelle:
    ok(f.voti.get(dove["segretissima.jpg"].percorso) == 4, "le stelle sono entrate con la foto")
f.scegli(f.elenco.dove[dove["segretissima.jpg"].percorso])
f.vota(5)
ok(z.x.prendi("stelle", sorgente.id_di(dove["segretissima.jpg"].percorso)) == b"\5", "stelle nuove, cifrate")
f.assegna("Nomesegreto", True)
ok(categorie.leggi(dove["segretissima.jpg"].percorso) == ("Nomesegreto",) and "Nomesegreto" in f.nomi_qui and "Nomesegreto" not in f.catalogo.nomi, "la categoria nata qui resta qui")
f.filtra_categoria("Nomesegreto")
ok(len(f.foto) == 1, "e si può filtrare")
f.togli_filtri()
f.copia_file()
ok("Porta fuori" in f.avviso.text(), "niente copia negli appunti")
f.apri_doppioni()
ok(f.doppioni is None, "niente doppioni qui")
f.s_nome.setText("Segreto")
f.salva_spettacolo()
ok(not imp.leggi("spettacoli", []), "gli spettacoli della cassaforte non si salvano fuori")
f.scegli(0)
T(f.griglia, K.Key_Return)
ok(aspetta(lambda: f.intero.isVisible() and not f.intero.attese), "schermo intero")
lascia(0.2)
S("d7-intero", f.intero)
T(f.intero, K.Key_Escape)
lascia(0.1)
z.aggiungi([P("foto 1.jpg"), P("foto 1.jpg")])
aspetta(lambda: z.aggiunta and z.aggiunta.finito)
ok(z.aggiunta.gia == 1 and len(z.x.elenco()[0]) == quanti + 1, "la stessa foto due volte entra una volta sola")
z.fine_aggiunta()
aspetta(lambda: len(f.foto) == quanti + 1)
z.porta_in([next(y for y in f.foto if y.nome == "segretissima.jpg")], B("F"))
ok(aspetta(lambda: os.path.exists(B("F", "segretissima.jpg"))) and aspetta(lambda: "portata fuori" in f.avviso.text()), "portata fuori")
ok(segno in byte(B("F", "segretissima.jpg")) and categorie.leggi(B("F", "segretissima.jpg")) == (), "identica, senza la categoria segreta")
os.unlink(B("F", "segretissima.jpg"))
f.catalogo.togli({B("F", "segretissima.jpg")})
z.togli_subito([y for y in f.foto if y.nome == "foto 1.jpg"])
ok(len(f.foto) == quanti and len(z.x.elenco(True)[0]) == 1, "tolta, ma recuperabile")
z.vai("opzioni")
lascia(0.2)
S("d8-impostazioni")
ok(z.isVisible() and not f.b_cassa.isVisible() and z.tolte == 1, "impostazioni")
n = len(z.x.elenco()[0])
f.avviso.hide()
z.setFocus()
T(z, K.Key_Return, K.Key_Delete, K.Key_S, K.Key_5)
ok(not f.foto and not f.scelta and not f.proiettore and not f.intero.isVisible() and QApplication.activeModalWidget() is None and len(z.x.elenco()[0]) == n, "lì i tasti non toccano le foto dietro")
z.copia_riserva(B("Disco2")) if os.makedirs(B("Disco2")) is None else None
ok(aspetta(lambda: z.riserva and z.riserva.finito) and z.riserva.esito is not None, f"copia di riserva {z.riserva.errore if z.riserva else ''}")
app.processEvents()
S("d9-riserva")
ok(z.riserva_quando and cassaforte.e_riserva(z.riserva_posto), "e si ricorda dov'è")
z.vai("cambia")
z.c.setText("non questa")
z.a.setText("password nuova di prova")
z.b.setText("password nuova di prova")
T(z.b, K.Key_Return)
ok(aspetta(lambda: "attuale non è giusta" in z.l_errore.text()), "cambio: la vecchia sbagliata non passa")
z.c.setText(PW)
T(z.b, K.Key_Return)
ok(aspetta(lambda: z.schermata == "opzioni") and z.x.giusto(password="password nuova di prova"), "password cambiata")
f.vai_cassaforte()
aspetta(lambda: len(f.foto) == quanti)

print("Chiudersi")
p = f.foto[0].percorso
f.copri()
ok(z.x is None and sorgente.aperta is None and not f.foto and not f.lettore.mini and not f.schede and not f.lettore.misure, "Nascondi chiude la cassaforte e svuota la memoria")
ok(immagini.leggi(p)[0].isNull() and not categorie.di_cassa, "chiusa: non si legge più niente")
f.scopri()
lascia(0.2)
ok(z.schermata == "chiusa" and z.isVisible(), "si torna davanti alla porta")
S("d10-chiusa")
for i in range(3):
    z.a.setText("sbagliata davvero")
    T(z.a, K.Key_Return)
    aspetta(lambda: not z.occupata)
ok("Troppi tentativi" in z.l_errore.text() and z.attesa > 5, "tre errori: si aspetta")
z.attesa = 1
z.aspetta()
z.a.setText("password nuova di prova")
T(z.a, K.Key_Return)
ok(aspetta(lambda: z.x is not None and len(f.foto) == quanti), "giusta: si apre")
ora = cassa.adesso()
z.controlla_uso(ora + 9 * 60)
ok(z.x is not None, "nove minuti: ancora aperta")
z.controlla_uso(ora + 11 * 60)
ok(z.x is None and z.schermata == "chiusa" and not f.foto, "undici: si è chiusa da sola")
z.vai("recupero")
z.a.setText(chiave[:-1])
z.apri_con_chiave()
ok("31 caratteri" in z.l_errore.text(), "chiave incompleta: lo dice")
z.a.setText(chiave.lower())
T(z.a, K.Key_Return)
ok(aspetta(lambda: z.schermata == "nuova"), "la chiave di recupero apre")
z.a.setText(PW)
z.b.setText(PW)
T(z.b, K.Key_Return)
ok(aspetta(lambda: z.schermata is None and len(f.foto) == quanti), "password nuova, dentro")
f.scegli(0)
T(f.griglia, K.Key_Return)
aspetta(lambda: f.intero.isVisible())
bus = f.guardiano.fili
ok("kenoma-guardia" in bus, f"ascolta il blocco dello schermo {bus}")
subprocess.run(["dbus-send", "--session", "--type=signal", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver.ActiveChanged", "boolean:false"])
lascia(0.4)
ok(z.x is not None, "schermo sbloccato: niente")
subprocess.run(["dbus-send", "--session", "--type=signal", "/org/xfce/ScreenSaver", "org.xfce.ScreenSaver.ActiveChanged", "boolean:true"])
ok(aspetta(lambda: z.x is None, 4) and not f.intero.isVisible(), "schermo bloccato: cassaforte chiusa, anche dallo schermo intero")
z.a.setText(PW)
T(z.a, K.Key_Return)
aspetta(lambda: z.x is not None and len(f.foto) == quanti)
f.resize(860, 520)
lascia(0.3)
S("d11-piccola")
ok(f.width() <= 900, f"finestra piccola: {f.width()}")
posto = z.posto
f.close()
ok(z.x is None, "chiudendo il programma si chiude anche lei")
resti = []
for r, dd, ff in list(os.walk(base)) + [(r, d, [n for n in v2 if os.path.isfile(os.path.join(r, n)) and os.access(os.path.join(r, n), os.R_OK)]) for r, d, v2 in os.walk("/tmp")]:
    for n in ff:
        q = os.path.join(r, n)
        try:
            d = byte(q)
        except OSError:
            continue
        cestino = "/Trash/" in q or "/.Trash" in q
        if not cestino and (segno in d or b"segretissima" in d.lower() or b"nomesegreto" in d.lower() or PW.encode() in d or chiave.encode() in d):
            resti.append(q)
ok(not resti, f"sul disco nessuna traccia in chiaro, né nomi né password {resti}")
v1, e1 = indipendente(posto, "password", PW)
ok(len(v1) == quanti and v1.get("con prompt.png") == prima["con prompt.png"], f"il lettore indipendente la apre {e1}")
v1, e1 = indipendente(posto, "recupero", chiave)
ok(len(v1) == quanti, f"anche con la chiave {e1}")
ok({n: impronta(P(n)) for n in prima} == prima, "le foto normali sono identiche a prima")
if uscita:   # una cassaforte finta da aprire poi con il Mac
    x = cassaforte.crea(os.path.join(uscita, "cassa-linux"), PW, REC)
    y = x.aggiungi(P("foto 1.jpg"))
    x.aggiungi(P("comfy è qui.png"))
    x.metti(bytes([3]), "stelle", y.id)
    sorgente.aperta = x
    categorie.scrivi(sorgente.percorso(y.id, y.nome), ("Dal PC",))
    x.togli(x.aggiungi(P("foto 2.jpg")).id)
    x.chiudi()
    shutil.make_archive(os.path.join(uscita, "cassa-linux"), "tar", uscita, "cassa-linux")
    shutil.rmtree(os.path.join(uscita, "cassa-linux"))
ok(not errori, f"nessun errore nascosto: {errori[:3]}")
shutil.rmtree(base, ignore_errors=True)
print("TUTTO BENE" if not no else f"ERRORI: {no}", flush=True)
os._exit(1 if no else 0)
