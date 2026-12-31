"""Lo schermo dello slideshow: disegno con la scheda grafica, oppure senza, e la musica."""
import os
import time

from PyQt6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QTimer, QUrl, QVariantAnimation
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPixmap, QVector2D, QVector4D
from PyQt6.QtWidgets import QLabel, QSlider, QWidget

from . import immagini
from .pezzi import Riquadro, Tasto, riga, scritta
from .regia import Regia

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError:   # manca il pacchetto della musica: tutto il resto funziona
    QMediaPlayer = None

SUONI = ("mp3", "ogg", "oga", "opus", "flac", "wav", "m4a", "aac", "wma")


class Foglio:
    """Una foto pronta: nitida, e minuscola e sfocata per lo sfondo."""

    def __init__(self, nitida, sfocata):
        self.nitida, self.sfocata, self.pronto = nitida, sfocata, None


def _rgba(i):
    """RGBA senza trasparenza: ciò che è trasparente diventa nero."""
    if not i.hasAlphaChannel():
        return i.convertToFormat(QImage.Format.Format_RGBA8888)
    import numpy as np
    i = i.convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
    b = i.constBits()
    b.setsize(i.sizeInBytes())
    a = np.frombuffer(b, np.uint8).copy()
    a[3::4] = 255
    return QImage(a.tobytes(), i.width(), i.height(), i.bytesPerLine(), QImage.Format.Format_RGBA8888).copy()


