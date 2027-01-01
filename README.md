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
- Il programma non usa la rete: non invia dati a nessuno e non cerca aggiornamenti da solo.

### Avvertenza sulla cassaforte

La cassaforte cifra le foto con algoritmi e librerie standard, ma nessun programma puo' garantire sicurezza assoluta. Il programma e' fornito senza alcuna garanzia, come dice la licenza. Conserva sempre la password e la chiave di recupero: senza di esse le foto cifrate non si possono aprire, neppure dall'autore. Tieni una copia di riserva delle foto importanti.

### Avviso sulla cifratura

Questo programma include funzioni di cifratura, fornite dalla libreria standard `cryptography`. In alcuni paesi l'uso, l'importazione o l'esportazione di software con cifratura può essere soggetto a regole o restrizioni. Chi scarica o usa il programma è responsabile del rispetto delle leggi del proprio paese.

## Licenza

Il codice e' software libero, sotto **GNU GPL versione 3 o successiva**: vedi il file `LICENSE`. Logo, fenice, icone e sfondi hanno diritti riservati (vedi `NOTICE`).

Le librerie usate e le loro licenze sono elencate in `NOTICE`: PyQt6, mutagen, cryptography, Pillow, NumPy e PyGObject.

## Marchi

Tutti i marchi citati appartengono ai rispettivi proprietari. Kenoma Viewer e' ispirato ai visualizzatori veloci di immagini, ma non e' affiliato ad alcuno di essi e non usa loro codice, icone o testi.
