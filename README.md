# Kenoma Viewer per Linux

Visualizzatore di foto per Debian e derivate, scritto in Python con Qt 6. Funziona senza rete.

Serve Debian 12, Ubuntu 24.04, Mint 22 o LMDE 6, oppure una versione più recente. Ubuntu 22.04 non ha i pacchetti di Qt 6 per Python.

- Costruire il pacchetto: `./costruisci-deb.sh` (il risultato va in `uscita/`)
- Installarlo: `sudo apt install ./uscita/kenoma-viewer_*_all.deb`
- Prove, con il pacchetto installato: `xvfb-run python3 prove/prove.py`, poi `prove2.py` (categorie, confronto, doppioni, slideshow) e, dentro `dbus-run-session`, `prove3.py` (privacy e cassaforte). `prove4.py` prova ritocco, lavori in serie, stampa e video

## Privacy

- «Nascondi» (tasto N) copre tutto e chiude la cassaforte e le cartelle private.
- Le cartelle private sono un blocco semplice: vale solo dentro il programma. Dal gestore dei file le foto si vedono ancora.
- La cassaforte cifra davvero le foto. Il formato è lo stesso della versione per Mac ed è descritto in cima a `kenoma_viewer/cassaforte.py`; `prove/apri-cassaforte.py` lo legge senza usare il codice del programma.
- `prove/cassa-del-mac` è una cassaforte finta, fatta con la versione per Mac: contiene solo disegni di prova.
