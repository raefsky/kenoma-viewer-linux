# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scrive le copie ritoccate. Non apre mai in scrittura un file esistente e non ne sostituisce nessuno."""
import errno
import io
import json
import os
import re
import struct
import tempfile
import threading
import zlib
from dataclasses import asdict, dataclass

import numpy as np
from PyQt6.QtCore import QBuffer, QByteArray, QIODevice

from . import categorie, foto as file, ritocco, scheda, sorgente
from .cassaforte import Guaio, _nomina

FORMATI = (("Come l'originale", ""), ("JPEG", "jpg"), ("PNG", "png"))
LATI = (0, 1080, 1600, 2048, 3000, 4096)
SEGNO_PNG = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class Opzioni:
    formato: str = ""
    lato: int = 0
    qualita: float = 0.92
    conserva: bool = True

    @staticmethod
    def da(d):
        if not isinstance(d, dict):
            return Opzioni()
        return Opzioni(d["formato"] if d.get("formato") in ("jpg", "png") else "", d["lato"] if d.get("lato") in LATI else 0, ritocco.numero(d.get("qualita"), 0.5, 1, 0.92), d.get("conserva") is not False)

    def dizionario(self):
        return asdict(self)


class ErroreCopia(Exception):
    pass


def tipo(nome, formato):
    """Le fotografie diventano JPEG, tutto il resto PNG, che non perde niente."""
    if formato:
        return formato
    e = os.path.splitext(nome)[1][1:].lower()
    return "jpg" if e in ("jpg", "jpeg", "jpe", "jfif", "heic", "heif", "avif") or e in GREZZE else "png"


GREZZE = {"arw", "cr2", "cr3", "crw", "dng", "nef", "nrw", "orf", "pef", "raf", "raw", "rw2", "srw", "sr2"}


def libero(cartella, base, est, presi=()):
    """Un nome non ancora usato, né sul disco né in `presi`. Senza cartella, nella cassaforte."""
    if cartella is None:
        try:
            dentro = {x.nome.lower() for x in sorgente.aperta.elenco()[0]} if sorgente.aperta else set()
        except Guaio:
            dentro = set()
        c_e = lambda n: n.lower() in dentro
    else:
        c_e = lambda n: os.path.lexists(os.path.join(cartella, n))
    n = 1
    while True:
        nome = (base if n == 1 else f"{base} {n}") + "." + est
        if nome.lower() not in presi and not c_e(nome):
            return nome
        n += 1


def nomi(v, cartella, nome, formato):
    """I nomi si decidono prima, tutti insieme: due foto non possono mai avere lo stesso."""
    n, cifre, presi, r = nome.replace("/", "-").strip().lstrip("."), max(3, len(str(len(v)))), set(), []
    for i, x in enumerate(v):
        s = libero(cartella, f"{n} {i + 1:0{cifre}d}" if n else os.path.splitext(x.nome)[0], tipo(x.nome, formato), presi)
        presi.add(s.lower())
        r.append(s)
    return r


def completo(d):
    """Il file arriva fino in fondo? Le foto scaricate a metà si aprirebbero comunque, con un pezzo grigio."""
    if d[:8] == SEGNO_PNG:
        i = 8
        while i + 12 <= len(d):
            n, t = struct.unpack(">I4s", d[i:i + 8])
            if i + 12 + n > len(d):
                return False
            if t == b"IEND":
                return True
            i += 12 + n
        return False
    if d[:2] == b"\xff\xd8":
        i = 2
        while i + 4 <= len(d):
            if d[i] != 255 or d[i + 1] == 255:
                i += 1
                continue
            if d[i + 1] == 0xDA:
                return d.rfind(b"\xff\xd9", i) > 0
            i += 2 + (0 if d[i + 1] == 1 or 0xD0 <= d[i + 1] <= 0xD8 else struct.unpack(">H", d[i + 2:i + 4])[0])
        return False
    return True


# --- I dati nascosti: dati di scatto, XMP, testi

XAP, EXIF = b"http://ns.adobe.com/xap/1.0/\0", b"Exif\0\0"