def prepara(percorso, w, h, riempi):
    """Da chiamare fuori dal filo principale. Nullo se la foto non si legge."""
    from PIL import Image, ImageFilter
    w, h = min(w, 4096), min(h, 4096)
    i, _ = immagini.leggi(percorso, 4096 if riempi else max(w, h))
    if i.isNull():
        return None
    q = i.size().scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding if riempi else Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1))
    if q.width() < i.width():
        i = i.scaled(q, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    n = _rgba(i)
    p = n.scaled(160, 160, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    p = p.scaled(p.size().expandedTo(QSize(8, 8))).convertToFormat(QImage.Format.Format_RGBA8888)
    b = p.constBits()
    b.setsize(p.sizeInBytes())
    s = Image.frombytes("RGBA", (p.width(), p.height()), bytes(b), "raw", "RGBA", p.bytesPerLine()).filter(ImageFilter.GaussianBlur(9)).convert("RGBA")
    return Foglio(n, QImage(s.tobytes(), s.width, s.height, s.width * 4, QImage.Format.Format_RGBA8888).copy())


VERTICE = "void main() { gl_Position = gl_Vertex; }"
COLORA = """
uniform sampler2D a, as_, b, bs;
uniform vec2 scalaA, spostaA, copriA, scalaB, spostaB, copriB, schermo, verso;
uniform vec4 colore;
uniform float ciA, ciB, t, tipo, sfondo, barra, spessore;
float sat(float x) { return clamp(x, 0.0, 1.0); }
vec3 foglio(vec2 p, sampler2D n, sampler2D f, vec2 scala, vec2 sposta, vec2 copri, float ci) {
    if (ci < 0.5) return vec3(0.0);
    vec2 q = (p - sposta) / scala + 0.5, m = 1.0 / (scala * schermo);
    vec2 v = smoothstep(-m, m, q) * smoothstep(-m, m, 1.0 - q);
    vec3 dietro = sfondo > 0.5 ? texture2D(f, p / copri + 0.5).rgb * 0.5 : vec3(0.0);
    return mix(dietro, texture2D(n, q).rgb, v.x * v.y);
}
float caso(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float nuvola(vec2 p) {
    float s = 0.0, k = 0.5;
    for (int i = 0; i < 4; i++) {
        vec2 c = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
        s += k * mix(mix(caso(c), caso(c + vec2(1.0, 0.0)), f.x), mix(caso(c + vec2(0.0, 1.0)), caso(c + vec2(1.0)), f.x), f.y); p *= 2.1; k *= 0.5;
    }
    return sat((s / 0.9375 - 0.15) / 0.7);
}
// Bordo morbido che avanza: vale 0 ovunque a t=0 e 1 ovunque a t=1, per c fra 0 e 1
float fronte(float c, float t, float m) { return 1.0 - smoothstep(-m, m, c - (t * (1.0 + 2.0 * m) - m)); }
vec3 A(vec2 p) { return foglio(p, a, as_, scalaA, spostaA, copriA, ciA); }
vec3 B(vec2 p) { return foglio(p, b, bs, scalaB, spostaB, copriB, ciB); }
const float PI = 3.14159265;
void main() {
    vec2 uv = vec2(gl_FragCoord.x / schermo.x, 1.0 - gl_FragCoord.y / schermo.y), p = uv - 0.5, asp = vec2(schermo.x / schermo.y, 1.0), g = p * asp;
    float onda = sin(PI * t), r = length(g) / length(0.5 * asp);
    vec3 c;
    if (t <= 0.0) c = A(p);
    else if (t >= 1.0) c = B(p);
    else if (tipo < 0.5) c = mix(A(p), B(p), t);
    else if (tipo < 1.5) { float s = dot(p, verso) + 0.5; c = s < 1.0 - t ? A(p + verso * t) : B(p - verso * (1.0 - t)); }
    else if (tipo < 2.5) c = mix(A(p), B(p), fronte(1.0 - (dot(p, verso) + 0.5), t, 0.14));
    else if (tipo < 3.5) c = mix(A(p), B(p), fronte(r, t, 0.05));
    else if (tipo < 4.5) c = mix(A(p * (1.0 - 0.35 * t)), B(p * (1.35 - 0.35 * t)), smoothstep(0.1, 0.9, t));
    else if (tipo < 5.5) { vec2 q = p + (r > 0.0001 ? normalize(g) / asp : vec2(0.0)) * sin(r * 34.0 - t * 14.0) * 0.022 * onda; c = mix(A(q), B(q), smoothstep(0.15, 0.85, t)); }
    else if (tipo < 6.5) c = mix(A(p), B(p), 1.0 - smoothstep(-0.1, 0.1, nuvola(g * 7.0) - (t * 1.2 - 0.1)));
    else if (tipo < 7.5) { float s = dot(p, verso) + 0.5; c = mix(A(p), B(p), fronte(fract(s * 12.0), sat(t * 1.6 - s * 0.6), 0.03)); }
    else if (tipo < 8.5) { float k = 0.07 * onda; vec2 q = k > 0.002 ? (floor(g / k) + 0.5) * k / asp : p; c = mix(A(q), B(q), smoothstep(0.35, 0.65, t)); }
    else if (tipo < 9.5) c = mix(A(p), B(p), fronte(fract(atan(g.x, -g.y) / (2.0 * PI) + 1.0), t, 0.02));
    else if (tipo < 10.5) { c = mix(A(p), B(p), smoothstep(0.25, 0.75, t)); c += vec3(1.0, 0.78, 0.5) * onda * onda * 0.45 * (1.0 - 0.6 * r); }
    else { float w = onda * onda * 2.6 * (1.0 - sat(r)), s = sin(w), k = cos(w); vec2 q = vec2(g.x * k - g.y * s, g.x * s + g.y * k) / asp; c = mix(A(q), B(q), smoothstep(0.2, 0.8, t)); }
    if (barra >= 0.0 && gl_FragCoord.y < spessore) c = uv.x < barra ? colore.rgb : mix(c, vec3(1.0), 0.2);
    gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""


def _programma(padre=None):
    from PyQt6.QtOpenGL import QOpenGLShader, QOpenGLShaderProgram
    p = QOpenGLShaderProgram(padre)
    T = QOpenGLShader.ShaderTypeBit
    if p.addShaderFromSourceCode(T.Vertex, VERTICE) and p.addShaderFromSourceCode(T.Fragment, COLORA) and p.link():
        return p
    raise RuntimeError(p.log())


def _funzioni(contesto):
    from PyQt6.QtOpenGL import QOpenGLVersionFunctionsFactory, QOpenGLVersionProfile
    v = QOpenGLVersionProfile()
    v.setVersion(2, 0)
    return QOpenGLVersionFunctionsFactory.get(v, contesto)


_esito = None


def scheda_grafica():
    """(si può usare, perché no). Si prova una volta sola, senza aprire finestre."""
    global _esito
    if _esito is None:
        try:
            _esito = _prova()
        except Exception as e:   # qualunque guaio della scheda: si disegna senza
            _esito = False, str(e)
    return _esito


def _prova():
    from PyQt6.QtGui import QOffscreenSurface, QOpenGLContext
    from PyQt6 import QtOpenGLWidgets  # noqa: F401
    if os.environ.get("KENOMA_GL") == "0":
        return False, "spenta"
    c, s = QOpenGLContext(), QOffscreenSurface()
    s.create()
    if not c.create() or c.isOpenGLES() or not c.makeCurrent(s):
        return False, "OpenGL non disponibile"
    try:
        f = _funzioni(c)
        if f is None:
            return False, "OpenGL troppo vecchio"
        chi = str(f.glGetString(0x1F01))
        _programma()
        if any(x in chi.lower() for x in ("llvmpipe", "softpipe", "swrast", "software")) and os.environ.get("KENOMA_GL") != "1":
            return False, chi   # la scheda è finta: farebbe tutto il processore, a scatti
        return True, chi
    finally:
        c.doneCurrent()


def _disponi(f, posa, W, H, riempi):
    if f is None:
        return (1, 1), (0, 0), (1, 1)
    w, h = f.nitida.width(), f.nitida.height()
    dentro, fuori = min(W / w, H / h), max(W / w, H / h)
    k = (fuori if riempi else dentro) * posa[0]
    return (w * k / W, h * k / H), posa[1:], (w * fuori * 1.1 / W, h * fuori * 1.1 / H)


def _palco_gl(regia, colore, padre):
    from PyQt6.QtOpenGL import QOpenGLTexture
    from PyQt6.QtOpenGLWidgets import QOpenGLWidget

    class PalcoGL(QOpenGLWidget):
        def __init__(self):
            super().__init__(padre)
            self.regia, self.colore, self.p, self.f, self.usati = regia, QColor(colore), None, None, []
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        def initializeGL(self):
            self.f, self.p = _funzioni(self.context()), _programma(self)
            nomi = "a as_ b bs scalaA spostaA copriA scalaB spostaB copriB schermo verso colore ciA ciB t tipo sfondo barra spessore".split()
            self.dove = {n: self.p.uniformLocation(n) for n in nomi}

        def carica(self, x):
            v = []
            for i in (x.nitida, x.sfocata):
                q = QOpenGLTexture(i, QOpenGLTexture.MipMapGeneration.DontGenerateMipMaps)
                q.setMinMagFilters(QOpenGLTexture.Filter.Linear, QOpenGLTexture.Filter.Linear)
                q.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
                v.append(q)
            x.pronto = v

        def libera(self, tieni=()):
            for x in self.usati:
                if x not in tieni and x.pronto:
                    for q in x.pronto:
                        q.destroy()
                    x.pronto = None
            self.usati = list(tieni)

        def paintGL(self):
            s, k = self.regia.scena(), self.devicePixelRatioF()
            W, H = max(1, self.width() * k), max(1, self.height() * k)
            fogli = [x for x in (s.a, s.b) if x is not None]
            self.libera(fogli)
            for x in fogli:
                if x.pronto is None:
                    self.carica(x)
            p, d = self.p, self.dove
            p.bind()
            for lettera, x, posa, u in (("A", s.a, s.posa_a, 0), ("B", s.b, s.posa_b, 2)):
                scala, sposta, copri = _disponi(x, posa, W, H, self.regia.scelte.riempi)
                for n, v in (("scala", scala), ("sposta", sposta), ("copri", copri)):
                    p.setUniformValue(d[n + lettera], QVector2D(*map(float, v)))
                p.setUniformValue(d["ci" + lettera], 1.0 if x else 0.0)
                if x:
                    x.pronto[0].bind(u)
                    x.pronto[1].bind(u + 1)
            for u, n in enumerate(("a", "as_", "b", "bs")):
                p.setUniformValue(d[n], u)
            p.setUniformValue(d["schermo"], QVector2D(W, H))
            p.setUniformValue(d["verso"], QVector2D(*map(float, s.verso)))
            p.setUniformValue(d["colore"], QVector4D(self.colore.redF(), self.colore.greenF(), self.colore.blueF(), 1))
            for n, v in (("t", s.t), ("tipo", s.tipo), ("sfondo", 1 if self.regia.scelte.sfondo else 0), ("barra", s.barra), ("spessore", 4 * k)):
                p.setUniformValue(d[n], float(v))
            f = self.f
            f.glDisable(0x0B71)   # profondità
            f.glDisable(0x0BE2)   # trasparenze
            f.glBegin(0x0004)
            for x, y in ((-1, -1), (3, -1), (-1, 3)):
                f.glVertex2f(float(x), float(y))
            f.glEnd()
            p.release()

        def chiudi(self):
            if self.isValid():
                self.makeCurrent()
                self.libera()
                self.doneCurrent()
    return PalcoGL()


class PalcoSemplice(QWidget):
    """Senza scheda grafica: dissolvenze pulite, senza movimento, così resta fluido anche su un PC vecchio."""

    def __init__(self, regia, colore, padre):
        super().__init__(padre)
        self.regia, self.colore = regia, QColor(colore)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    def tela(self, x):
        k = self.devicePixelRatioF()
        W, H = max(1, round(self.width() * k)), max(1, round(self.height() * k))
        if x.pronto is None or (x.pronto.width(), x.pronto.height()) != (W, H):
            m = QPixmap(W, H)
            m.fill(Qt.GlobalColor.black)
            p = QPainter(m)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            scala, _, copri = _disponi(x, (1, 0, 0), W, H, self.regia.scelte.riempi)
            dove = lambda s: QRectF(W / 2 - s[0] * W / 2, H / 2 - s[1] * H / 2, s[0] * W, s[1] * H)
            if self.regia.scelte.sfondo:
                p.setOpacity(0.5)
                p.drawImage(dove(copri), x.sfocata)
                p.setOpacity(1)
            p.drawImage(dove(scala), x.nitida)
            p.end()
            x.pronto = m
        return x.pronto

    def paintEvent(self, e):
        s, p = self.regia.scena(), QPainter(self)
        p.fillRect(self.rect(), QColor("black"))
        r = QRectF(self.rect())
        for x, o in ((s.a, 1 if s.b else 1 - s.t), (s.b, s.t)):
            if x and o > 0:
                p.setOpacity(o)
                m = self.tela(x)
                p.drawPixmap(r, m, QRectF(m.rect()))
        p.setOpacity(1)
        if s.barra >= 0:
            p.fillRect(QRectF(0, r.height() - 4, r.width(), 4), QColor(255, 255, 255, 50))
            p.fillRect(QRectF(0, r.height() - 4, r.width() * s.barra, 4), self.colore)

    def chiudi(self):
        pass


class Cartello(QWidget):
    """Il titolo e la chiusura, che entrano ed escono piano."""

    def __init__(self, padre):
        super().__init__(padre)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.testi, self.luce = ("", ""), 0.0

    def avanza(self, c, dt):
        if c:
            self.testi = c
        prima, self.luce = self.luce, min(1.0, self.luce + dt / 0.9) if c else max(0.0, self.luce - dt / 0.9)
        if prima != self.luce:
            self.setVisible(self.luce > 0)
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        largo = self.width() - 120
        for s, k, y, o in ((self.testi[0], 0.085, 0.47, 1), (self.testi[1], 0.026, 0.57, 0.8)):
            f = QFont(self.font())
            f.setBold(k > 0.05)
            f.setPixelSize(max(14, int(self.height() * k)))
            p.setFont(f)
            while p.fontMetrics().horizontalAdvance(s) > largo and f.pixelSize() > 16:
                f.setPixelSize(int(f.pixelSize() * 0.9))
                p.setFont(f)
            s = p.fontMetrics().elidedText(s, Qt.TextElideMode.ElideRight, largo)
            x = (self.width() - p.fontMetrics().horizontalAdvance(s)) / 2
            for d, c in ((2, "black"), (0, "white")):
                p.setPen(QColor(c))
                p.setOpacity(self.luce * (o if c == "white" else 0.6))
                p.drawText(QPointF(x + d, self.height() * y + d), s)


class Musica(QObject):
    """Suona i brani uno dopo l'altro, con ingresso e uscita graduali."""

    def __init__(self, brani, volume, padre=None):
        super().__init__(padre)
        self.brani, self.i, self.falliti, self.chiusa, self.attiva, self.volume = brani, 0, 0, False, False, volume
        self.livello, self.partito, self.contato = 0.0, False, -1
        self.uscita, self.p = QAudioOutput(self), QMediaPlayer(self)
        self.p.setAudioOutput(self.uscita)
        self.uscita.setVolume(0)
        self.sfuma = QVariantAnimation(self)
        self.sfuma.valueChanged.connect(self._livello)
        self.p.mediaStatusChanged.connect(self._stato)
        self.p.errorOccurred.connect(lambda *_: self._salta())

    def _livello(self, x):
        self.livello = float(x)
        self.uscita.setVolume(self.livello * self.volume ** 2)   # l'orecchio non sente in modo lineare

    def _verso(self, x, secondi, poi=None):
        self.sfuma.stop()
        self.sfuma.setDuration(int(secondi * 1000))
        self.sfuma.setStartValue(self.livello)
        self.sfuma.setEndValue(float(x))
        self.sfuma.start()

    def cambia_volume(self, v):
        self.volume = v
        self._livello(self.livello)

    def avvia(self):
        if self.chiusa or not self.brani:
            return
        self.attiva = True
        if not self.partito:
            self.partito = True
            self._apri()
        else:
            self.p.play()
        self._verso(1, 2 if self.livello == 0 else 0.4)

    def _apri(self):
        if not self.chiusa and self.falliti < len(self.brani):
            self.p.setSource(QUrl.fromLocalFile(self.brani[self.i % len(self.brani)]))
            if self.attiva:
                self.p.play()

    def _avanti(self):
        self.i += 1
        QTimer.singleShot(0, self._apri)   # mai cambiare brano dentro un avviso del lettore

    def _stato(self, s):
        if s == QMediaPlayer.MediaStatus.EndOfMedia:
            self.falliti = 0
            self._avanti()
        elif s == QMediaPlayer.MediaStatus.InvalidMedia:
            self._salta()

    def _salta(self):
        if self.contato != self.i:   # lo stesso guaio può essere segnalato due volte
            self.contato = self.i
            self.falliti += 1
            self._avanti()

    def pausa(self):
        self.attiva = False
        self.p.pause()

    def chiudi(self, secondi):
        if self.chiusa:
            return
        self.chiusa = True
        self._verso(0, secondi)
        QTimer.singleShot(int(secondi * 1000) + 60, self._fine)

    def _fine(self):
        self.p.stop()
        self.deleteLater()


class Durate(QObject):
    """Misura quanto durano i brani, uno alla volta."""
    note = {}

    def __init__(self, brani, poi, padre=None):
        super().__init__(padre)
        self.v, self.poi, self.tot, self.p = list(brani), poi, 0.0, None
        self.tempo = QTimer(self, singleShot=True, interval=4000, timeout=lambda: self._ecco(self.ora, 0))
        self.ora = None
        QTimer.singleShot(0, self._prossimo)

    @staticmethod
    def _chiave(b):
        try:
            return b, os.stat(b).st_mtime
        except OSError:
            return b, 0

    def _prossimo(self):
        while self.v:
            k = self._chiave(self.v.pop(0))
            if k not in self.note:
                self.ora = k
                self.tempo.start()
                return self._apri(k)
            self.tot += self.note[k]
        self.poi(self.tot)
        self.deleteLater()

    def _apri(self, k):
        # Un lettore nuovo per ogni brano: con le versioni vecchie di Qt il secondo brano nello stesso lettore non dice la durata.
        p, S = QMediaPlayer(self), QMediaPlayer.MediaStatus
        u = QAudioOutput(p)
        u.setVolume(0)
        p.setAudioOutput(u)   # serve un'uscita, altrimenti il brano non si apre
        p.durationChanged.connect(lambda d: self._ecco(k, d) if d > 0 else None)
        p.mediaStatusChanged.connect(lambda s: self._ecco(k, p.duration()) if s in (S.LoadedMedia, S.BufferedMedia) and p.duration() > 0 else self._ecco(k, 0) if s == S.InvalidMedia else None)
        p.errorOccurred.connect(lambda *_: self._ecco(k, 0))
        self.p = p
        p.setSource(QUrl.fromLocalFile(k[0]))

    def _ecco(self, k, ms):
        if self.ora is None or k != self.ora:
            return
        self.p.deleteLater()
        if ms:
            self.note[k] = ms / 1000
        self.tot += ms / 1000
        self.ora = None
        self.tempo.stop()
        QTimer.singleShot(0, self._prossimo)


class Sveglio:
    """Chiede al sistema di non spegnere lo schermo. Usa un collegamento suo: chiudendolo, la richiesta finisce da sola."""

    def __init__(self):
        self.nome = "kenoma-slideshow"
        try:
            from PyQt6.QtDBus import QDBusConnection, QDBusMessage
            self.D = QDBusConnection
            c = QDBusConnection.connectToBus(QDBusConnection.BusType.SessionBus, self.nome)
            for servizio, posto in (("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver"), ("org.freedesktop.PowerManagement.Inhibit", "/org/freedesktop/PowerManagement/Inhibit")):
                m = QDBusMessage.createMethodCall(servizio, posto, servizio, "Inhibit")
                m.setArguments(["Kenoma Viewer", "Slideshow"])
                c.send(m)
        except Exception:
            self.D = None

    def basta(self):
        if self.D:
            self.D.disconnectFromBus(self.nome)
            self.D = None


class Proiettore(QWidget):
    """La finestra dello slideshow."""

    def __init__(self, f, foto, inizio, scelte, titolo, secondi_musica=0, schermo=None, poi=None):
        super().__init__(None, Qt.WindowType.Window)
        self.f, self.tema, self.poi, self.scelte = f, f.tema, poi, scelte
        self.setWindowTitle("Slideshow — Kenoma Viewer")
        self.setWindowIcon(f.windowIcon())
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        schermo = schermo or f.screen()
        g, k = schermo.geometry(), schermo.devicePixelRatio()
        gl = scheda_grafica()[0]
        q = 1.15 if scelte.movimento and gl else 1
        W, H = int(g.width() * k * q), int(g.height() * k * q)
        brani = [b for b in scelte.musica if os.path.isfile(b)]
        self.musica = Musica(brani, scelte.volume, f) if brani and QMediaPlayer else None
        self.regia = Regia(foto, inizio, scelte, titolo, lambda x, poi: immagini.fuori(lambda: prepara(x.percorso, W, H, scelte.riempi), lambda r, e: poi(r)), calmo=not gl, secondi_musica=secondi_musica, musica=self.musica)
        self.regia.finita = self.close
        self.palco = _palco_gl(self.regia, self.tema.acc, self) if gl else PalcoSemplice(self.regia, self.tema.acc, self)
        self.cartello = Cartello(self)
        self.barra = Riquadro(self, self, pieno=True)
        self.t_pausa = Tasto("pausa", None, "Pausa o riprendi (Spazio)", self.pausa)
        self.quante = scritta("", "dim")
        v = [Tasto("sinistra", None, "Precedente (←)", lambda: self.regia.passo(-1)), self.t_pausa, Tasto("destra", None, "Successiva (→)", lambda: self.regia.passo(1)), self.quante]
        if self.musica:
            n = QLabel()
            self.volume = QSlider(Qt.Orientation.Horizontal, minimum=0, maximum=100, value=round(scelte.volume * 100), accessibleName="Volume", toolTip="Volume (↑ ↓)")
            self.volume.setFixedWidth(100)
            self.volume.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.volume.valueChanged.connect(self.cambia_volume)
            from .pezzi import icona
            n.setPixmap(icona("musica", self.tema.dim).pixmap(20, 20))
            v += [n, self.volume]
        x = riga(*v, Tasto("chiudi", "Esci", "Torna alle miniature (Esc)", self.close), stacco=4)
        x.setContentsMargins(10, 8, 10, 8)
        self.barra.setLayout(x)
        from .pezzi import stile
        self.setStyleSheet(stile(self.tema))
        for t in self.barra.findChildren(Tasto):
            t.colora(self.tema)
        self.riposo = QTimer(self, singleShot=True, timeout=self.nascondi, interval=2400)
        self.prima, self.ultima, self.chiuso = time.monotonic(), None, False
        self.ritmo = QTimer(self, interval=16 if gl else 33, timeout=self.quadro)
        self.ritmo.setTimerType(Qt.TimerType.PreciseTimer)
        self.setGeometry(g)

    def vetro_grande(self):
        return None

    def parti(self):
        self.showFullScreen()
        self.activateWindow()
        self.setFocus()
        self.sveglio = Sveglio()
        if self.musica:
            self.musica.avvia()
        self.prima = time.monotonic()
        self.ritmo.start()
        self.svegliati()

    def quadro(self):
        ora = time.monotonic()
        dt, self.prima = min(0.1, ora - self.prima), ora
        self.regia.avanza(dt)
        if self.regia.fase == "chiusa":
            return
        self.cartello.avanza(self.regia.cartello, dt)
        s = self.regia.scena()
        if s != self.ultima:   # se non cambia niente non si ridisegna
            self.ultima = s
            self.palco.update()
        n = f"{self.regia.pos + 1} di {len(self.regia.foto)}"
        if n != self.quante.text():
            self.quante.setText(n)
            self.posa()

    def posa(self):
        self.barra.adjustSize()
        self.barra.move((self.width() - self.barra.width()) // 2, self.height() - self.barra.height() - 26)

    def resizeEvent(self, e):
        self.palco.setGeometry(self.rect())
        self.cartello.setGeometry(self.rect())
        self.posa()

    def pausa(self):
        self.regia.pausa()
        self.t_pausa.segno = "riprendi" if self.regia.ferma else "pausa"
        self.t_pausa.colora(self.tema)
        self.svegliati()

    def cambia_volume(self, n):
        self.f.spettacolo.volume = n / 100
        self.f.scrive.start()
        self.musica.cambia_volume(n / 100)

    def nascondi(self):
        if self.regia.ferma or self.barra.underMouse():
            return self.riposo.start()
        self.barra.hide()
        self.setCursor(Qt.CursorShape.BlankCursor)

    def svegliati(self):
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.barra.show()
        self.barra.raise_()
        self.riposo.start()

    def mouseMoveEvent(self, e):
        self.svegliati()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.pausa()

    def keyPressEvent(self, e):
        k, K = e.key(), Qt.Key
        if k == K.Key_Q and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.close()
            self.f.close()
        elif k in (K.Key_Escape, K.Key_Return, K.Key_Enter, K.Key_F11):
            self.close()
        elif k in (K.Key_Space, K.Key_P):
            self.pausa()
        elif k in (K.Key_Right, K.Key_PageDown):
            self.regia.passo(1)
        elif k in (K.Key_Left, K.Key_PageUp, K.Key_Backspace):
            self.regia.passo(-1)
        elif k in (K.Key_Up, K.Key_Down) and self.musica:
            self.volume.setValue(self.volume.value() + (5 if k == K.Key_Up else -5))
            self.svegliati()

    def closeEvent(self, e):
        e.accept()
        if self.chiuso:
            return
        self.chiuso = True
        self.ritmo.stop()
        self.riposo.stop()
        self.palco.chiudi()
        r = self.regia
        vista = r.foto[r.pos] if r.foto else None
        r.finita = None
        r.chiudi()
        self.sveglio.basta()
        if self.poi:
            self.poi(vista)
        self.deleteLater()
