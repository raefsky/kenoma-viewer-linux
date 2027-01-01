# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Crea immagini di prova: niente foto vere in questo archivio."""
import json
import os
import random
import struct
import sys

from PIL import Image, ImageDraw, PngImagePlugin

A1111 = "una donna romana, luce del tramonto\nNegative prompt: sfocato, brutto\nSteps: 9, Sampler: Euler a, CFG scale: 1.5, Seed: 12345, Size: 768x576, Model: z_image"
COMFY = {"3": {"class_type": "KSampler", "inputs": {"seed": 77, "steps": 8, "cfg": 1.0, "sampler_name": "euler", "positive": ["6", 0], "negative": ["7", 0]}},
         "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "un tempio al mattino"}}, "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "pioggia"}}}
XMP = '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/"><exif:UserComment><rdf:Alt><rdf:li xml:lang="x-default">%s</rdf:li></rdf:Alt></exif:UserComment></rdf:Description></rdf:RDF></x:xmpmeta>'


def scena(seme, w=1200, h=800):
    r = random.Random(seme)
    a, b = [tuple(r.randrange(20, 235) for _ in range(3)) for _ in range(2)]
    i = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(i)
    for y in range(h):
        d.line((0, y, w, y), tuple(int(p + (q - p) * y / h) for p, q in zip(a, b)))
    for _ in range(9):
        x, y, z = r.randrange(w), r.randrange(h), r.randrange(w // 14, w // 4)
        d.ellipse((x - z, y - z, x + z, y + z), tuple(r.randrange(256) for _ in range(3)))
    return i


def dati_di_scatto():
    """Un blocco EXIF scritto a mano: le versioni vecchie di Pillow non sanno scrivere queste voci."""
    def ifd(voci, dove):
        testa, coda = struct.pack("<H", len(voci)), b""
        fine = dove + 2 + 12 * len(voci) + 4
        for k, tipo, n, v in voci:
            if len(v) > 4:
                testa += struct.pack("<HHII", k, tipo, n, fine + len(coda))
                coda += v + b"\0" * (len(v) % 2)
            else:
                testa += struct.pack("<HHI", k, tipo, n) + v.ljust(4, b"\0")
        return testa + b"\0" * 4 + coda
    nome, data, corto = b"Fotocamera di prova\0", b"2026:12:31 10:00:00\0", lambda x: struct.pack("<H", x)
    voci = lambda x: [(0x0110, 2, len(nome), nome), (0x0112, 3, 1, corto(6)), (0x8769, 4, 1, struct.pack("<I", x))]
    prima = len(ifd(voci(0), 8)) + 8
    altri = [(0x829A, 5, 1, struct.pack("<II", 1, 250)), (0x829D, 5, 1, struct.pack("<II", 28, 10)), (0x8827, 3, 1, corto(200)), (0x9003, 2, len(data), data)]
    return b"Exif\0\0II*\0" + struct.pack("<I", 8) + ifd(voci(prima), 8) + ifd(altri, prima)


def crea(c, quante=24):
    os.makedirs(c, exist_ok=True)
    p = lambda n: os.path.join(c, n)
    for k in range(quante):
        w, h = ((1200, 800), (800, 1200), (900, 900))[k % 3]
        scena(k, w, h).save(p(f"foto {k + 1}.jpg"), quality=88)
    n = PngImagePlugin.PngInfo()
    n.add_text("parameters", A1111)
    scena(100).save(p("con prompt.png"), pnginfo=n)
    n = PngImagePlugin.PngInfo()
    n.add_text("prompt", json.dumps(COMFY), zip=True)
    scena(101).save(p("comfy è qui.png"), pnginfo=n)
    n = PngImagePlugin.PngInfo()
    n.add_itxt("XML:com.adobe.xmp", XMP % json.dumps({"c": "una geisha a Kyoto", "uc": "folla", "seed": 5, "model": "z"}).replace("&", "&amp;").replace('"', "&quot;"))
    scena(102).save(p("draw things.png"), pnginfo=n)
    # Coricata nel file, diritta per l'orientamento dello scatto: sopra è rossa.
    i = Image.new("RGB", (600, 400), "blue")
    i.paste("red", (0, 0, 300, 400))
    i.save(p("girata.jpg"), exif=dati_di_scatto(), quality=95)
    i = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    ImageDraw.Draw(i).ellipse((20, 20, 280, 280), (240, 120, 30, 255))
    i.save(p("trasparente.png"))
    scena(103, 6000, 4000).save(p("grande.jpg"), quality=80)
    scena(104).save(p("moderna.webp"))
    scena(105).save(p("vecchia.tiff"))
    with open(p("rotta.jpg"), "wb") as f:
        f.write(b"\xff\xd8\xff non sono una foto")
    with open(p("appunti.txt"), "w") as f:
        f.write("niente")
    os.makedirs(p("Sottocartella"), exist_ok=True)
    scena(106).save(os.path.join(p("Sottocartella"), "dentro.jpg"))


if __name__ == "__main__":
    crea(sys.argv[1])
