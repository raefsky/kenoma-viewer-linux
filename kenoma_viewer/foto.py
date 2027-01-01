# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""I file: elenco, stelle, impostazioni."""
import errno
import json
import os
import re
import tempfile
from dataclasses import dataclass

from . import sorgente


@dataclass(frozen=True)
class Foto:
    percorso: str
    nome: str
    peso: int
    data: float


ORDINI = ("Per nome", "Più recenti", "Più pesanti", "Più stelle")


def chiave_nome(s):
    return [(0, int(x), "") if x.isdecimal() else (1, 0, x.casefold()) for x in re.split(r"(\d+)", s) if x]


def ordina(v, come, voti):
    v = sorted(v, key=lambda f: chiave_nome(f.nome))
    if come == "Più recenti":
        v.sort(key=lambda f: -f.data)
    elif come == "Più pesanti":
        v.sort(key=lambda f: -f.peso)
    elif come == "Più stelle":
        v.sort(key=lambda f: -voti.get(f.percorso, 0))
    return v


def elenca(cartella, estensioni):
    v = []
    with os.scandir(cartella) as it:
        for e in it:
            if e.name.startswith(".") or os.path.splitext(e.name)[1][1:].lower() not in estensioni:
                continue
            try:
                if e.is_file():
                    s = e.stat()
                    v.append(Foto(e.path, e.name, s.st_size, s.st_mtime))
            except OSError:
                continue
    return v


def scelti(percorsi, estensioni):
    """Le foto di un elenco di percorsi, e i percorsi che non esistono più. Se manca tutta la cartella, il disco può essere solo scollegato."""
    v, spariti = [], []
    for p in percorsi:
        try:
            s = os.stat(p)
            if os.path.isfile(p) and os.path.splitext(p)[1][1:].lower() in estensioni:
                v.append(Foto(p, os.path.basename(p), s.st_size, s.st_mtime))
        except OSError:
            if os.path.isdir(os.path.dirname(p)):
                spariti.append(p)
    return v, spariti


def sottocartelle(c):
    try:
        with os.scandir(c) as it:
            v = [e.path for e in it if not e.name.startswith(".") and e.is_dir()]
    except OSError:
        return []
    return sorted(v, key=lambda p: chiave_nome(os.path.basename(p)))


# Le stelle stanno nell'attributo usato anche da Gwenview e Dolphin (0-10): i dati dell'immagine non cambiano.
ATTRIBUTO = "user.baloo.rating"


def leggi_voto(p):
    if sorgente.in_cassa(p):
        return min(5, (sorgente.accanto(p, "stelle") or b"\0")[0])
    try:
        return min(5, max(0, (int(os.getxattr(p, ATTRIBUTO)) + 1) // 2))
    except (OSError, ValueError, AttributeError):
        return 0


def scrivi_voto(p, n):
    """Nullo se è andata bene, altrimenti il motivo."""
    if sorgente.in_cassa(p):
        return None if sorgente.accanto(p, "stelle", bytes([n])) else "Non posso scrivere le stelle su questa foto."
    try:
        if n:
            os.setxattr(p, ATTRIBUTO, str(n * 2).encode())
        else:
            try:
                os.removexattr(p, ATTRIBUTO)
            except OSError as e:
                if e.errno != errno.ENODATA:
                    raise
        return None
    except OSError as e:
        return "Questo disco non può conservare le stelle." if e.errno in (errno.ENOTSUP, errno.EOPNOTSUPP) else "Non posso scrivere le stelle su questa foto."


class Impostazioni:
    def __init__(self, file=None):
        self.file = file or os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "kenoma-viewer", "impostazioni.json")
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        self.d = d if isinstance(d, dict) else {}

    def leggi(self, k, normale):
        v = self.d.get(k, normale)
        return v if normale is None or isinstance(v, type(normale)) else normale

    def scrivi(self, **k):
        self.d.update(k)
        c = os.path.dirname(self.file)
        try:
            os.makedirs(c, mode=0o700, exist_ok=True)
            fd, t = tempfile.mkstemp(dir=c)   # nasce leggibile solo da chi usa il programma
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.d, f, ensure_ascii=False, indent=1)
            os.replace(t, self.file)
        except OSError:
            pass