def leggi_dati(d):
    """(dati di scatto, XMP, pezzi di testo del PNG così come sono)."""
    e, x, testi = None, None, []
    if d[:8] == SEGNO_PNG:
        i = 8
        while i + 12 <= len(d):
            n, t = struct.unpack(">I4s", d[i:i + 8])
            p = d[i + 8:i + 8 + n]
            if t == b"eXIf":
                e = p
            elif t in (b"tEXt", b"zTXt", b"iTXt"):
                k = p.split(b"\0", 1)[0]
                if k == b"XML:com.adobe.xmp":
                    v = scheda._pezzo(t, p)
                    x = v[1].encode() if v else None
                elif k != b"Raw profile type exif":
                    testi.append(d[i:i + 12 + n])
            i += 12 + n
    elif d[:2] == b"\xff\xd8":
        i = 2
        while i + 4 <= len(d) and d[i] == 255 and d[i + 1] != 0xDA:
            n = struct.unpack(">H", d[i + 2:i + 4])[0]
            p = d[i + 4:i + 2 + n]
            if d[i + 1] == 0xE1 and p.startswith(EXIF):
                e = e or p
            elif d[i + 1] == 0xE1 and p.startswith(XAP):
                x = x or p[len(XAP):]
            i += 2 + n
    elif d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        i = 12
        while i + 8 <= len(d):
            t, n = struct.unpack("<4sI", d[i:i + 8])
            if t == b"EXIF":
                e = d[i + 8:i + 8 + n]
            elif t == b"XMP ":
                x = d[i + 8:i + 8 + n]
            i += 8 + n + n % 2
    else:
        try:
            from PIL import Image
            with Image.open(io.BytesIO(d)) as i:
                g = i.getexif()
                x = g.get(700) or i.info.get("xmp")
                x = bytes(x) if isinstance(x, (bytes, tuple)) else None
                for k in (273, 279, 324, 325, 700, 34675):   # dove stavano i punti nel file vecchio: qui non ha senso
                    g.pop(k, None)
                e = g.tobytes() if len(g) else None
        except Exception:   # un dato rovinato non deve impedire la copia
            pass
    return pulisci_exif(e, 0, 0) and e, x, testi


def pulisci_exif(b, w, h):
    """I dati di scatto per la copia: diritta, con le misure nuove e senza la miniatura, che mostrerebbe la foto di prima. Nullo se sono rovinati."""
    if not b:
        return None
    b = bytearray(b[6:] if b.startswith(EXIF) else b)
    try:
        o = {b"II": "<", b"MM": ">"}[bytes(b[:2])]
        num = lambda f, i: struct.unpack_from(o + f, b, i)[0]

        def voci(i):
            return [(num("H", j), num("H", j + 2), j + 8) for j in range(i + 2, i + 2 + 12 * num("H", i), 12)]
        prima = num("I", 4)
        dove, dentro = [prima], voci(prima)
        dove += [num("I", p) for t, _, p in dentro if t == 0x8769]
        for i in dove:
            for t, tipo, p in voci(i):
                if t == 0x0112:
                    struct.pack_into(o + "H", b, p, 1)
                n = w if t in (0x0100, 0xA002) else h if t in (0x0101, 0xA003) else 0
                if n and (tipo == 4 or tipo == 3 and n < 65536):
                    struct.pack_into(o + ("I" if tipo == 4 else "H"), b, p, n)
        fine = prima + 2 + 12 * num("H", prima)
        mini = num("I", fine)
        if mini:
            try:
                v = {t: num("I", p) for t, _, p in voci(mini)}
                a, n = v.get(0x0201, 0), v.get(0x0202, 0)
                if a and a + n <= len(b):
                    b[a:a + n] = bytes(n)
            except struct.error:
                pass
            struct.pack_into(o + "I", b, fine, 0)
        return bytes(b)
    except (KeyError, struct.error):
        return None


def exif_con_prompt(s):
    """Un blocco nuovo con il solo commento, dove anche gli altri programmi cercano il prompt."""
    v = b"UNICODE\0" + s.encode("utf-16-be")
    return b"MM\0*" + struct.pack(">I", 8) + struct.pack(">HHHIII", 1, 0x8769, 4, 1, 26, 0) + struct.pack(">HHHIII", 1, 0x9286, 7, len(v), 44, 0) + v


