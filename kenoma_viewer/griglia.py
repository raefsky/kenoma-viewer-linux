# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Le miniature."""
from PyQt6.QtCore import QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import QAbstractItemView, QListView, QStyle, QStyledItemDelegate

from .pezzi import sfocata, stella

FOTO = Qt.ItemDataRole.UserRole


class Elenco(QAbstractListModel):
    def __init__(self, f):
        super().__init__(f)
        self.f, self.v, self.dove = f, [], {}

    def metti(self, v):
        self.beginResetModel()
        self.v, self.dove = v, {x.percorso: i for i, x in enumerate(v)}
        self.endResetModel()

    def rowCount(self, padre=QModelIndex()):
        return 0 if padre.isValid() else len(self.v)

    def data(self, i, ruolo=Qt.ItemDataRole.DisplayRole):
        if not i.isValid() or i.row() >= len(self.v):
            return None
        x = self.v[i.row()]
        if ruolo == FOTO:
            return x
        if ruolo in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return x.nome
        if ruolo == Qt.ItemDataRole.AccessibleTextRole:
            n = self.f.voti.get(x.percorso, 0)
            return ", ".join([x.nome] + ([f"{n} stelle"] if n else []) + list(self.f.categorie_di(x)))
        return None

    def cambiata(self, percorso):
        r = self.dove.get(percorso)
        if r is not None:
            self.dataChanged.emit(self.index(r), self.index(r))


class Disegno(QStyledItemDelegate):
    def __init__(self, f):
        super().__init__(f)
        self.f = f

    def sizeHint(self, o, i):
        return self.f.griglia.gridSize()

    def paint(self, p, o, i):
        x, f, t = i.data(FOTO), self.f, self.f.tema
        if x is None:
            return
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        fuori, r = QRectF(o.rect).adjusted(5, 5, -5, -5), t.r * 0.7
        scelta = bool(o.state & QStyle.StateFlag.State_Selected)
        if scelta or o.state & QStyle.StateFlag.State_MouseOver:
            s = QPainterPath()
            s.addRoundedRect(fuori, r, r)
            p.fillPath(s, QColor(t.sel if scelta else t.alto))
            if scelta:
                p.setPen(QColor(t.accT))
                p.drawPath(s)
        giu = 26 if f.nomi else 0
        dentro = fuori.adjusted(8, 8, -8, -8 - giu)
        k = f.devicePixelRatioF()
        m = f.lettore.miniatura(x, 512 if max(dentro.width(), dentro.height()) * k <= 512 else 1024)
        basso, sinistra, destra = dentro.bottom(), fuori.left() + 11, fuori.right() - 11
        if m is not None:
            q = QSize(m.width(), m.height()).scaled(dentro.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            q = QSize(min(q.width(), m.width()), min(q.height(), m.height()))   # le foto piccole non si gonfiano
            a = QRectF(dentro.center().x() - q.width() / 2, dentro.center().y() - q.height() / 2, q.width(), q.height())
            basso, sinistra, destra = a.bottom(), a.left() + 4, a.right() - 4
            s = QPainterPath()
            s.addRoundedRect(a, r * 0.7, r * 0.7)
            p.setClipPath(s)
            if f.privacy["sfocate"] and not o.state & QStyle.StateFlag.State_MouseOver:
                m = sfocata(m)
            p.drawPixmap(a, m, QRectF(m.rect()))
            p.setClipping(False)
        else:
            p.setPen(QColor(t.dim))
            p.drawText(dentro, Qt.AlignmentFlag.AlignCenter, "Non si legge" if f.lettore.rotta(x) else "…")
        n = f.voti.get(x.percorso, 0)
        if n:
            s = QPainterPath()
            s.addRoundedRect(QRectF(sinistra, basso - 22, 12 + n * 14, 18), 9, 9)
            p.fillPath(s, QColor(t.pan))
            for j in range(n):
                p.fillPath(stella(sinistra + 13 + j * 14, basso - 12.5, 6), QColor(t.accT))
        c = f.categorie_di(x)[:4]
        if c:
            w = 8 + len(c) * 13
            alza = 22 if n and destra - w < sinistra + 14 + n * 14 else 0   # su una foto stretta stanno sopra le stelle
            s = QPainterPath()
            s.addRoundedRect(QRectF(destra - w, basso - 22 - alza, w, 18), 9, 9)
            p.fillPath(s, QColor(t.pan))
            for j, q in enumerate(c):
                s = QPainterPath()
                s.addEllipse(QRectF(destra - w + 6 + j * 13, basso - 18 - alza, 10, 10))
                p.fillPath(s, QColor(f.colore_di(q)))
        if f.nomi:
            p.setPen(QColor(t.ink if scelta else t.dim))
            g = QRect(int(fuori.left()) + 8, int(fuori.bottom()) - 28, int(fuori.width()) - 16, 22)
            p.drawText(g, Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(x.nome, Qt.TextElideMode.ElideMiddle, g.width()))
        p.restore()


class Griglia(QListView):
    apri = pyqtSignal()

    def __init__(self, f):
        super().__init__(f)
        self.f = f
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setAccessibleName("Miniature")
        self.viewport().setAutoFillBackground(False)
        self.doubleClicked.connect(lambda *_: self.apri.emit())
        self.lato = 200

    def misura(self, lato):
        self.lato = lato
        self.distribuisci()

    def distribuisci(self):
        """Le colonne riempiono la larghezza, senza buchi a destra."""
        # Il posto della barra di scorrimento è sempre contato: se la misura dipendesse da lei, le due cose si rincorrerebbero senza fine.
        w = max(120, self.width() - 14)
        n = max(1, round(w / (self.lato + 26)))
        q = QSize(w // n, int((w // n - 26) * 0.74) + 26 + (26 if self.f.nomi else 0))
        if q != self.gridSize():
            self.setGridSize(q)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.distribuisci()

    def keyPressEvent(self, e):
        # Lettere, numeri, Invio e spazio sono comandi del programma, non ricerche fra i nomi.
        if e.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown) or (e.key() == Qt.Key.Key_A and e.modifiers() == Qt.KeyboardModifier.ControlModifier):
            super().keyPressEvent(e)
        else:
            e.ignore()
