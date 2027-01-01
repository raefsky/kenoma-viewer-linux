#!/bin/bash
# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
# Apre il programma installato dentro una vera sessione XFCE e ne fa le schermate.
set -u; U=${1:?cartella}; mkdir -p "$U"; F=$HOME/Immagini; python3 prove/immagini_finte.py "$F"
export DISPLAY=:7 LANG=C.UTF-8 NO_AT_BRIDGE=1; Xvfb :7 -screen 0 1366x768x24 >/dev/null 2>&1 & X=$!; sleep 1
mkdir -p "$HOME/.config"; echo 'XDG_PICTURES_DIR="$HOME/Immagini"' > "$HOME/.config/user-dirs.dirs"
dbus-run-session -- bash -c '
 xfce4-session >/dev/null 2>&1 & S=$!
 for i in $(seq 40); do pgrep -x xfwm4 >/dev/null && pgrep -x xfce4-panel >/dev/null && break; sleep 0.5; done; sleep 3
 kenoma-viewer "$1" 2>"$2/errori.txt" & P=$!
 for i in $(seq 40); do W=$(xdotool search --onlyvisible --name "Kenoma Viewer" 2>/dev/null | tail -1); [ -n "$W" ] && break; sleep 0.25; done
 sleep 3; scrot -o "$2/xfce-1-finestra.png"; xdotool getwindowname "$W"; xprop -id "$W" WM_CLASS
 xdotool key i; sleep 2; scrot -o "$2/xfce-2-informazioni.png"
 xdotool key ctrl+k; sleep 1; scrot -o "$2/xfce-3-colori.png"; xdotool key Escape; sleep 0.5
 xdotool key Return; sleep 2; scrot -o "$2/xfce-4-intero.png"; xdotool key Right; sleep 1.5; scrot -o "$2/xfce-5-successiva.png"; xdotool key Escape; sleep 1.5; scrot -o "$2/xfce-6-tornato.png"
 xdotool key f; sleep 1; scrot -o "$2/xfce-8-filtri.png"; xdotool key Escape; sleep 0.5; xdotool key c; sleep 2.5; scrot -o "$2/xfce-9-confronto.png"; xdotool key Escape; sleep 1; xdotool key s; sleep 2; scrot -o "$2/xfce-10-titolo.png"; sleep 4; scrot -o "$2/xfce-11-slideshow.png"; xdotool key Escape; sleep 1.5
 xdotool key ctrl+j; sleep 1.5; scrot -o "$2/xfce-12-cassaforte.png"; xdotool key n; sleep 1; scrot -o "$2/xfce-13-coperto.png"; xdotool key Return; sleep 1
 xdotool key ctrl+q; sleep 1.5; kill -0 $P 2>/dev/null && { echo "NO: non si chiude"; exit 1; }
 kenoma-viewer "$1" 2>>"$2/errori.txt" & P=$!; sleep 4
 xdotool key ctrl+o; sleep 2; scrot -o "$2/xfce-17-apri.png"; xdotool key Escape; sleep 1.5; kill -0 $P || { echo "NO: cade aprendo una cartella"; exit 1; }
 xdotool key r; sleep 2.5; scrot -o "$2/xfce-14-ritocco.png"; xdotool key r; sleep 1; scrot -o "$2/xfce-18-girata.png"; xdotool key ctrl+z; sleep 1; scrot -o "$2/xfce-19-annullata.png"; xdotool key Escape; sleep 1; xdotool key ctrl+p; sleep 2.5; scrot -o "$2/xfce-15-stampa.png"; xdotool key Escape; sleep 1; xdotool key l; sleep 1; scrot -o "$2/xfce-16-serie.png"; xdotool key Escape; sleep 0.5
 xdotool key ctrl+q; sleep 1.5; kill -0 $P 2>/dev/null && { echo "NO: non si chiude"; exit 1; }
 kenoma-viewer "$1" 2>>"$2/errori.txt" & P=$!; sleep 4
 xdotool key Delete; sleep 1; scrot -o "$2/xfce-7-cestino.png"; xdotool key Escape; sleep 0.5
 kill -0 $P && echo "ancora in funzione"; xdotool key ctrl+q; sleep 2; kill -0 $P 2>/dev/null && { echo "NO: non si chiude"; exit 1; }; echo "chiuso bene"; kill $S
' _ "$F" "$U"; R=$?; kill $X; echo "--- messaggi"; cat "$U/errori.txt"; grep -q Traceback "$U/errori.txt" && R=1; exit $R
