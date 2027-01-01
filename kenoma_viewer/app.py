# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Avvio del programma."""
import os
import signal
import sys

from PyQt6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PyQt6.QtWidgets import QApplication

from . import VERSIONE


def avvia(argomenti=None):
    v = sys.argv[1:] if argomenti is None else argomenti
    if "--version" in v:
        print("Kenoma Viewer", VERSIONE)
        return 0
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    QApplication.setApplicationName("kenoma-viewer")
    QApplication.setApplicationDisplayName("Kenoma Viewer")
    QApplication.setDesktopFileName("kenoma-viewer")
    app = QApplication(["kenoma-viewer"])
    app.setStyle("Fusion")   # uguale su XFCE, GNOME, KDE…
    t = QTranslator(app)
    if t.load(QLocale(QLocale.Language.Italian), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(t)
    from .finestra import Finestra
    from .foto import Impostazioni
    f = Finestra(Impostazioni())
    m = f.imp.leggi("finestra", [1240, 800, False])
    try:
        area = f.screen().availableGeometry()
        f.resize(min(int(m[0]), area.width() - 12), min(int(m[1]), area.height() - 48))   # resta posto per la cornice
        f.move(area.x() + (area.width() - f.width()) // 2, area.y() + max(0, area.height() - f.height() - 40) // 2)
        f.showMaximized() if m[2] or area.width() < 1100 else f.show()
    except (IndexError, TypeError, ValueError):
        f.show()
    da_aprire = [x for x in v if not x.startswith("--")]
    ultima = f.imp.leggi("ultima", "")
    if da_aprire:
        QTimer.singleShot(0, lambda: f.apri_percorso(da_aprire[0]))
    elif ultima and os.path.isdir(ultima):
        QTimer.singleShot(0, lambda: f.apri(ultima))
    app.finestra = f
    return app.exec()
