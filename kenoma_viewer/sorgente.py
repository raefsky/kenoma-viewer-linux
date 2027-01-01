# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""L'unico punto da cui il programma legge il contenuto delle foto: dal disco, o decifrate in memoria dalla cassaforte."""
import io
import os

SCHEMA = "kenoma-cassaforte://"
aperta = None   # la cassaforte aperta, se c'è


def in_cassa(p):
    return bool(p) and p.startswith(SCHEMA)


def id_di(p):
    return p[len(SCHEMA):].split("/", 1)[0]


def percorso(id, nome):
    return SCHEMA + id + "/" + nome.replace("/", ":")


def dati(p):
    """I byte di una foto della cassaforte. Se è chiusa o la foto è rovinata, un errore di lettura."""
    c = aperta
    if c is None:
        raise OSError("La cassaforte è chiusa.")
    try:
        return c.leggi(id_di(p))
    except Exception as e:
        raise OSError(str(e)) from None


def apri(p):
    return io.BytesIO(dati(p)) if in_cassa(p) else open(p, "rb")


def esiste(p):
    c = aperta
    return bool(c and c.ce(id_di(p))) if in_cassa(p) else os.path.exists(p)


def accanto(p, tipo, d=None):
    """Legge, o con `d` scrive, un dato cifrato accanto alla foto. Nullo se non c'è; falso se non si può scrivere."""
    c = aperta
    try:
        if d is None:
            return c.prendi(tipo, id_di(p)) if c else None
        c.metti(d, tipo, id_di(p))
        return True
    except Exception:
        return None if d is None else False
