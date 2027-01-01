# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lo slideshow salvato come video. Il tempo è calcolato, non misurato: nessun fotogramma si perde, anche su un PC lento.

I fotogrammi vanno a ffmpeg senza passare dal disco; il file compare con il suo nome solo quando è finito."""
import os
import shutil
import subprocess
import tempfile
import threading
from dataclasses import asdict, dataclass, replace

from PyQt6.QtCore import QFile, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter

from . import immagini, palco, regia

MISURE = {"Full HD": (1920, 1080), "4K": (3840, 2160), "Verticale": (1080, 1920), "Quadrato": (1080, 1080)}


@dataclass(frozen=True)
class Scelte:
    misura: str = "Full HD"
    fluido: bool = False
    leggero: bool = False

    @staticmethod
    def da(d):
        return Scelte(d["misura"] if d.get("misura") in MISURE else "Full HD", d.get("fluido") is True, d.get("leggero") is True) if isinstance(d, dict) else Scelte()

    def dizionario(self):
        return asdict(self)


def disponibile():
    return shutil.which("ffmpeg") is not None


def per_video(s):
    """Un video ha sempre una fine."""
    return replace(s, giro=False, musica=[b for b in s.musica if os.path.isfile(b)])


def durata(n, s, secondi_musica=0):
    return n * regia.Regia.tempo(s, n, secondi_musica) + s.passaggio + (regia.T_TITOLO + regia.T_FINE if s.titolo else 0)


class Interrotto(Exception):
    pass


class Guasto(Exception):
    pass


class _Scheda:
    """Disegna in memoria con OpenGL. Va bene anche quello fatto dal processore: qui non c'è fretta."""

    def __init__(self, superficie, W, H):
        from PyQt6.QtGui import QOpenGLContext
        from PyQt6.QtOpenGL import QOpenGLFramebufferObject
        self.c, self.s = QOpenGLContext(), superficie
        if not self.c.create() or self.c.isOpenGLES() or not self.c.makeCurrent(self.s):
            raise Guasto("OpenGL non disponibile")
        self.p, self.t = palco.Pennello(self.c), QOpenGLFramebufferObject(W, H)
        if not self.t.isValid():
            raise Guasto("OpenGL non disponibile")
        self.W, self.H = W, H

    def disegna(self, s, scelte, colore):
        self.t.bind()
        self.p.f.glViewport(0, 0, self.W, self.H)
        self.p.disegna(s, scelte, colore, self.W, self.H, max(3, self.H / 270))
        self.t.release()
        return self.t.toImage().convertToFormat(QImage.Format.Format_RGB32)

    def chiudi(self):
        self.p.libera()
        self.p = self.t = None
        self.c.doneCurrent()


