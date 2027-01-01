# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Una mano finta per le prove su XFCE: muove il mouse e batte i tasti davvero (xdotool), e guarda che cosa succede.

La mano lavora in un filo suo; al programma chiede le cose sul filo principale, come `gui(...)`."""
import faulthandler
import json
import os
import subprocess
import sys
import threading
import time
import traceback

sys.path[:0] = [os.environ.get("KENOMA", "/usr/share/kenoma-viewer"), os.path.dirname(os.path.abspath(__file__))]
from PyQt6.QtCore import QObject, QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtWidgets import QAbstractButton, QAbstractScrollArea, QApplication, QColorDialog, QComboBox, QFileDialog, QLabel, QLineEdit, QMenu, QScrollArea, QSlider, QStyle, QStyleOptionSlider, QToolButton

USCITA, CASA = os.environ["USCITA"], os.path.expanduser("~")
visti, toccati, difetti, rotti, errori = {}, set(), {}, [], []
T = {"f": None, "sezione": ""}
faulthandler.dump_traceback_later(int(os.environ.get("TEMPO", 400)), exit=True)
sys.excepthook = lambda *a: (errori.append(f"[{T['sezione']}] {a[1]!r}"), traceback.print_exception(*a))


class Ponte(QObject):
    s = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.s.connect(self.fai, Qt.ConnectionType.QueuedConnection)

    def fai(self, x):
        f, r, e = x
        try:
            r.append((f(), None))
        except Exception as g:
            r.append((None, g))
        e.set()


ponte = Ponte()


def gui(f, t=20):
    r, e = [], threading.Event()
    ponte.s.emit((f, r, e))
    if not e.wait(t):
        raise TimeoutError("il programma non risponde")
    if r[0][1]:
        raise r[0][1]
    return r[0][0]


def aspetta(f, t=8):
    fine = time.time() + t
    while True:
        try:
            if gui(f):
                return True
        except (AttributeError, RuntimeError, IndexError):   # una finestra non ancora aperta, o già chiusa
            pass
        if time.time() > fine:
            return False
        time.sleep(0.06)


def x(*a):
    subprocess.run(["xdotool", *map(str, a)], check=True, timeout=15)


def tasto(*k):
    x("key", *k)
    time.sleep(0.15)


def scatta(n):
    subprocess.run(["scrot", "-o", os.path.join(USCITA, n.replace("/", "-")[:80] + ".png")], check=False)


# --- Trovare

def nome(w):
    if isinstance(w, QAbstractButton):
        s = w.text().strip().replace("&&", "\0").replace("&", "").replace("\0", "&")
        return s or w.toolTip() or w.accessibleName()
    return w.accessibleName() or w.toolTip() or getattr(w, "placeholderText", str)()


def in_cima():
    return QApplication.activePopupWidget() or QApplication.activeModalWidget() or QApplication.activeWindow() or T["f"]


def casa_di(w):
    return type(w.window()).__name__


TIPI = (QAbstractButton, QComboBox, QSlider, QLineEdit)
SISTEMA = (QFileDialog, QColorDialog)


def guarda():
    """Segna tutto ciò che si può premere adesso, e i difetti che si vedono."""
    c = in_cima()
    c = c.window()
    if isinstance(c, SISTEMA) or c.metaObject().className().startswith(("QPrint", "QPage")):
        return
    s = c.screen().availableGeometry()
    if not c.isFullScreen() and not isinstance(c, QMenu) and not s.contains(c.frameGeometry()):
        g = c.frameGeometry()
        difetti.setdefault(f"finestra fuori dallo schermo: {type(c).__name__} {g.x()},{g.y()} {g.width()}×{g.height()}", T["sezione"])
    bottoni = []
    for w in c.findChildren(TIPI):
        if not w.isVisible() or w.window() is not c or w.objectName().startswith("qt_") or not nome(w) and isinstance(w, QLineEdit):
            continue
        n = nome(w)
        if not n and isinstance(w.parentWidget(), QLineEdit):
            continue   # la crocetta che svuota il campo è di Qt
        if w.isEnabled():
            visti.setdefault((casa_di(w), type(w).__name__, n), T["sezione"])
        if isinstance(w, QAbstractButton):
            bottoni.append((w, n))
            solo = isinstance(w, QToolButton) and w.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
            if w.text() and not solo and w.width() < w.fontMetrics().horizontalAdvance(w.text().strip()) + (20 if not w.icon().isNull() and type(w).__name__ == "Tasto" else 0):
                difetti.setdefault(f"scritta tagliata: «{n}» in {casa_di(w)}", T["sezione"])
        r, p = QRect(QPoint(0, 0), w.size()), w
        while p is not c and p.parentWidget():   # tagliato di lato da chi lo contiene
            r.translate(p.pos())
            p = p.parentWidget()
            if r.left() < -1 or r.right() > p.width():
                difetti.setdefault(f"esce di lato: «{n}» in {casa_di(w)}", T["sezione"])
                break
    for i, (a, n) in enumerate(bottoni):
        for b, m in bottoni[i + 1:]:
            if a.parentWidget() is b.parentWidget() and a.geometry().intersects(b.geometry()):
                difetti.setdefault(f"si toccano: «{n}» e «{m}» in {casa_di(a)}", T["sezione"])
    for w in c.findChildren(QLabel):
        if w.isVisible() and w.text() and type(w).__name__ == "QLabel" and not w.wordWrap() and w.textFormat() == Qt.TextFormat.PlainText:
            if max(w.fontMetrics().horizontalAdvance(z) for z in w.text().split("\n")) > w.width() + 1:
                difetti.setdefault(f"scritta tagliata: «{w.text()[:50]}» in {casa_di(w)}", T["sezione"])
        elif w.isVisible() and w.wordWrap() and w.text() and w.hasHeightForWidth() and w.heightForWidth(w.width()) > w.height() + 2:
            difetti.setdefault(f"righe tagliate: «{w.text()[:50]}» in {casa_di(w)}", T["sezione"])


def trova(n, dove=None, tipo=TIPI):
    """Il primo comando visibile con questo nome. `dove` è una funzione che dà il contenitore."""
    c = dove() if dove else in_cima()
    v = [w for w in ([c] if isinstance(c, tipo) else []) + c.findChildren(tipo) if w.isVisible() and w.window() is c.window()]
    for prova in (lambda w: nome(w) == n, lambda w: w.toolTip() == n, lambda w: nome(w).startswith(n) or w.toolTip().startswith(n)):
        for w in v:
            if prova(w):
                return w
    raise LookupError(f"non trovo «{n}» in {type(c).__name__}; ci sono: {[nome(w) for w in v][:40]}")


def punto(w, q=None):
    """Porta in vista `w` e dice dove cliccare. Protesta se sopra c'è qualcos'altro."""
    p = w.parentWidget()
    while p:
        if isinstance(p, QScrollArea):
            p.ensureWidgetVisible(w, 0, 12)
        p = p.parentWidget()
    QApplication.processEvents()
    g = w.mapToGlobal(q or w.rect().center())
    if not w.isEnabled():
        raise LookupError(f"«{nome(w)}» è spento")
    h = QApplication.widgetAt(g)
    if h is not w and not w.isAncestorOf(h if h else w.window()):
        raise LookupError(f"«{nome(w)}» è coperto da {type(h).__name__} «{h.objectName() if h else ''}» a {g.x()},{g.y()}")
    return g.x(), g.y()


# --- Fare

def premi(x_, y_, b=1, volte=1, con=None):
    x("mousemove", x_ - 3, y_ - 1)
    x("mousemove", x_, y_)
    time.sleep(0.04)
    if con:
        x("keydown", con)
    x("click", "--repeat", volte, "--delay", 90, b)
    if con:
        x("keyup", con)
    time.sleep(0.2)


def clic(n, dove=None, **k):
    def f():
        guarda()
        w = trova(n, dove)
        toccati.add((casa_di(w), type(w).__name__, nome(w)))
        return punto(w)
    premi(*gui(f), **k)


def clic_su(w, q=None, **k):
    """`w` è una funzione che dà un riquadro qualunque; `q` il punto dentro, in frazioni."""
    def f():
        y = w()
        if nome(y):
            toccati.add((casa_di(y), type(y).__name__, nome(y)))
        return punto(y, QPoint(int(y.width() * q[0]), int(y.height() * q[1])) if q else None)
    premi(*gui(f), **k)


def voce(*nomi):
    """Sceglie in un menu aperto, passando per i sottomenu."""
    for n in nomi:
        def f():
            for m in reversed([w for w in QApplication.topLevelWidgets() if isinstance(w, QMenu) and w.isVisible()]):
                visti.update({("QMenu", "voce", a.text()): T["sezione"] for a in m.actions() if a.text() and a.isEnabled()})
                for a in m.actions():
                    if a.text().replace("&&", "&") == n:
                        toccati.add(("QMenu", "voce", a.text()))
                        g = m.mapToGlobal(m.actionGeometry(a).center())
                        return g.x(), g.y()
            return None
        if not aspetta(lambda: f() is not None, 3):
            scatta(f"NO menu {n}")
            x("key", "Escape")
            raise LookupError(f"nel menu manca «{n}»")
        premi(*gui(f))


def scegli_in(n, s, dove=None):
    """Una tendina: la apre e clicca la voce."""
    clic(n, dove)
    def f():
        c = next(w for w in QApplication.allWidgets() if isinstance(w, QComboBox) and w.isVisible() and w.view().isVisible())
        i = c.model().index(c.findText(s) if isinstance(s, str) else s, 0)
        if not i.isValid():
            raise LookupError(f"nella tendina «{n}» manca «{s}»: {[c.itemText(k) for k in range(c.count())]}")
        v = c.view()
        v.scrollTo(i)
        g = v.viewport().mapToGlobal(v.visualRect(i).center())
        return g.x(), g.y()
    time.sleep(0.25)
    premi(*gui(f))


def trascina(n, k, dove=None):
    """Un cursore: prende il pomello e lo porta a `k`, da 0 a 1."""
    def f():
        guarda()
        w = trova(n, dove, QSlider)
        toccati.add((casa_di(w), type(w).__name__, nome(w)))
        o = QStyleOptionSlider()
        w.initStyleOption(o)
        r = w.style().subControlRect(QStyle.ComplexControl.CC_Slider, o, QStyle.SubControl.SC_SliderHandle, w)
        a = punto(w, r.center())
        b = w.mapToGlobal(QPoint(int(8 + (w.width() - 16) * k), r.center().y()))
        return (*a, b.x(), b.y())
    a, b, c, d = gui(f)
    tira((a, b), (c, d))


def tira(a, b):
    x("mousemove", *a)
    time.sleep(0.05)
    x("mousedown", 1)
    for k in (0.3, 0.6, 1):
        x("mousemove", round(a[0] + (b[0] - a[0]) * k), round(a[1] + (b[1] - a[1]) * k))
        time.sleep(0.04)
    x("mouseup", 1)
    time.sleep(0.2)


def scrivi(s):
    x("type", "--delay", 12, s)
    time.sleep(0.15)


def scrivi_in(n, s, dove=None):
    clic(n, dove)
    tasto("ctrl+a")
    tasto("BackSpace")
    scrivi(s)


def file(s, pulsante):
    """La finestra per scegliere un file: scrive il percorso e clicca il pulsante."""
    if not aspetta(lambda: isinstance(QApplication.activeModalWidget(), QFileDialog) and QApplication.activeModalWidget().isActiveWindow(), 6):
        raise LookupError("non si è aperta la finestra per scegliere il file")
    if s is None:
        return clic("Annulla")
    time.sleep(0.2)
    tasto("ctrl+a")
    scrivi(s)
    time.sleep(0.3)
    if gui(lambda: QApplication.activePopupWidget() is not None):
        tasto("Escape")
    clic(pulsante)
    time.sleep(0.2)


def miniatura(n, **k):
    def f():
        v = T["f"]
        i = v.elenco.index(next(j for j, y in enumerate(v.foto) if y.nome == n))
        v.griglia.scrollTo(i)
        QApplication.processEvents()
        return punto(v.griglia.viewport(), v.griglia.visualRect(i).center())
    premi(*gui(f), **k)


def cartella(n, **k):
    def f():
        v = T["f"]
        i = next(i for i in v.voci_albero() if i.text(0) == n)
        v.albero.scrollToItem(i)
        return punto(v.albero.viewport(), v.albero.visualItemRect(i).center())
    premi(*gui(f), **k)


def gestore():
    """Si è aperto il gestore dei file? Lo chiude."""
    fine = time.time() + 12
    while time.time() < fine:
        v = subprocess.run(["xdotool", "search", "--onlyvisible", "--class", "^thunar$"], capture_output=True, text=True).stdout.split()
        if v:
            time.sleep(0.6)
            for w in v:
                subprocess.run(["xdotool", "windowclose", w], capture_output=True)
            time.sleep(0.5)
            return True
        time.sleep(0.2)
    return False


# --- Il resoconto

def p(cosa, fai, poi=None, t=8):
    """Un passo: fa e controlla. Se va male lo dice, scatta una foto e va avanti."""
    try:
        fai()
        bene = poi is None or aspetta(poi, t)
        motivo = "" if bene else "nessun effetto"
        gui(guarda)
    except Exception as e:
        bene, motivo = False, f"{type(e).__name__}: {e}"
    print(("  ok   " if bene else "  NO   ") + cosa + (f" — {motivo}" if motivo else ""), flush=True)
    if not bene:
        rotti.append(cosa)
        scatta("NO " + cosa)
    return bene


def rimetti():
    """Dopo una sezione si torna alla finestra principale, comunque sia andata."""
    for _ in range(4):
        w = QApplication.activePopupWidget() or QApplication.activeModalWidget()
        if w:
            w.close()
    f = T["f"]
    if f.banco:
        f.banco.chiudi_subito()
    for w in (f.proiettore, f.confronto, f.doppioni, f.intero, f.stampa):
        if w and w.isVisible():
            w.close()
    for q, _ in f.pannelli:
        if q.isVisible():
            f.apri_pannello(q)
    f.activateWindow()


def sezione(s, f):
    T["sezione"] = s
    print(f"\n{s}", flush=True)
    t = time.time()
    try:
        f()
    except Exception as e:
        traceback.print_exc()
        rotti.append(f"{s}: {e!r}")
        scatta("NO " + s)
    try:
        gui(rimetti)
    except Exception as e:
        rotti.append(f"{s}, tornando indietro: {e!r}")
    time.sleep(0.4)
    print(f"        {time.time() - t:.0f} s", flush=True)


def parti(prova, parte):
    """Avvia il programma come fa una persona, e la mano in un filo a parte."""
    from kenoma_viewer import app

    def mano():
        try:
            while not (QApplication.instance() and getattr(QApplication.instance(), "finestra", None)):
                time.sleep(0.05)
            T["f"] = QApplication.instance().finestra
            aspetta(lambda: T["f"].isActiveWindow() and len(T["f"].foto) > 5, 20)
            time.sleep(0.8)
            prova(T["f"])
        except BaseException as e:
            traceback.print_exc()
            rotti.append(repr(e))
        with open(os.path.join(USCITA, f"elenco-{parte}.json"), "w") as g:
            json.dump({"visti": [[*k, s] for k, s in visti.items()], "toccati": [list(k) for k in toccati]}, g, ensure_ascii=False)
        print("\nDifetti visti:", *(f"\n  DIF  {k}   [{s}]" for k, s in difetti.items()) if difetti else ["nessuno"])
        print("Errori nascosti:", *(f"\n  ERR  {e}" for e in errori) if errori else ["nessuno"])
        print(f"ESITO {parte}: " + ("TUTTO BENE" if not rotti and not errori else f"{len(rotti)} passi andati male"), flush=True)
        os._exit(0)   # l'esito lo decide clic.sh, che legge tutte le parti
    threading.Thread(target=mano, daemon=True).start()
    app.avvia([os.path.join(CASA, "Immagini")])
