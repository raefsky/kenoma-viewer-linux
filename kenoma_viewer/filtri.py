# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Quali foto si vedono."""
import os
from dataclasses import dataclass

FORME = ("Ogni forma", "Orizzontali", "Verticali", "Quadrate")
STELLE = (("Tutte", 0), ("Senza stelle", -1), ("1 o più", 1), ("2 o più", 2), ("3 o più", 3), ("4 o più", 4), ("Solo 5", 5))
SENZA = ","   # non può essere il nome di una categoria
_TIPI = {"jpeg": "JPG", "jfif": "JPG", "tiff": "TIF", "heif": "HEIC"}


def tipo(nome):
    e = os.path.splitext(nome)[1][1:].lower()
    return _TIPI.get(e, e.upper())


def di_forma(forma, m):
    if forma == FORME[0]:
        return True
    if not m or m[1] <= 0:
        return False
    r = m[0] / m[1]
    return r > 1.02 if forma == "Orizzontali" else r < 0.98 if forma == "Verticali" else 0.98 <= r <= 1.02


@dataclass(frozen=True)
class Filtro:
    stelle: int = 0
    forma: str = FORME[0]
    tipo: str = ""
    prompt: bool = False
    categorie: tuple = ()   # la foto deve averle tutte

    @property
    def attivo(self):
        return self != Filtro()

    @property
    def legge(self):
        """Vero se bisogna guardare dentro i file."""
        return self.prompt or self.forma != FORME[0]

    def va(self, x, voto, categorie, scheda):
        """`scheda` è (testo del prompt, misura), o nulla se il file non è ancora stato letto."""
        if self.stelle and not (voto == 0 if self.stelle < 0 else voto >= self.stelle):
            return False
        if self.tipo and tipo(x.nome) != self.tipo:
            return False
        if self.categorie and not (not categorie if self.categorie == (SENZA,) else all(c in categorie for c in self.categorie)):
            return False
        if self.prompt and not (scheda and scheda[0]):
            return False
        return di_forma(self.forma, scheda[1] if scheda else None)
