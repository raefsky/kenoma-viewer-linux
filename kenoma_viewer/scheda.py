# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ciò che è scritto dentro un'immagine: prompt, impostazioni di generazione, dati di scatto."""
import json
import os
import re
import struct
import zlib
from xml.etree import ElementTree
from dataclasses import dataclass, field

from . import sorgente

LIMITE = 8_000_000


@dataclass
class Scheda:
    prompt: str = ""
    negativo: str = ""
    impostazioni: list = field(default_factory=list)
    scatto: list = field(default_factory=list)
    luogo: bool = False

    @property
    def tutto(self):
        p = [self.prompt]
        if self.negativo:
            p.append("Negativo: " + self.negativo)
        if self.impostazioni:
            p.append(", ".join(f"{a}: {b}" for a, b in self.impostazioni))
        return "\n\n".join(p)

    def aggiungi(self, n, v):
        t = _testo(v)
        if t is not None and all(a != n for a, _ in self.impostazioni):
            self.impostazioni.append((n, t))

    def interpreta(self, t):
        for k in ("parameters", "UserComment", "prompt", "Comment", "invokeai_metadata", "ImageDescription", "Description", "XDescription"):
            v = (t.get(k) or "").strip().strip("\0")
            if self.prompt or not v:
                continue
            j = _json(v) if v.startswith("{") else None
            if j is not None:
                self._da_json(j)
            elif re.search(r"(^|\n)\s*(Negative prompt:|Steps: ?\d)", v):
                self._da_a1111(v)
            elif k not in ("UserComment", "Comment"):
                self.prompt = v

    def _da_a1111(self, s):
        righe = s.replace("\r\n", "\n").split("\n")
        i = max((n for n, r in enumerate(righe) if re.match(r"Steps: ?\d", r.strip())), default=None)
        if i is not None:
            coda, righe = " ".join(righe[i:]), righe[:i]
            nomi = {"Steps": "Passi", "Sampler": "Campionatore", "CFG scale": "CFG", "Guidance Scale": "CFG", "Seed": "Seme", "Size": "Misura", "Model": "Modello", "Strength": "Forza"}
            for a, b in re.findall(r'\s*([\w][\w \-/]*):\s*("(?:\\.|[^"\\])*"|[^,]*)(?:,|$)', coda):
                self.aggiungi(nomi.get(a, a), b.strip())
        i = next((n for n, r in enumerate(righe) if r.strip().startswith("Negative prompt:")), None)
        if i is not None:
            self.negativo = "\n".join([righe[i].strip()[len("Negative prompt:"):]] + righe[i + 1:]).strip()
            righe = righe[:i]
        self.prompt = "\n".join(righe).strip()

    def _da_json(self, j):
        if any(isinstance(v, dict) and "class_type" in v for v in j.values()):
            return self._da_comfy(j)
        sui = j.get("sui_image_params") if isinstance(j.get("sui_image_params"), dict) else None
        self.prompt = _testo(j.get("c")) or _testo(j.get("positive_prompt")) or _testo(j.get("prompt")) or _testo((sui or {}).get("prompt")) or ""
        self.negativo = _testo(j.get("uc")) or _testo(j.get("negative_prompt")) or ""
        q = sui or j
        for n, ks in (("Modello", ("model", "base_model")), ("Seme", ("seed",)), ("Passi", ("steps",)), ("CFG", ("scale", "cfg_scale", "guidance_scale", "cfgscale")),
                      ("Campionatore", ("sampler", "scheduler")), ("Misura", ("size", "resolution")), ("Forza", ("strength",))):
            for k in ks:
                v = q.get(k)
                self.aggiungi(n, v.get("name") if isinstance(v, dict) else v)

    def _da_comfy(self, j):
        """ComfyUI salva l'intero schema a nodi: si parte dal campionatore e si risale fino ai testi."""
        def ingressi(i):
            n = j.get(i)
            return n.get("inputs") if isinstance(n, dict) and isinstance(n.get("inputs"), dict) else {}

        def classe(i):
            n = j.get(i)
            return str(n.get("class_type", "")) if isinstance(n, dict) else ""

        def legame(v):
            return str(v[0]) if isinstance(v, list) and len(v) == 2 and isinstance(v[0], (str, int)) else None
        chiavi = ("text", "prompt", "text_g", "t5xxl", "clip_l", "string", "value", "positive", "conditioning", "conditioning_1", "guider", "text_1", "string_a", "text_2", "string_b")

        def risali(v, visti, salta):
            if isinstance(v, str):
                return [v] if v.strip() else []
            i = legame(v)
            if i is None or i in visti or len(visti) > 200 or "ZeroOut" in classe(i):
                return []
            visti.add(i)
            r = []
            for k in chiavi + (("negative",) if salta == "positive" else ()):
                if k != salta:
                    r += [t for t in risali(ingressi(i).get(k), visti, salta) if t not in r]
            return r
        ids = sorted(j, key=lambda x: (len(x), x))
        for i in ids:
            q, c = ingressi(i), classe(i)
            if not self.prompt and legame(q.get("positive")) and ("Sampler" in c or "Guider" in c):
                self.prompt = "\n".join(risali(q["positive"], set(), "negative"))
                self.negativo = "\n".join(risali(q.get("negative"), set(), "positive"))
            if not self.prompt and "Guider" in c:
                self.prompt = "\n".join(risali(q.get("conditioning"), set(), "negative"))
        if not self.prompt:
            v = [risali([i, 0], set(), "negative")[:1] for i in ids if "TextEncode" in classe(i)]
            self.prompt = max((x[0] for x in v if x), key=len, default="")
        for i in ids:
            q = ingressi(i)
            for n, ks in (("Modello", ("unet_name", "ckpt_name", "model_name")), ("Seme", ("seed", "noise_seed")), ("Passi", ("steps",)), ("CFG", ("cfg", "guidance")), ("Campionatore", ("sampler_name",)), ("Schedulatore", ("scheduler",))):
                self.aggiungi(n, next((q[k] for k in ks if _testo(q.get(k))), None))
            if "Sampler" in classe(i):
                self.aggiungi("Forza", q.get("denoise"))
            if _testo(q.get("lora_name")):
                self.aggiungi("LoRA " + os.path.splitext(os.path.basename(str(q["lora_name"]).replace("\\", "/")))[0], _testo(q.get("strength_model")) or "sì")


