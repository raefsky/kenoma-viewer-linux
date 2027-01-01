# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Le cartelle private: un blocco semplice, che vale solo dentro il programma. I file restano leggibili dal gestore dei file.
Della password si tiene solo un'impronta, per riconoscerla. Cancellando blocco.json si riparte da zero."""
import hashlib
import hmac
import json
import os
import tempfile

from .cassaforte import normale

MINIMO, GIRI = 4, 600_000


class Blocco:
    def __init__(self, file=None):
        self.file = file or os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "kenoma-viewer", "blocco.json")
        self.private, self.aperte, self.sale, self.impronta = set(), set(), b"", b""
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            self.sale, self.impronta = bytes.fromhex(d["sale"]), bytes.fromhex(d["impronta"])
            self.private = {p for p in d["private"] if isinstance(p, str)}
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def salva(self):
        """Vero se è andata bene."""
        c = os.path.dirname(self.file)
        try:
            os.makedirs(c, mode=0o700, exist_ok=True)
            fd, t = tempfile.mkstemp(dir=c)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"sale": self.sale.hex(), "impronta": self.impronta.hex(), "private": sorted(self.private)}, f, ensure_ascii=False, indent=1)
            os.replace(t, self.file)
            return True
        except OSError:
            return False

    @property
    def pronto(self):
        return bool(self.impronta)

    def _calcola(self, p, sale):
        return hashlib.pbkdf2_hmac("sha512", normale(p).encode("utf-8", "surrogatepass"), sale, GIRI, 32)

    def scegli(self, p):
        self.sale = os.urandom(32)
        self.impronta = self._calcola(p, self.sale)
        return self.salva()

    def giusta(self, p):
        return self.pronto and hmac.compare_digest(self._calcola(p, self.sale), self.impronta)

    def protegge(self, p):
        """Le cartelle private che contengono `p`, o che sono proprio `p`."""
        if not self.private or not p or "://" in p:
            return set()
        p = os.path.realpath(p)
        return {c for c in self.private if p == c or p.startswith(c.rstrip("/") + "/")}

    def privata(self, p):
        return bool(self.protegge(p))

    def chiusa(self, p):
        return bool(self.protegge(p) - self.aperte)

    def rendi(self, p):
        c = os.path.realpath(p)
        self.private.add(c)
        self.aperte.discard(c)
        return self.salva()

    def togli(self, c):
        self.private.discard(c)
        self.aperte.discard(c)
        return self.salva()

    def sblocca(self, p):
        self.aperte |= self.protegge(p)
