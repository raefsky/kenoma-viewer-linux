# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Trova le foto uguali o quasi. Non cancella niente: segna, e chi usa il programma decide."""
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

from . import categorie, foto as file, immagini

LATO, MASSIMO = 24, 20_000
LIVELLI = {
    "Identiche": ("Lo stesso file, copiato più volte. Il nome può essere diverso.", None),
    "Quasi uguali": ("Anche la stessa foto con altra grandezza, altro tipo di file o un piccolo ritocco.", (0.035, 0.98)),
    "Simili": ("Anche foto diverse ma molto vicine, come due scatti di seguito: guardale bene.", (0.10, 0.90)),
}
RAW = {"3fr", "arw", "cr2", "cr3", "crw", "dcr", "dng", "erf", "fff", "iiq", "k25", "kdc", "mdc", "mef", "mos", "mrw", "nef", "nrw", "orf", "pef", "raf", "raw", "rw2", "rwl", "sr2", "srf", "srw", "x3f"}


@dataclass(eq=False)
class Voce:
    foto: object
    misura: tuple = (0, 0)
    voto: int = 0
    categorie: int = 0
    firma: str = ""
    colori: object = None
    grigi: object = None
    media: float = 0
    contrasto: float = 0
    blocchi: object = None

    @property
    def id(self):
        return self.foto.percorso

    @property
    def forma(self):
        return self.misura[0] / self.misura[1]

    def coppia(self, x):
        """RAW e JPG dello stesso scatto stanno insieme apposta: non sono doppioni."""
        (a, i), (b, j) = os.path.splitext(self.id.lower()), os.path.splitext(x.id.lower())
        return a == b and (i[1:] in RAW) != (j[1:] in RAW)

    def ordine(self):
        """Prima la più adatta a restare: grande, con più stelle e categorie, la più vecchia, la più pesante."""
        f = self.foto
        return -self.misura[0] * self.misura[1], -self.voto, -self.categorie, f.data, -f.peso, len(f.nome), f.percorso


def ritratto(v, i, m):
    """Mette in `v` un'immagine minuscola di `i`, per confrontarla senza rileggere il file."""
    i = i.scaled(LATO, LATO, immagini.Qt.AspectRatioMode.IgnoreAspectRatio, immagini.Qt.TransformationMode.SmoothTransformation).convertToFormat(immagini.QImage.Format.Format_RGBA8888_Premultiplied)
    b = i.constBits()
    b.setsize(i.sizeInBytes())
    a = np.frombuffer(b, np.uint8).reshape(LATO, i.bytesPerLine())[:, :LATO * 4].reshape(LATO, LATO, 4).astype(np.uint16)
    c = np.minimum(255, a[..., :3] + (255 - a[..., 3:])).astype(np.uint8)   # il trasparente diventa bianco
    g = c.astype(np.float32).mean(2) / 255
    v.misura, v.colori, v.media = (m.width(), m.height()), c.ravel(), float(g.mean())
    v.blocchi = g.reshape(4, 6, 4, 6).mean((1, 3)).ravel()
    v.grigi = (g - v.media).ravel()
    v.contrasto = float(v.grigi @ v.grigi)


def firma(p):
    h = hashlib.sha256()
    try:
        with open(p, "rb") as f:
            while d := f.read(1 << 20):
                h.update(d)
    except OSError:
        return ""
    return h.hexdigest()


def una(p):
    """La foto com'è adesso sul disco, o nulla."""
    try:
        s = os.stat(p, follow_symlinks=False)
        return file.Foto(p, os.path.basename(p), s.st_size, s.st_mtime) if os.path.isfile(p) and not os.path.islink(p) else None
    except OSError:
        return None


def sfoglia(radice, est, ferma, salta=lambda c: False):
    v = []
    for c, d, n in os.walk(radice):
        d[:] = sorted(x for x in d if not x.startswith(".") and not salta(os.path.join(c, x)))
        for x in n:
            if not x.startswith(".") and os.path.splitext(x)[1][1:].lower() in est and (f := una(os.path.join(c, x))):
                v.append(f)
        if ferma() or len(v) > MASSIMO:
            break
    return v