def _testo(v):
    if isinstance(v, str):
        return v or None
    return str(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _json(s):
    try:   # anche NaN, che alcuni programmi scrivono
        j = json.loads(s, parse_constant=lambda _: None)
        return j if isinstance(j, dict) else None
    except (ValueError, RecursionError):
        return None


def aggiusta(b):
    """Il commento EXIF: può essere in più codifiche, a volte con i byte scambiati."""
    if isinstance(b, str):
        try:
            return b.encode("latin-1").decode("utf-8")
        except UnicodeError:
            return b
    testa, corpo = b[:8], b[8:]
    if testa.startswith(b"UNICODE"):
        if corpo[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return corpo.decode("utf-16", "replace")
        grande = corpo[0::2].count(0) >= corpo[1::2].count(0)
        return corpo.decode("utf-16-be" if grande else "utf-16-le", "replace")
    if not (testa.startswith(b"ASCII") or testa == b"\0" * 8):
        corpo = b
    return corpo.decode("utf-8", "replace")


def da_xmp(x):
    """Draw Things e altri programmi scrivono il prompt nei dati XMP."""
    r = {}
    if isinstance(x, bytes):
        x = x.decode("utf-8", "replace")
    if not x or len(x) > LIMITE or "<!ENTITY" in x:
        return r
    try:
        radice = ElementTree.fromstring(x[x.index("<"):].strip("\0 \n"))
    except (ElementTree.ParseError, ValueError):
        return r
    for n in radice.iter():
        for fine, k in (("}UserComment", "UserComment"), ("}description", "XDescription")):
            t = "".join(n.itertext()).strip() if str(n.tag).endswith(fine) else next((v for a, v in n.attrib.items() if a.endswith(fine)), "")
            if t:
                r.setdefault(k, t)
    return r


def testi_png(percorso):
    r = {}
    with sorgente.apri(percorso) as f:
        if f.read(8) != b"\x89PNG\r\n\x1a\n":
            return r
        for _ in range(20000):
            t = f.read(8)
            if len(t) < 8:
                break
            n, tipo = struct.unpack(">I4s", t)
            if tipo == b"IEND":
                break
            if tipo in (b"tEXt", b"zTXt", b"iTXt") and n < LIMITE:
                p = _pezzo(tipo, f.read(n))
                if p:
                    r.setdefault(*p)
                f.seek(4, 1)
            else:
                f.seek(n + 4, 1)
    return r


def _pezzo(tipo, d):
    k, sep, c = d.partition(b"\0")
    if not sep:
        return None
    compresso = tipo == b"zTXt"
    if tipo == b"zTXt":
        c = c[1:]
    if tipo == b"iTXt":
        if len(c) < 3:
            return None
        compresso = c[0] == 1
        c = c[2:].split(b"\0", 2)[-1]
    if compresso:
        try:
            c = zlib.decompressobj().decompress(c, LIMITE)
        except zlib.error:
            return None
    try:
        v = c.decode("utf-8")
    except UnicodeDecodeError:
        v = c.decode("latin-1")
    return k.decode("latin-1"), v


def leggi(percorso):
    s, testi, xmp = Scheda(), {}, None
    try:
        testi = testi_png(percorso)
        xmp = testi.pop("XML:com.adobe.xmp", None)
    except OSError:
        return s
    try:
        from PIL import Image
        with sorgente.apri(percorso) as f, Image.open(f) as i:
            e = i.getexif()
            x = e.get_ifd(0x8769)
            xmp = xmp or i.info.get("xmp") or i.info.get("XML:com.adobe.xmp")
            s.luogo = bool(e.get_ifd(0x8825))
            if x.get(0x9286):
                testi.setdefault("UserComment", aggiusta(x[0x9286]))
            if e.get(0x010E):
                testi.setdefault("ImageDescription", aggiusta(e[0x010E]))

        def num(v):
            try:
                return float(v)
            except (TypeError, ValueError, ZeroDivisionError):
                return 0
        t, n, iso = num(x.get(0x829A)), num(x.get(0x829D)), x.get(0x8827)
        iso = iso[0] if isinstance(iso, tuple) and iso else iso
        esp = [("1/%d s" % round(1 / t) if t < 0.5 else "%g s" % t) if t > 0 else "", "f/%g" % n if n > 0 else "", f"ISO {iso}" if iso else ""]
        for a, b in (("Fotocamera", e.get(0x0110)), ("Obiettivo", x.get(0xA434)), ("Esposizione", ", ".join(q for q in esp if q)), ("Scattata", x.get(0x9003))):
            b = str(b or "").strip("\0 \n")
            if b:
                s.scatto.append((a, b))
    except Exception:   # un dato rovinato non deve impedire di vedere la foto
        pass
    for k, v in da_xmp(xmp).items():
        testi.setdefault(k, v)
    s.interpreta(testi)
    return s
