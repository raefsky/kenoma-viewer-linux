#!/bin/sh
# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
# Costruisce il pacchetto .deb. Serve dpkg-deb, presente in ogni Debian e derivata.
set -e
cd "$(dirname "$0")"
V=$(sed -n 's/.*"\(.*\)".*/\1/p' kenoma_viewer/__init__.py); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
D="$T/d"; install -d "$D/DEBIAN" "$D/usr/bin" "$D/usr/share/kenoma-viewer/kenoma_viewer/risorse" "$D/usr/share/applications" "$D/usr/share/doc/kenoma-viewer"
install -m 644 kenoma_viewer/*.py "$D/usr/share/kenoma-viewer/kenoma_viewer/"
install -m 644 kenoma_viewer/risorse/* "$D/usr/share/kenoma-viewer/kenoma_viewer/risorse/"
for n in 48 128 256; do install -Dm 644 kenoma_viewer/risorse/icona-$n.png "$D/usr/share/icons/hicolor/${n}x$n/apps/kenoma-viewer.png"; done
install -Dm 644 kenoma_viewer/risorse/icona.png "$D/usr/share/icons/hicolor/512x512/apps/kenoma-viewer.png"
cat > "$D/usr/bin/kenoma-viewer" <<'X'
#!/usr/bin/python3 -I
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "/usr/share/kenoma-viewer")
from kenoma_viewer.app import avvia
sys.exit(avvia())
X
chmod 755 "$D/usr/bin/kenoma-viewer"
cat > "$D/usr/share/applications/kenoma-viewer.desktop" <<'X'
[Desktop Entry]
Type=Application
Name=Kenoma Viewer
GenericName=Image Viewer
GenericName[it]=Visualizzatore di immagini
Comment=Browse and view your pictures
Comment[it]=Sfoglia e guarda le tue foto
Exec=kenoma-viewer %f
Icon=kenoma-viewer
Terminal=false
Categories=Graphics;Viewer;Photography;
MimeType=image/jpeg;image/png;image/webp;image/gif;image/bmp;image/tiff;image/avif;image/heif;
StartupWMClass=kenoma-viewer
X
cat > "$D/usr/share/doc/kenoma-viewer/copyright" <<'X'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: kenoma-viewer
Source: https://github.com/raefsky/kenoma-viewer-linux

Files: *
Copyright: 2026-2027 Roberto Lanza (FreeDooMInd Studios)
License: GPL-3+

Files: usr/share/kenoma-viewer/kenoma_viewer/risorse/* usr/share/icons/*
Copyright: 2026-2027 Roberto Lanza (FreeDooMInd Studios)
License: Kenoma-grafica
 Logo, fenice, icone e sfondi: tutti i diritti riservati. Non sono coperti dalla
 GPL. Si possono ridistribuire solo inalterati e insieme a Kenoma Viewer.

License: GPL-3+
 Questo programma e' software libero: puoi ridistribuirlo e modificarlo secondo
 i termini della GNU General Public License, versione 3 della Licenza o (a tua
 scelta) una versione successiva, pubblicata dalla Free Software Foundation.
 .
 Il programma e' distribuito nella speranza che sia utile, ma SENZA ALCUNA
 GARANZIA, nemmeno quella implicita di COMMERCIABILITA' o di IDONEITA' A UNO
 SCOPO PARTICOLARE. Vedi la GNU General Public License per maggiori dettagli.
 .
 Sui sistemi Debian il testo completo si trova in
 /usr/share/common-licenses/GPL-3.
X
chmod 644 "$D/usr/share/applications/kenoma-viewer.desktop" "$D/usr/share/doc/kenoma-viewer/copyright"
cat > "$D/DEBIAN/control" <<X
Package: kenoma-viewer
Version: $V
Section: graphics
Priority: optional
Architecture: all
Installed-Size: $(du -sk "$D/usr" | cut -f1)
Depends: python3 (>= 3.10), python3-pyqt6, python3-numpy, python3-pil, python3-mutagen, python3-cryptography, xdg-utils
Recommends: qt6-image-formats-plugins, qt6-translations-l10n, kimageformat6-plugins, python3-gi, gir1.2-gdkpixbuf-2.0, heif-gdk-pixbuf, libheif-plugin-libde265, python3-pyqt6.qtmultimedia, gstreamer1.0-plugins-good, gstreamer1.0-libav, ffmpeg
Maintainer: Roberto Lanza <128406811+raefsky@users.noreply.github.com>
Homepage: https://github.com/raefsky/kenoma-viewer-linux
Description: visualizzatore di foto con slideshow, categorie e temi
 Sfoglia le cartelle, guarda le foto a schermo intero, legge i dati di
 scatto e i prompt delle immagini generate. Slideshow con musica,
 confronto affiancato e ricerca dei doppioni. Ritocco, lavori in
 serie, stampa e slideshow salvati come video. Cartelle private e
 cassaforte cifrata. Funziona senza rete.
X
mkdir -p uscita; dpkg-deb -Zxz --root-owner-group --build "$D" "uscita/kenoma-viewer_${V}_all.deb"
