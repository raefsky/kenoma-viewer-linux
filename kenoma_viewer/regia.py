# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decide che cosa si vede in ogni istante dello slideshow. Il tempo arriva da fuori, così si può provare senza schermo."""
import math
import random
from dataclasses import asdict, dataclass, field, fields

VARIE = "Varie, a caso"
TRANSIZIONI = ("Dissolvenza", "Scorrimento", "Tendina", "Iride", "Zoom", "Acqua", "Polvere", "Veneziana", "Mosaico", "Orologio", "Luce", "Vortice")
LIMITI = {"durata": (2, 30), "passaggio": (0.4, 4), "volume": (0, 1)}


@dataclass
class Spettacolo:
    durata: float = 5.0
    transizione: str = VARIE
    passaggio: float = 1.4
    movimento: bool = True
    sfondo: bool = True
    riempi: bool = False
    casuale: bool = False
    titolo: bool = True
    barra: bool = True
    giro: bool = False
    musica: list = field(default_factory=list)
    volume: float = 0.7
    quanto_musica: bool = False

    @classmethod
    def da(cls, d):
        s = cls()
        for f in fields(cls) if isinstance(d, dict) else ():
            v, n = d.get(f.name), getattr(s, f.name)
            if f.name in LIMITI and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                setattr(s, f.name, min(LIMITI[f.name][1], max(LIMITI[f.name][0], float(v))))
            elif isinstance(n, bool) and isinstance(v, bool):
                setattr(s, f.name, v)
        if isinstance(d, dict):
            if d.get("transizione") in TRANSIZIONI:
                s.transizione = d["transizione"]
            if isinstance(d.get("musica"), list):
                s.musica = [x for x in d["musica"] if isinstance(x, str)]
        return s

    def dizionario(self):
        return asdict(self)


@dataclass
class Scena:
    a: object = None
    posa_a: tuple = (1, 0, 0)
    b: object = None
    posa_b: tuple = (1, 0, 0)
    t: float = 0
    tipo: int = 0
    verso: tuple = (1, 0)
    barra: float = -1


T_TITOLO = T_FINE = 3.0