def come_testo(s):
    """Il prompt nella forma che anche altri programmi sanno rileggere."""
    nomi = {"Passi": "Steps", "Campionatore": "Sampler", "Schedulatore": "Schedule type", "CFG": "CFG scale", "Seme": "Seed", "Misura": "Size", "Modello": "Model", "Forza": "Denoising strength"}
    v = sorted(((nomi.get(a, a), b) for a, b in s.impostazioni), key=lambda x: x[0] != "Steps")
    if not v or v[0][0] != "Steps":
        k = {"Seed": "seed", "CFG scale": "cfg_scale", "Sampler": "sampler", "Model": "model", "Size": "size", "Denoising strength": "strength"}
        return json.dumps({"prompt": s.prompt, **({"negative_prompt": s.negativo} if s.negativo else {}), **{k.get(a, a): b for a, b in v}}, ensure_ascii=False)
    return s.prompt + (f"\nNegative prompt: {s.negativo}" if s.negativo else "") + "\n" + ", ".join(f"{a}: {b}" for a, b in v)


def _pezzo_png(t, p):
    return struct.pack(">I", len(p)) + t + p + struct.pack(">I", zlib.crc32(t + p))


def con_dati(d, t, e, x, testi):
    """Rimette i dati nascosti dentro la copia appena fatta."""
    if x:
        x = re.sub(rb"(tiff:Orientation\s*=\s*[\"'])\d", rb"\g<1>1", re.sub(rb"(<tiff:Orientation>\s*)\d", rb"\g<1>1", x))
    if t == "png":
        v = ([_pezzo_png(b"eXIf", e)] if e else []) + ([_pezzo_png(b"iTXt", b"XML:com.adobe.xmp\0\0\0\0\0" + x)] if x else []) + testi
        return d[:33] + b"".join(v) + d[33:]
    v = b"".join(b"\xff\xe1" + struct.pack(">H", len(p) + 2) + p for p in ((EXIF + e) if e else b"", (XAP + x) if x else b"") if 0 < len(p) <= 65533)
    i = 2
    if d[2:4] == b"\xff\xe0":
        i = 4 + struct.unpack(">H", d[4:6])[0]
    return d[:i] + v + d[i:]


# --- La copia

