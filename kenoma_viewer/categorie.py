# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Le categorie: ogni foto tiene i suoi nomi nell'attributo usato anche da Dolphin e Gwenview, così la seguono se cambia nome o cartella.
Un piccolo elenco, leggibile solo da chi usa il programma, ricorda dove si trovano per mostrarle tutte insieme."""
import errno
import json
import os
import tempfile
import uuid

from . import sorgente

ATTRIBUTO = "user.xdg.tags"
SCHEMA = "kenoma-categoria://"
COLORI = (("Rosso", "#e5534b"), ("Arancio", "#f0883e"), ("Giallo", "#e3b341"), ("Verde", "#57ab5a"), ("Turchese", "#39b8c5"), ("Blu", "#539bf5"), ("Viola", "#b083f0"), ("Rosa", "#ee7f9f"))


di_cassa = {}   # le categorie usate nella cassaforte, scritte come fa il Mac: cifrate accanto a ogni foto. Fuori non ne resta neppure il nome.


def _dalla_cassa(p):
    try:
        v = [x for x in json.loads(sorgente.accanto(p, "categorie") or b"[]") if isinstance(x, dict) and isinstance(x.get("nome"), str) and x["nome"]]
    except (ValueError, TypeError):
        return ()
    for x in v:
        di_cassa.setdefault(x["nome"], {"id": str(x.get("id") or uuid.uuid4()), "nome": x["nome"], "colore": str(x.get("colore") or COLORI[0][1])})
    return tuple(dict.fromkeys(x["nome"] for x in v))


def in_cassa(nome, colore=None):
    """La scheda di una categoria usata nella cassaforte; se è nuova, nasce qui."""
    usati = [x["colore"] for x in di_cassa.values()]
    return di_cassa.setdefault(nome, {"id": str(uuid.uuid4()).upper(), "nome": nome, "colore": colore or min((c for _, c in COLORI), key=usati.count)})


def leggi(p):
    if sorgente.in_cassa(p):
        return _dalla_cassa(p)
    try:
        s = os.getxattr(p, ATTRIBUTO).decode("utf-8", "replace")
    except (OSError, AttributeError):
        return ()
    return tuple(dict.fromkeys(x.strip() for x in s.split(",") if x.strip()))


def scrivi(p, nomi):
    """Nullo se è andata bene, altrimenti il motivo."""
    if sorgente.in_cassa(p):
        return None if sorgente.accanto(p, "categorie", json.dumps([in_cassa(n) for n in nomi]).encode()) else "Non posso scrivere le categorie su questa foto."
    try:
        if nomi:
            os.setxattr(p, ATTRIBUTO, ",".join(nomi).encode())
        else:
            try:
                os.removexattr(p, ATTRIBUTO)
            except OSError as e:
                if e.errno != errno.ENODATA:
                    raise
        return None
    except OSError as e:
        return "Questo disco non può conservare le categorie." if e.errno in (errno.ENOTSUP, errno.EOPNOTSUPP) else "Non posso scrivere le categorie su questa foto."


def pulito(nome):
    """Il nome come si può scrivere: la virgola separa i nomi, quindi non può farne parte."""
    return " ".join(nome.replace(",", " ").split())[:60]


class Catalogo:
    def __init__(self, file=None):
        self.file = file or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "kenoma-viewer", "categorie.json")
        self.colori, self.foto = {}, {}   # nome → colore, percorso → nomi
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            self.colori = {str(n): str(c) for n, c in d["categorie"].items()}
            self.foto = {str(p): tuple(map(str, v)) for p, v in d["foto"].items()}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            self.colori, self.foto = {}, {}
            try:   # rovinato: si mette da parte, non si cancella
                os.replace(self.file, self.file + ".rovinato")
            except OSError:
                pass

    def salva(self):
        c = os.path.dirname(self.file)
        try:
            os.makedirs(c, mode=0o700, exist_ok=True)
            fd, t = tempfile.mkstemp(dir=c)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"categorie": self.colori, "foto": self.foto}, f, ensure_ascii=False)
            os.replace(t, self.file)
        except OSError:
            pass

    @property
    def nomi(self):
        return sorted(self.colori, key=str.casefold)

    def uguale(self, nome):
        """Il nome già in uso che differisce solo per le maiuscole."""
        return next((n for n in self.colori if n.casefold() == nome.casefold()), None)

    def crea(self, nome):
        nome = pulito(nome)
        if not nome:
            return None
        n = self.uguale(nome)
        if n is None:
            n = nome
            usati = list(self.colori.values())
            self.colori[n] = min((c for _, c in COLORI), key=usati.count)
            self.salva()
        return n

    def visti(self, trovate, cartella=None):
        """Aggiorna l'elenco con ciò che si è appena letto dai file. Di `cartella` si toglie ciò che non c'è più."""
        prima = (dict(self.colori), dict(self.foto))
        if cartella is not None:
            for p in [p for p in self.foto if os.path.dirname(p) == cartella.rstrip("/") and p not in trovate]:
                del self.foto[p]
        for p, v in trovate.items():
            if v:
                self.foto[p] = tuple(v)
                for n in v:
                    if n not in self.colori:   # messa con un altro programma
                        usati = list(self.colori.values())
                        self.colori[n] = min((c for _, c in COLORI), key=usati.count)
            else:
                self.foto.pop(p, None)
        if prima != (self.colori, self.foto):
            self.salva()

    def togli(self, percorsi):
        if [self.foto.pop(p) for p in percorsi if p in self.foto]:
            self.salva()

    def conti(self, chiusa=None):
        """Quante foto ha ogni categoria; quelle delle cartelle private chiuse non si contano."""
        n, viste = dict.fromkeys(self.colori, 0), {}
        for p, v in self.foto.items():
            if chiusa:
                c = os.path.dirname(p)
                if viste.setdefault(c, None) is None:
                    viste[c] = chiusa(c)
                if viste[c]:
                    continue
            for x in v:
                n[x] = n.get(x, 0) + 1
        return n

    def percorsi(self, nome):
        return [p for p, v in self.foto.items() if nome in v]


def cambia(percorsi, vecchio, nuovo=None):
    """Rinomina o toglie una categoria dentro i file. Restituisce i percorsi con i nomi nuovi e quanti non si sono potuti cambiare."""
    fatti, no = {}, 0
    for p in percorsi:
        v = leggi(p)
        if vecchio not in v:
            no += not os.path.exists(p)
            if os.path.exists(p):
                fatti[p] = v
            continue
        w = tuple(dict.fromkeys(x for x in (nuovo if y == vecchio else y for y in v) if x))
        if scrivi(p, w):
            no += 1
        else:
            fatti[p] = w
    return fatti, no