class Regia:
    def __init__(self, foto, inizio, scelte, titolo, carica, calmo=False, secondi_musica=0, musica=None):
        """`carica(foto, poi)` prepara una foto e la consegna a `poi`, che riceve nulla se non si legge."""
        self.foto, self.pos = list(foto), inizio
        if scelte.casuale:
            random.shuffle(self.foto)
            self.pos = 0
        self.scelte, self.titolo, self.carica, self.calmo, self.musica = scelte, titolo, carica, calmo, musica
        self.passaggio = scelte.passaggio
        n = len(self.foto) if scelte.giro else max(1, len(self.foto) - self.pos)
        self.durata = self.tempo(scelte, n, secondi_musica)
        self.fase, self.ferma, self.orologio = "titolo", False, 0.0
        self.cartello = (titolo, "1 immagine" if len(self.foto) == 1 else f"{len(self.foto)} immagini") if scelte.titolo else None
        if not scelte.titolo:
            self.orologio = T_TITOLO
        self.attuale = self.prossimo = None
        self.pos_attuale, self.eta_a, self.eta_b, self.trans, self.tipo, self.verso = self.pos, 0.0, 0.0, None, 0, (1, 0)
        self.richiesta, self.pronte, self.in_corso, self.falliti = (self.pos, 1), {}, set(), set()
        self.finita = None
        self.precarica()

    @staticmethod
    def tempo(s, n, secondi_musica):
        q = s.durata
        if s.quanto_musica and secondi_musica > 0:
            q = min(120, max(1.5, (secondi_musica - 1 - (T_TITOLO if s.titolo else 0)) / max(1, n)))
        return max(q, s.passaggio + 0.3)

    def precarica(self):
        n = len(self.foto)
        if not n:
            return
        r = self.richiesta[0] if self.richiesta else self.pos
        ordine = list(dict.fromkeys([r, self.pos, (self.pos + 1) % n, (self.pos - 1) % n]))
        self.pronte = {k: v for k, v in self.pronte.items() if k in ordine}
        for i in ordine:
            if i not in self.pronte and i not in self.in_corso and i not in self.falliti:
                self.in_corso.add(i)
                self.carica(self.foto[i], lambda f, i=i: self._arriva(i, f))

    def _arriva(self, i, f):
        self.in_corso.discard(i)
        if self.fase == "chiusa":
            return
        if f is None:
            self.falliti.add(i)
        else:
            self.pronte[i] = f

    def _posa_nuova(self):
        self.attuale, self.prossimo, self.eta_a, self.pos_attuale, self.trans = self.prossimo, None, self.eta_b, self.pos, None

    def avanza(self, dt):
        if self.fase == "chiusa":
            return
        if self.trans is not None:
            self.trans += dt
            self.eta_b += dt
        if not self.ferma or self.trans is not None:
            self.eta_a += dt
        if self.trans is not None and self.trans >= self.passaggio and self.fase == "foto":
            self._posa_nuova()
        if self.fase == "titolo":
            if not self.ferma:
                self.orologio += dt
            if self.orologio >= T_TITOLO and self._servi():
                self.cartello, self.fase = None, "foto"
        elif self.fase == "foto":
            if self.trans is None:
                if self.richiesta is None and not self.ferma and self.eta_a >= self.durata:
                    self._chiedi(1)
                if self.fase == "foto" and self.richiesta is not None:
                    self._servi()
        elif self.fase == "fine":
            self.orologio += dt
            if self.orologio >= self.passaggio + (T_FINE if self.scelte.titolo else 0):
                self.chiudi()

    def _servi(self):
        """Se la foto richiesta è pronta comincia il passaggio; quelle illeggibili vengono saltate."""
        if self.richiesta is None:
            return False
        n, d = self.richiesta
        if len(self.falliti) >= len(self.foto):
            self._finisci()
            return False
        if n in self.falliti:
            self.richiesta = None
            self._chiedi(d, n)
            return False
        f = self.pronte.get(n)
        if f is None:
            self.precarica()
            return False
        if self.attuale is None or self.calmo:
            self.tipo = 0
        elif self.scelte.transizione == VARIE:
            self.tipo = random.choice([k for k in range(len(TRANSIZIONI)) if k != self.tipo])
        else:
            self.tipo = TRANSIZIONI.index(self.scelte.transizione)
        x, y = random.choice([(1, 0), (1, 0), (0, 1)])
        self.verso = (x * d, y * d)
        self.prossimo, self.eta_b, self.trans, self.pos, self.richiesta = f, 0.0, 0.0, n, None
        self.precarica()
        return True

    def _chiedi(self, d, da=None):
        n = (self.pos if da is None else da) + d
        if n >= len(self.foto) and not self.scelte.giro:
            return self._finisci()
        self.richiesta = (n % len(self.foto), d)
        self.precarica()

    def _finisci(self):
        if self.fase not in ("foto", "titolo"):
            return
        if self.trans is not None:
            self._posa_nuova()
        self.fase, self.orologio, self.richiesta, self.ferma = "fine", 0.0, None, False
        self.prossimo, self.trans, self.tipo = None, 0.0, 0
        self.cartello = ("Fine", self.titolo) if self.scelte.titolo else None
        if self.musica:
            self.musica.chiudi(self.passaggio + (T_FINE if self.scelte.titolo else 0))

    # Comandi

    def passo(self, d):
        if self.fase == "titolo":
            self.orologio = T_TITOLO
        elif self.fase == "foto":
            if self.trans is not None:
                self._posa_nuova()
            self._chiedi(d, self.richiesta[0] if self.richiesta else None)

    def pausa(self):
        if self.fase in ("foto", "titolo"):
            self.ferma = not self.ferma
            if self.musica:
                self.musica.pausa() if self.ferma else self.musica.avvia()

    def chiudi(self):
        if self.fase == "chiusa":
            return
        if self.musica and self.fase != "fine":
            self.musica.chiudi(0.4)
        self.fase, self.pronte, self.attuale, self.prossimo = "chiusa", {}, None, None
        if self.finita:
            self.finita()

    # Che cosa disegnare

    def _posa(self, i, eta):
        if not self.scelte.movimento or self.calmo:
            return 1, 0, 0
        # Ogni foto ha un suo percorso, sempre uguale: avvicina o allontana, scivolando piano.
        k = min(1, eta / (self.durata + self.passaggio))
        e, a = k if i % 2 == 0 else 1 - k, i * 2.4
        return 1 + 0.13 * e, math.cos(a) * 0.022 * e, math.sin(a) * 0.022 * e

    def scena(self):
        x = min(1, (self.trans or 0) / self.passaggio)
        s = Scena(self.attuale, self._posa(self.pos_attuale, self.eta_a), self.prossimo, self._posa(self.pos, self.eta_b), x * x * (3 - 2 * x), self.tipo, self.verso)
        if self.scelte.barra and self.fase == "foto":
            s.barra = (self.pos + min(1, (self.eta_b if self.trans is not None else self.eta_a) / self.durata)) / len(self.foto)
        return s