class _Semplice:
    """Senza OpenGL: dissolvenze, come lo slideshow sui PC senza scheda grafica."""

    def __init__(self, W, H):
        self.W, self.H = W, H

    def disegna(self, s, scelte, colore):
        m = QImage(self.W, self.H, QImage.Format.Format_RGB32)
        m.fill(Qt.GlobalColor.black)
        p = QPainter(m)
        for x, o in ((s.a, 1 if s.b else 1 - s.t), (s.b, s.t)):
            if x and o > 0:
                if x.pronto is None:
                    x.pronto = palco.tela(x, self.W, self.H, scelte)
                p.setOpacity(o)
                p.drawImage(0, 0, x.pronto)
        p.setOpacity(1)
        if s.barra >= 0:
            h = max(3, self.H // 270)
            p.fillRect(0, self.H - h, self.W, h, QColor(255, 255, 255, 50))
            p.fillRect(0, self.H - h, round(self.W * s.barra), h, colore)
        p.end()
        return m

    def chiudi(self):
        pass


def superficie():
    """Va creata sul filo principale. Nulla se OpenGL è spento."""
    if os.environ.get("KENOMA_GL") == "0":
        return None
    from PyQt6.QtGui import QOffscreenSurface
    s = QOffscreenSurface()
    s.create()
    return s if s.isValid() else None


class Filmato:
    """Un'esportazione. `gira` lavora fuori dal filo principale; `fatti` e `totale` si possono leggere da qui."""

    def __init__(self, foto, scelte, titolo, video, colore, file, origine=""):
        self.foto, self.s, self.titolo, self.v, self.colore, self.file, self.origine = list(foto), per_video(scelte), titolo, video, QColor(colore), file, origine
        self.fatti, self.totale, self.finito, self.interrotto, self.errore, self._ferma = 0, 0, False, False, "", threading.Event()
        self.superficie, self.con_scheda = superficie(), False

    def ferma(self):
        self._ferma.set()

    def _sano(self):
        if self._ferma.is_set():
            raise Interrotto

    def avvia(self, fine):
        from PyQt6.QtCore import QThreadPool
        self.coda = QThreadPool()
        self.coda.setMaxThreadCount(1)

        def poi(_, e):
            self.finito, self.interrotto = True, isinstance(e, Interrotto)
            self.errore = "" if not e or self.interrotto else str(e) if isinstance(e, Guasto) else f"Il video non si può scrivere: {e}"
            self.superficie = None
            fine(self)
        self.coda.start(immagini.Lavoro(self.gira, poi))

    def gira(self):
        dir_ = os.path.dirname(self.file)
        try:
            tmp = tempfile.mkdtemp(dir=dir_, prefix=".kenoma-")
        except OSError:
            raise Guasto("Non si può scrivere in questa cartella.") from None
        muto, intero = os.path.join(tmp, "muto.mp4"), os.path.join(tmp, "video.mp4")
        try:
            buone = []
            for x in self.foto:   # quelle illeggibili si scartano prima
                self._sano()
                try:
                    if immagini.misura(x.percorso):
                        buone.append(x)
                except OSError:
                    pass
            if not buone:
                raise Guasto("Nessuna di queste foto si può leggere.")
            secondi = palco.secondi(self.s.musica) if self.s.musica else 0
            fps = 60 if self.v.fluido else 30
            self.totale = max(1, round(durata(len(buone), self.s, secondi) * fps))
            t = self._immagini(buone, secondi, fps, muto)
            fatto = muto
            if secondi:
                self._musica(muto, intero, t)
                fatto = intero
            self._sano()
            os.chmod(fatto, 0o644)
            if os.path.lexists(self.file):
                QFile.moveToTrash(self.file)   # quello di prima resta recuperabile
            try:
                os.replace(fatto, self.file)
            except OSError:
                raise Guasto("Il video non si può salvare con questo nome.") from None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)   # solo la cartella provvisoria creata qui

    def _immagini(self, foto, secondi, fps, file):
        W, H = MISURE[self.v.misura]
        tela = None
        if self.superficie:
            try:
                tela = _Scheda(self.superficie, W, H)
            except Exception:   # qualunque guaio della scheda: si disegna senza
                tela = None
        self.con_scheda = tela is not None
        tela = tela or _Semplice(W, H)
        k = 1.15 if self.s.movimento and self.con_scheda else 1
        carica = lambda x, poi: poi(self._foglio(x, int(W * k), int(H * k)))
        codice = ["-c:v", "libx265", "-crf", "25", "-tag:v", "hvc1", "-x265-params", "log-level=error"] if self.v.leggero else ["-c:v", "libx264", "-crf", "19"]
        comando = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                   *codice, "-preset", "medium", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-map_metadata", "-1", "-movflags", "+faststart", file]
        try:
            with tempfile.TemporaryFile() as detto:
                f = subprocess.Popen(comando, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=detto)
                try:
                    n = self._fotogrammi(foto, secondi, fps, tela, carica, f.stdin)
                    f.stdin.close()
                except BrokenPipeError:
                    n = 0
                except BaseException:
                    f.kill()
                    raise
                finally:
                    try:
                        f.stdin.close()
                    except OSError:
                        pass
                    f.wait()
                if f.returncode or not n:
                    raise Guasto(self._spiega(detto))
        finally:
            tela.chiudi()
        return n / fps

    def _foglio(self, x, w, h):
        self._sano()
        try:
            return palco.prepara(x.percorso, w, h, self.s.riempi)
        except OSError:
            return None

    def _fotogrammi(self, foto, secondi, fps, tela, carica, esce):
        r = regia.Regia(foto, 0, self.s, self.titolo, carica, calmo=not self.con_scheda, secondi_musica=secondi)
        W, H = MISURE[self.v.misura]
        testi, luce, n, prima, dati = ("", ""), 0.0, 0, None, b""
        carattere = QFont("sans-serif")
        while r.fase != "chiusa":
            self._sano()
            if r.cartello:
                testi = r.cartello
            luce = min(1.0, luce + 1 / fps / 0.9) if r.cartello else max(0.0, luce - 1 / fps / 0.9)
            s = r.scena()
            if (s, luce) != prima:   # uguale a quello di prima: si rimanda lo stesso
                i = tela.disegna(s, self.s, self.colore)
                if luce > 0:
                    p = QPainter(i)
                    palco.scrivi_cartello(p, W, H, testi, luce, carattere)
                    p.end()
                b = i.constBits()
                b.setsize(i.sizeInBytes())
                prima, dati = (s, luce), bytes(b)
            esce.write(dati)
            n += 1
            self.fatti = min(n, self.totale)
            r.avanza(1 / fps)
        return n

    def _musica(self, muto, intero, t):
        """I brani, ripetuti fino alla fine, con ingresso e uscita graduali."""
        quanto = [(b, palco.secondi([b])) for b in self.s.musica]
        buoni, v, tot = [q for q in quanto if q[1] > 0.2], [], 0.0
        while tot < t and len(v) < 100:
            b, q = buoni[len(v) % len(buoni)]
            v.append(b)
            tot += q
        solo = len(buoni) == 1   # un brano solo, anche cortissimo, si ripete da sé
        v = v[:1] if solo else v
        ingressi = [x for b in v for x in ((["-stream_loop", "-1"] if solo else []) + ["-i", b])]
        pulito = "".join(f"[{i + 1}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}];" for i in range(len(v)))
        entra, esce = min(2, t / 4), min(self.s.passaggio + (regia.T_FINE if self.s.titolo else 0), t / 3)
        filtro = pulito + "".join(f"[a{i}]" for i in range(len(v))) + f"concat=n={len(v)}:v=0:a=1,atrim=0:{t:.3f},afade=t=in:d={entra:.3f},afade=t=out:st={t - esce:.3f}:d={esce:.3f},volume={self.s.volume ** 2:.4f}[m]"
        comando = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", muto, *ingressi, "-filter_complex", filtro, "-map", "0:v:0", "-map", "[m]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{t:.3f}",
                   "-map_metadata", "-1", "-map_chapters", "-1", "-movflags", "+faststart", intero]
        with tempfile.TemporaryFile() as detto:
            f = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=detto)
            while True:
                try:
                    f.wait(0.2)
                    break
                except subprocess.TimeoutExpired:
                    if self._ferma.is_set():
                        f.kill()
                        f.wait()
                        raise Interrotto from None
            if f.returncode:
                raise Guasto(self._spiega(detto))

    @staticmethod
    def _spiega(detto):
        detto.seek(0)
        s = detto.read().decode("utf-8", "replace").strip()
        if "No space left" in s:
            return "Il disco è pieno."
        return "Questo formato video non è disponibile qui." if "Unknown encoder" in s else "Il video non si può scrivere" + (f": {s.splitlines()[-1][:160]}" if s else ".")
