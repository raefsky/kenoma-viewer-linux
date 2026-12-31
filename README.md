# Kenoma Viewer per Linux

Visualizzatore di foto per Debian e derivate, scritto in Python con Qt 6. Funziona senza rete.

Serve Debian 12, Ubuntu 24.04, Mint 22 o LMDE 6, oppure una versione più recente. Ubuntu 22.04 non ha i pacchetti di Qt 6 per Python.

- Costruire il pacchetto: `./costruisci-deb.sh` (il risultato va in `uscita/`)
- Installarlo: `sudo apt install ./uscita/kenoma-viewer_*_all.deb`
- Prove: `xvfb-run python3 prove/prove.py`, con il pacchetto installato
