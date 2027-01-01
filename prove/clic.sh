#!/bin/bash
# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
# Una parte delle prove con clic veri: una sessione XFCE tutta sua. Uso: clic.sh <parte> <cartella delle schermate>
set -u; N=$1; export USCITA=$2/clic$N; mkdir -p "$USCITA"; export HOME=$HOME/casa$N; mkdir -p "$HOME/.config"; echo 'XDG_PICTURES_DIR="$HOME/Immagini"' > "$HOME/.config/user-dirs.dirs"
unset XDG_RUNTIME_DIR; export DISPLAY=:2$N LANG=C.UTF-8 LANGUAGE=it NO_AT_BRIDGE=1; Xvfb "$DISPLAY" -screen 0 1366x768x24 >/dev/null 2>&1 & X=$!; sleep 1
cd "$(dirname "$0")"; export PARTE=$N
dbus-run-session -- bash -c '
 xfce4-session >/dev/null 2>&1 & S=$!
 for i in $(seq 60); do pgrep -u "$(id -u)" -x xfwm4 >/dev/null && xdotool search --class xfce4-panel >/dev/null 2>&1 && break; sleep 0.5; done; sleep 3
 [ $PARTE = 1 ] && export KENOMA_GL=1; python3 -B clic$PARTE.py; kill $S 2>/dev/null'
kill $X
