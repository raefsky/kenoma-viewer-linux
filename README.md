# Kenoma Viewer per Linux

Visualizzatore di foto per Debian e derivate, scritto in Python con Qt 6. Funziona senza rete.

- Costruire il pacchetto: `./costruisci-deb.sh` (il risultato va in `uscita/`)
- Installarlo: `sudo apt install ./uscita/kenoma-viewer_*_all.deb`
- Prove: `xvfb-run python3 prove/prove.py`, con il pacchetto installato