def codifica(a, icc, t, qualita):
    from PIL import Image
    if t == "jpg":
        if a.dtype == np.uint16:
            a = (a >> 8).astype(np.uint8)
        if a.shape[2] == 4:   # il JPEG non ha la trasparenza: sotto va il bianco
            k = a[..., 3:].astype(np.uint16)
            a = ((a[..., :3] * k + 255 * (255 - k) + 127) // 255).astype(np.uint8)
        b = io.BytesIO()
        Image.fromarray(a).save(b, "JPEG", quality=round(qualita * 100), subsampling=0 if qualita >= 0.9 else 2, optimize=True, **({"icc_profile": icc} if icc else {}))
        return b.getvalue()
    if a.dtype == np.uint16:
        b = QByteArray()
        q = QBuffer(b)
        q.open(QIODevice.OpenModeFlag.WriteOnly)
        if not ritocco.immagine(a, icc).save(q, "PNG"):
            raise ErroreCopia("non si può scrivere in questo formato")
        return bytes(b)
    b = io.BytesIO()
    Image.fromarray(a).save(b, "PNG", **({"icc_profile": icc} if icc else {}))
    return b.getvalue()


def _stesso_tipo(d, t):
    return d[:8] == SEGNO_PNG if t == "png" else d[:2] == b"\xff\xd8"


def copia(origine, cartella, nome, r, o):
    """Scrive la copia e ne restituisce il percorso. Senza cartella, la copia va nella cassaforte."""
    t = os.path.splitext(nome)[1][1:]
    try:
        with sorgente.apri(origine) as f:
            d = f.read()
    except OSError:
        raise ErroreCopia("non è leggibile") from None
    firma_vuota = not r.firma or r.firma.vuota
    fatto = None
    if _stesso_tipo(d, t) and r.neutro and o.conserva:
        from . import immagini
        m = immagini.misura(origine) if o.lato else (0, 0)
        if m and max(m) <= o.lato or not o.lato:   # niente da cambiare: il file si copia così com'è, senza perdere nulla
            fatto = d
    if fatto is None:
        if not completo(d):
            raise ErroreCopia("è incompleta o rovinata")
        if not firma_vuota and not r.firma.pronta:
            raise ErroreCopia("manca l'immagine della filigrana")
        try:
            a, icc = ritocco.apri(origine)
            a = ritocco.riduci(ritocco.applica(a, r), o.lato)
            fatto = codifica(a, icc, t, o.qualita)
        except ritocco.Illeggibile:
            raise ErroreCopia("è incompleta o rovinata") from None
        except MemoryError:
            raise ErroreCopia("è troppo grande per la memoria") from None
        if o.conserva:
            e, x, testi = leggi_dati(d)
            e = pulisci_exif(e, a.shape[1], a.shape[0])
            if t != "png" and d[:8] == SEGNO_PNG and not e:
                s = scheda.leggi(origine)
                if s.prompt:
                    e = exif_con_prompt(come_testo(s))
            fatto = con_dati(fatto, t, e, x, testi)
    p = consegna(fatto, cartella, nome)
    if o.conserva:
        eredita(origine, p)
    return p


def eredita(origine, p):
    """Stelle e categorie passano alla copia; dalla cassaforte non escono categorie."""
    n, c = file.leggi_voto(origine), categorie.leggi(origine)
    if n:
        file.scrivi_voto(p, n)
    if c and sorgente.in_cassa(origine) == sorgente.in_cassa(p):
        categorie.scrivi(p, c)


def consegna(d, cartella, nome):
    """Scrive in un file provvisorio e poi gli dà il nome: se il nome è già preso, si ferma."""
    if cartella is None:
        if sorgente.aperta is None:
            raise ErroreCopia("la cassaforte è chiusa")
        try:
            v = sorgente.aperta.aggiungi_dati(d, nome)
        except Guaio as e:
            raise ErroreCopia(str(e)) from None
        return sorgente.percorso(v.id, v.nome)
    p, tmp = os.path.join(cartella, nome), None
    try:
        fd, tmp = tempfile.mkstemp(dir=cartella, prefix=".kenoma-")
        with os.fdopen(fd, "wb") as f:
            f.write(d)
        os.chmod(tmp, 0o644)
        _nomina(tmp, p)
    except OSError as e:
        if tmp and os.path.lexists(tmp):
            os.unlink(tmp)   # solo il provvisorio creato qui
        raise ErroreCopia(motivo(e)) from None
    return p


def motivo(e):
    return "il disco è pieno" if e.errno in (errno.ENOSPC, errno.EDQUOT) else "il nome è già usato" if e.errno == errno.EEXIST else "non si può scrivere nella cartella"


# --- Lavori in serie

class Officina:
    """Molte copie, tre alla volta."""

    def __init__(self, origine, cartella, totale):
        self.origine, self.cartella, self.totale = origine, cartella, totale
        self.foto = []
        self.fatti, self.errori, self.copie, self.viste, self.interrotto, self.in_corso, self._ferma = 0, [], {}, set(), False, 0, threading.Event()

    @property
    def finito(self):
        return self.fatti >= self.totale or self.interrotto and not self.in_corso

    def avvia(self, v, r, o, avanza):
        """`v` sono coppie (foto, nome nuovo). `avanza` è chiamata sul filo principale dopo ogni foto."""
        from PyQt6.QtCore import QThreadPool

        from .immagini import Lavoro
        self.coda, self.in_corso, self.foto = QThreadPool(), len(v), [f for f, _ in v]
        self.coda.setMaxThreadCount(min(3, max(1, (os.cpu_count() or 2) - 1)))

        def una(f, nome):
            def fai():
                return None if self._ferma.is_set() else copia(f.percorso, self.cartella, nome, r, o)

            def poi(p, e):
                self.in_corso -= 1
                if p or e:
                    self.fatti += 1
                if e:
                    self.errori.append(f"«{f.nome}» {e if isinstance(e, ErroreCopia) else 'non si può copiare'}")
                elif p:
                    self.copie[f.percorso] = p
                avanza(self)
            self.coda.start(Lavoro(fai, poi))
        for f, nome in v:
            una(f, nome)

    def ferma(self):
        self.interrotto = True
        self._ferma.set()