def gruppi(voci, livello, ferma=lambda: False):
    v, r, firme = sorted(voci, key=Voce.ordine), [], {}
    for i, x in enumerate(v):
        if x.firma:
            firme.setdefault(x.firma, []).append(i)
    if LIVELLI[livello][1] is None:
        r = [[v[i] for i in g] for g in firme.values() if len(g) > 1]
    else:
        d, s = LIVELLI[livello][1]
        luce = np.array(sorted((i for i, x in enumerate(v) if x.colori is not None), key=lambda i: v[i].media), int)
        w, posto, liberi = [v[i] for i in luce], {int(i): k for k, i in enumerate(luce)}, np.ones(len(luce), bool)
        if w:
            medie, contrasti, forme = (np.array([getattr(x, k) for x in w]) for k in ("media", "contrasto", "forma"))
            blocchi, colori, grigi = (np.stack([getattr(x, k) for x in w]) for k in ("blocchi", "colori", "grigi"))
        preso = [False] * len(v)

        def prendi(j):
            preso[j] = True
            if j in posto:
                liberi[posto[j]] = False
        # Ogni foto si confronta con la capofila del gruppo, non con la vicina: così non si formano catene di foto diverse.
        for i, a in enumerate(v):
            if preso[i]:
                continue
            if ferma():
                return []
            prendi(i)
            g = [i]
            for j in firme.get(a.firma, ()) if a.firma else ():
                if not preso[j]:
                    prendi(j)
                    g.append(j)
            if a.colori is not None:
                lo, hi = np.searchsorted(medie, a.media - d), np.searchsorted(medie, a.media + d, "right")
                k = np.arange(lo, hi)[liberi[lo:hi] & (np.abs(forme[lo:hi] / a.forma - 1) < 0.03) & (np.abs(blocchi[lo:hi] - a.blocchi).mean(1) <= d)]
                if len(k):
                    diff = np.abs(colori[k].astype(np.int16) - a.colori).mean(1) / 255
                    k, diff = k[diff <= d], diff[diff <= d]
                    c = np.sqrt(contrasti[k] * a.contrasto)
                    disegno = np.where(c > 0.02, grigi[k] @ a.grigi / np.maximum(c, 1e-9), diff < 0.008)   # su una tinta unita il disegno non dice niente
                    for j in sorted(int(x) for x in luce[k[disegno >= s]]):
                        if not any(v[q].coppia(v[j]) for q in g):
                            prendi(j)
                            g.append(j)
            if len(g) > 1:
                r.append([v[j] for j in sorted(g)])
    return sorted(r, key=lambda g: file.chiave_nome(g[0].id))


class Ricerca:
    def __init__(self):
        self.fatti = self.totale = self.saltate = 0
        self.voci, self.gruppi, self.segnate, self.problema, self.chiusa = [], [], set(), "", False

    def leggi(self, foto, radice, est, salta=lambda c: False):
        """Da chiamare fuori dal filo principale; `fatti` e `totale` dicono a che punto è."""
        v = sfoglia(radice, est, lambda: self.chiusa, salta) if radice else [f for x in foto if (f := una(x.percorso))]
        if len(v) > MASSIMO:
            self.problema = "Sono troppe foto in una volta. Scegli una cartella più piccola."
            return
        self.totale, pesi = len(v), {}
        for x in v:
            pesi[x.peso] = pesi.get(x.peso, 0) + 1

        def guarda(x):
            if self.chiusa:
                return None
            r = Voce(x, voto=file.leggi_voto(x.percorso), categorie=len(categorie.leggi(x.percorso)))
            if pesi[x.peso] > 1:   # il contenuto si confronta soltanto fra file con lo stesso peso
                r.firma = firma(x.percorso)
            i, m = immagini.leggi(x.percorso, 96)
            if not i.isNull():
                ritratto(r, i, m)
            self.fatti += 1
            return r if r.firma or r.colori is not None else None
        with ThreadPoolExecutor(4) as e:
            self.voci = [x for x in e.map(guarda, v) if x]
        self.saltate = len(v) - len(self.voci)

    def segna(self, p):
        """Falso se è l'ultima rimasta del gruppo: una deve restare sempre."""
        if p in self.segnate:
            self.segnate.discard(p)
            return True
        g = next((g for g in self.gruppi if any(x.id == p for x in g)), None)
        if g is None or all(x.id == p or x.id in self.segnate for x in g):
            return False
        self.segnate.add(p)
        return True

    def segna_altre(self, g):
        self.segnate.discard(g[0].id)
        self.segnate |= {x.id for x in g[1:]}

    def identiche(self):
        for g in self.gruppi:
            f = {}
            for x in g:
                if x.firma:
                    f.setdefault(x.firma, []).append(x)
            yield from (q for q in f.values() if len(q) > 1)

    def segna_identiche(self):
        for q in self.identiche():
            self.segna_altre(q)

    @property
    def peso(self):
        return sum(x.foto.peso for g in self.gruppi for x in g if x.id in self.segnate)

    def sicure(self):
        """Le foto segnate che si possono togliere davvero: rimaste com'erano, e con almeno un'altra del gruppo ancora al suo posto."""
        si, no = [], 0
        for g in self.gruppi:
            s = [x for x in g if x.id in self.segnate]
            if s and not any(x.id not in self.segnate and una(x.id) == x.foto for x in g):
                no += len(s)
                continue
            for x in s:
                if una(x.id) == x.foto:
                    si.append(x.foto)
                else:
                    no += 1
        return si, no

    def aggiorna(self):
        self.voci = [x for x in self.voci if una(x.id) == x.foto]
        ci = {x.id for x in self.voci}
        self.segnate &= ci
        self.gruppi = [w for g in self.gruppi if len(w := [x for x in g if x.id in ci]) > 1]
