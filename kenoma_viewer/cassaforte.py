# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""La cassaforte cifrata. Il formato è lo stesso di Kenoma Viewer per Mac (versione 1) e non si cambia.

Cartella:  chiavi, chiavi.copia   la chiave maestra, chiusa due volte: con la password e con la chiave di recupero
           dati/<id>.vis          una foto; dati/<id>.<tipo> = dati di contorno (stelle, categorie)
           tolte/                 le foto tolte, finché non si svuota
Chiavi:    password -> PBKDF2-SHA512(giri, sale);  recupero -> HKDF-SHA256(sale);  ognuna chiude con AES-256-GCM la stessa chiave maestra casuale
Foto:      "VISCASS1", id (16), sale (32), poi blocchi: tipo (1), lunghezza (4, LE), testo cifrato + sigillo (16)
           tipo 0 = descrizione (una, all'inizio), 1 = dati (fino a 1 MiB), 2 = fine: SHA-256 (32) e lunghezza (8, LE)
           chiave = HKDF-SHA256(maestra, sale, "visore-foto-1" + id);  nonce = 4 zeri + numero del blocco (8, BE)
           dati autenticati = tipo + numero del blocco (8, BE)"""
import base64
import errno
import fcntl
import hashlib
import hmac
import json
import os
import secrets
import shutil
import stat
import struct
import threading
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MINIMO, SEGNO, BLOCCO = 12, b"VISCASS1", 1 << 20
LETTERE = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
EPOCA = 978307200   # il Mac conta i secondi dal 2001
NOME_RISERVA, SEGNO_RISERVA = "Copia di riserva della cassaforte", "RISERVA.txt"
GIRI_DI_PROVA = None   # solo per le prove: nel programma resta nullo

MOTIVI = {
    "corta": f"La password deve avere almeno {MINIMO} caratteri.",
    "segreto": "La password o la chiave non è giusta.",
    "usata": "La cassaforte è già aperta in un'altra finestra o programma.",
    "chiusa": "La cassaforte è chiusa.",
    "chiavi": "I file delle chiavi mancano o sono rovinati. Serve una copia della cassaforte.",
    "rovinata": "Questa foto è rovinata o è stata modificata.",
    "nuova": "Questa cassaforte è stata creata con una versione più nuova di Kenoma Viewer.",
    "nonfile": "Si possono aggiungere solo file normali.",
    "esiste": "In questo posto c'è già qualcosa con lo stesso nome.",
    "cambiata": "Il file è cambiato mentre lo leggevo. Riprova.",
    "interrotto": "Interrotto.",
    "pieno": "Il disco è pieno.",
    "manca": "La foto non c'è più.",
    "altra": "Qui c'è già la copia di un'altra cassaforte. Scegli un altro posto.",
    "copiarovinata": "La copia che c'è già ha i file delle chiavi rovinati. Scegli un altro posto: quella non la tocco.",
    "dentro": "La copia non può stare dentro la cassaforte stessa.",
    "sola": "Su questo disco si può solo leggere. Scegline un altro.",
}
LEGGIMI = ("Questa è una cassaforte di Kenoma Viewer. Le foto qui dentro sono cifrate.\nNon cancellare né rinominare i file: si apre solo con Kenoma Viewer, con la password o la chiave di recupero.\n"
           "Per un backup usa «Copia di riserva» in Kenoma Viewer.\n")
LEGGIMI_RISERVA = ("Questa è la copia di riserva di una cassaforte di Kenoma Viewer. Le foto sono cifrate.\nNon cancellare né rinominare i file qui dentro.\n"
                   "Per riportarla sul computer: in Kenoma Viewer apri la schermata Cassaforte, scegli «Ne ho già una…» oppure «Cerca…» e indica questa cartella.\n"
                   "Si apre con la password, o la chiave di recupero, che valeva il giorno della copia.\n")


class Guaio(Exception):
    def __init__(self, perche, detto=None):
        super().__init__(detto or MOTIVI.get(perche) or f"Il disco ha risposto con un errore: {perche}")
        self.perche = perche


def _guaio(e):
    if isinstance(e, Guaio):
        return e
    n = getattr(e, "errno", None)
    return Guaio({errno.ENOSPC: "pieno", errno.EDQUOT: "pieno", errno.ENOENT: "manca", errno.EROFS: "sola"}.get(n) or getattr(e, "strerror", None) or str(e))


@dataclass(frozen=True)
class Voce:
    id: str
    nome: str
    grandezza: int
    creata: float
    modificata: float
    aggiunta: float


@dataclass
class Riserva:
    cartella: str
    nuove: int = 0
    gia: int = 0
    riparate: int = 0
    spostate: int = 0
    conservate: int = 0
    rovinate: list = field(default_factory=list)


# --- Disco: ogni errore viene riferito, nessuno ignorato

def _tutto(fd, d):
    v = memoryview(d)
    while v:
        v = v[os.write(fd, v):]


def _pezzo(fd, n):
    """Legge `n` byte; meno solo se il file finisce."""
    v, i = [], 0
    while i < n:
        d = os.read(fd, n - i)
        if not d:
            break
        v.append(d)
        i += len(d)
    return v[0] if len(v) == 1 else b"".join(v)


def _fissa_cartella(c):
    try:
        fd = os.open(c, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _dimentica(fd):
    """La rilettura deve venire dal disco, non dalla memoria."""
    try:
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    except OSError:
        pass


def _nomina(a, b):
    """Dà a un file un nome solo se è libero. Dove i doppi nomi non esistono (exFAT, rete) si guarda prima."""
    try:
        os.link(a, b, follow_symlinks=False)
    except OSError as e:
        if e.errno == errno.EEXIST or os.path.lexists(b):
            raise FileExistsError(errno.EEXIST, "esiste", b) from None
        if e.errno == errno.ENOENT:
            raise
        os.rename(a, b)
    else:
        os.unlink(a)


def _nomina_cartella(a, b):
    if os.path.lexists(b):
        raise Guaio("esiste")
    os.rename(a, b)


def _butta(p):
    try:
        os.unlink(p)
    except OSError:
        pass


def _leggi(p):
    with open(p, "rb") as f:
        return f.read()


def _nuovo(p, d):
    """Scrive un file nuovo, leggibile solo da chi usa il programma."""
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        _tutto(fd, d)
        os.fsync(fd)
    finally:
        os.close(fd)


# --- Segreti

def nuova_chiave():
    """8 gruppi da 4, circa 158 bit. Senza O, I, L, zero e uno."""
    return " ".join("".join(secrets.choice(LETTERE) for _ in range(4)) for _ in range(8))


def pulita(s):
    """Toglie spazi, trattini e differenze fra maiuscole. Nullo se non può essere una chiave."""
    p = "".join(s.upper().split()).replace("-", "")
    return p if len(p) == 32 and all(c in LETTERE for c in p) else None


def normale(p):
    """Le lettere accentate si possono scrivere in due modi: qui diventano sempre uguali."""
    return unicodedata.normalize("NFC", p)


def _hkdf(k, sale, info):
    return hmac.new(hmac.new(sale or bytes(32), k, hashlib.sha256).digest(), info + b"\x01", hashlib.sha256).digest()


def _da_password(p, sale, giri):
    if not 1 <= giri <= 100_000_000 or not sale:
        raise Guaio("chiavi")
    return hashlib.pbkdf2_hmac("sha512", normale(p).encode("utf-8", "surrogatepass"), sale, giri, 32)


def _da_recupero(c, sale):
    p = pulita(c)
    if not p:
        raise Guaio("segreto")
    return _hkdf(p.encode(), sale, b"visore-recupero-1")


def _quanti_giri():
    """Quanti ne servono perché ogni tentativo costi circa mezzo secondo a questo PC. Mai meno di un milione."""
    if GIRI_DI_PROVA:
        return GIRI_DI_PROVA
    t = time.perf_counter()
    _da_password("misura", bytes(32), 200_000)
    return min(10_000_000, max(1_000_000, int(200_000 * 0.5 / max(time.perf_counter() - t, 0.001))))


def _contesto(q, id, sale, giri):
    return b"visore-chiavi-1|" + q.encode() + b"|" + id + struct.pack("<Q", giri) + sale


def _sigilla(m, k, c):
    n = os.urandom(12)
    return n + AESGCM(k).encrypt(n, m, c)


def _dissigilla(d, k, c):
    try:
        m = AESGCM(k).decrypt(d[:12], d[12:], c)
    except (InvalidTag, ValueError):
        raise Guaio("segreto") from None
    if len(m) != 32:
        raise Guaio("segreto")
    return m


def _apri_testata(t, password=None, recupero=None):
    if password is not None:
        return _dissigilla(t["conPassword"], _da_password(password, t["sale"], t["giri"]), _contesto("password", t["id"], t["sale"], t["giri"]))
    return _dissigilla(t["conRecupero"], _da_recupero(recupero, t["saleRecupero"]), _contesto("recupero", t["id"], t["saleRecupero"], 0))


def _metti_segreto(t, m, password=None, recupero=None):
    t = dict(t)
    if password is not None:
        if len(normale(password)) < MINIMO:
            raise Guaio("corta")
        t["sale"], t["giri"] = os.urandom(32), _quanti_giri()
        t["conPassword"] = _sigilla(m, _da_password(password, t["sale"], t["giri"]), _contesto("password", t["id"], t["sale"], t["giri"]))
    if recupero is not None:
        t["saleRecupero"] = os.urandom(32)
        t["conRecupero"] = _sigilla(m, _da_recupero(recupero, t["saleRecupero"]), _contesto("recupero", t["id"], t["saleRecupero"], 0))
    return t


# --- File delle chiavi

_BYTE = ("id", "sale", "conPassword", "saleRecupero", "conRecupero")


def _json(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).replace("/", "\\/").encode()   # scritto proprio come fa il Mac


def _impacca(t):
    d = _json({k: base64.b64encode(v).decode() if k in _BYTE else v for k, v in t.items()})
    return _json({"testata": base64.b64encode(d).decode(), "controllo": base64.b64encode(hashlib.sha256(d).digest()).decode()})


def _spacca(p):
    try:
        i = json.loads(_leggi(p))
        d = base64.b64decode(i["testata"])
        if hashlib.sha256(d).digest() != base64.b64decode(i["controllo"]):
            raise Guaio("chiavi")
        t = json.loads(d)
        if t["versione"] > 1:
            raise Guaio("nuova")
        t = {"versione": 1, "giri": int(t["giri"]), **{k: base64.b64decode(t[k]) for k in _BYTE}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Guaio("chiavi") from None
    if len(t["id"]) != 16:
        raise Guaio("chiavi")
    return t


def _testata(c):
    """La copia vale solo se il primo file è rovinato: altrimenti una vecchia password potrebbe restare buona."""
    try:
        return _spacca(os.path.join(c, "chiavi"))
    except Guaio as e:
        if e.perche != "chiavi":
            raise
        return _spacca(os.path.join(c, "chiavi.copia"))


def _scrivi_chiavi(d, c, nome):
    """Scrive a parte, rilegge, e solo allora sostituisce: c'è sempre un file delle chiavi valido."""
    p = os.path.join(c, ".prov-" + str(uuid.uuid4()).upper())
    try:
        _nuovo(p, d)
        if _leggi(p) != d:
            raise Guaio("chiavi")
        os.replace(p, os.path.join(c, nome))
    except BaseException:
        _butta(p)
        raise
    _fissa_cartella(c)


def _uguale(p, d):
    try:
        return _leggi(p) == d
    except OSError:
        return False


def _blocca(c):
    """Una sola finestra o programma alla volta. Se il PC si spegne, il blocco sparisce da solo."""
    try:
        fd = os.open(os.path.join(c, ".blocco"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    except OSError:
        return -1   # disco in sola lettura
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise Guaio("usata") from None
    except OSError:
        pass   # dischi di rete senza blocchi
    return fd


def esiste(c):
    return bool(c) and any(os.path.isfile(os.path.join(c, n)) for n in ("chiavi", "chiavi.copia"))


def e_riserva(c):
    return esiste(c) and os.path.exists(os.path.join(c, SEGNO_RISERVA))


def _impalca(p):
    os.mkdir(p, 0o700)
    for n in ("dati", "tolte"):
        os.mkdir(os.path.join(p, n), 0o700)


def crea(c, password, recupero):
    """Crea una cassaforte vuota. `recupero` è la chiave che la persona ha già messo al sicuro."""
    c = os.path.abspath(c)
    if os.path.lexists(c):
        raise Guaio("esiste")
    m = os.urandom(32)
    t = _metti_segreto({"versione": 1, "id": os.urandom(16)}, m, password, recupero)
    p = os.path.join(os.path.dirname(c), ".cassaforte-" + str(uuid.uuid4()).upper())
    try:
        _impalca(p)
        d = _impacca(t)
        for n in ("chiavi", "chiavi.copia"):
            _scrivi_chiavi(d, p, n)
        _nuovo(os.path.join(p, "LEGGIMI.txt"), LEGGIMI.encode())
        # Prima di consegnarla si controlla che si apra davvero in tutti e due i modi.
        r = _spacca(os.path.join(p, "chiavi"))
        if _apri_testata(r, password=password) != m or _apri_testata(r, recupero=recupero) != m:
            raise Guaio("chiavi")
        _nomina_cartella(p, c)
    except BaseException as e:
        shutil.rmtree(p, ignore_errors=True)
        raise _guaio(e) from None
    _fissa_cartella(os.path.dirname(c))
    return Cassaforte(c, m, t, _blocca(c))


def apri(c, password=None, recupero=None):
    c = os.path.abspath(c)
    t = _testata(c)
    b = _blocca(c)
    try:
        m = _apri_testata(t, password, recupero)
    except BaseException:
        if b >= 0:
            os.close(b)
        raise
    x = Cassaforte(c, m, t, b)
    d = _impacca(t)
    for n in ("chiavi", "chiavi.copia"):
        if not _uguale(os.path.join(c, n), d):
            try:
                _scrivi_chiavi(d, c, n)
            except (OSError, Guaio):
                pass
    x._spazza()
    return x


def _testo(id):
    return str(uuid.UUID(bytes=id)).upper()


def _numero(id):
    try:
        return uuid.UUID(id).bytes
    except (ValueError, AttributeError, TypeError):
        raise Guaio("manca") from None


def _foto(c):
    def buono(n):
        try:
            return n.endswith(".vis") and _testo(uuid.UUID(n[:-4]).bytes) == n[:-4]
        except ValueError:
            return False
    return {n for n in os.listdir(c) if buono(n)}


_mai = lambda: False


class Cassaforte:
    """Una cassaforte aperta. Finché è aperta la chiave maestra sta in memoria; `chiudi` la butta via."""

    def __init__(self, c, m, t, b):
        self.cartella, self._maestra, self._t, self._b, self._l = c, m, t, b, threading.Lock()
        self.dati, self.tolte = os.path.join(c, "dati"), os.path.join(c, "tolte")

    @property
    def aperta(self):
        return self._maestra is not None

    def chiudi(self):
        with self._l:
            self._maestra = None
            if self._b >= 0:
                os.close(self._b)   # così anche un disco esterno si può espellere
                self._b = -1

    def _chiave(self):
        m = self._maestra
        if m is None:
            raise Guaio("chiusa")
        return m

    def _spazza(self):
        """Toglie i resti cifrati di un'aggiunta interrotta. Mai le foto complete."""
        if self._b < 0:
            return
        for c in (self.cartella, self.dati):
            try:
                for n in os.listdir(c):
                    if n.startswith(".prov-"):
                        _butta(os.path.join(c, n))
            except OSError:
                pass

    def giusto(self, password=None, recupero=None):
        """Controlla un segreto senza cambiare nulla."""
        m = self._chiave()
        try:
            return hmac.compare_digest(_apri_testata(self._t, password, recupero), m)
        except Guaio:
            return False

    def cambia(self, password=None, recupero=None):
        """Le foto non si toccano: cambia solo come è chiusa la chiave maestra."""
        m = self._chiave()
        t = _metti_segreto(self._t, m, password, recupero)
        if _apri_testata(t, password, recupero) != m:
            raise Guaio("chiavi")
        d = _impacca(t)
        try:
            _scrivi_chiavi(d, self.cartella, "chiavi")
            self._t = t
            _scrivi_chiavi(d, self.cartella, "chiavi.copia")
        except OSError as e:
            raise _guaio(e) from None

    # --- Foto

    def _di_foto(self, id, sale):
        return AESGCM(_hkdf(self._chiave(), sale, b"visore-foto-1" + id))

    def _posto(self, id):
        return os.path.join(self.dati, _testo(_numero(id)) + ".vis")

    def aggiungi(self, p, ferma=_mai):
        """Cifra un file e lo aggiunge. L'originale viene solo letto. La foto entra solo dopo essere stata riaperta e trovata identica."""
        try:
            s = os.lstat(p)
            if not stat.S_ISREG(s.st_mode):
                raise Guaio("nonfile")
            nome = os.fsencode(os.path.basename(p)).decode("utf-8", "replace")
            d = {"nome": nome, "grandezza": s.st_size, "creata": s.st_mtime - EPOCA, "modificata": s.st_mtime - EPOCA, "aggiunta": time.time() - EPOCA}
            return self._aggiungi(p, d, ferma)
        except OSError as e:
            raise _guaio(e) from None

    def aggiungi_dati(self, dati, nome):
        """Come `aggiungi`, ma per una foto nata qui, che non è mai passata dal disco in chiaro."""
        try:
            o = os.memfd_create("kenoma", os.MFD_CLOEXEC)
            try:
                _tutto(o, dati)
                os.lseek(o, 0, os.SEEK_SET)
            except OSError:
                os.close(o)
                raise
            ora = time.time() - EPOCA
            return self._aggiungi(o, {"nome": nome, "grandezza": len(dati), "creata": ora, "modificata": ora, "aggiunta": ora}, _mai)
        except OSError as e:
            raise _guaio(e) from None

    def _aggiungi(self, origine, d, ferma):
        id, sale = os.urandom(16), os.urandom(32)
        k, nome = self._di_foto(id, sale), _testo(id)
        p, n, h, tot = os.path.join(self.dati, ".prov-" + nome), 0, hashlib.sha256(), 0
        o = origine if isinstance(origine, int) else os.open(origine, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            f = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
            try:
                def blocco(tipo, x):
                    nonlocal n
                    i = struct.pack(">Q", n)
                    _tutto(f, bytes([tipo]) + struct.pack("<I", len(x) + 16) + k.encrypt(bytes(4) + i, x, bytes([tipo]) + i))
                    n += 1
                _tutto(f, SEGNO + id + sale)
                j = json.dumps(d, ensure_ascii=False).encode()
                blocco(0, j + b" " * (-len(j) % 1024))   # spazi in fondo: la misura non svela la lunghezza del nome
                while True:
                    self._chiave()
                    if ferma():
                        raise Guaio("interrotto")
                    x = _pezzo(o, BLOCCO)
                    if not x:
                        break
                    h.update(x)
                    tot += len(x)
                    blocco(1, x)
                if tot != d["grandezza"]:
                    raise Guaio("cambiata")
                blocco(2, h.digest() + struct.pack("<Q", tot))
                os.fsync(f)
                _dimentica(f)
            finally:
                os.close(f)
            # Rilettura completa, confrontata byte per byte con l'originale.
            os.lseek(o, 0, os.SEEK_SET)

            def confronta(x):
                if ferma():
                    raise Guaio("interrotto")
                if _pezzo(o, len(x)) != x:
                    raise Guaio("cambiata")
            self._scorri(p, confronta)
            if os.read(o, 1):
                raise Guaio("cambiata")
            _nomina(p, os.path.join(self.dati, nome + ".vis"))
        except BaseException:
            _butta(p)
            raise
        finally:
            os.close(o)
        _fissa_cartella(self.dati)
        return self._voce(nome, d)

    @staticmethod
    def _voce(id, d):
        q = lambda k: None if d.get(k) is None else float(d[k]) + EPOCA
        return Voce(id, str(d["nome"]), int(d["grandezza"]), q("creata"), q("modificata"), float(d["aggiunta"]) + EPOCA)

    def _scorri(self, p, ogni=None):
        """Legge una foto cifrata controllando ogni blocco. Senza `ogni` si ferma alla descrizione. Restituisce (id, descrizione)."""
        try:
            fd = os.open(p, os.O_RDONLY | os.O_CLOEXEC)
        except OSError as e:
            raise _guaio(e) from None
        try:
            t = _pezzo(fd, 56)
            if len(t) != 56 or t[:8] != SEGNO:
                raise Guaio("rovinata")
            id, k = t[8:24], self._di_foto(t[8:24], t[24:56])
            n, d, h, tot = 0, None, hashlib.sha256(), 0
            while True:
                self._chiave()   # se nel frattempo si è chiusa, ci si ferma
                c = _pezzo(fd, 5)
                if len(c) != 5:
                    raise Guaio("rovinata")
                tipo, lungo = c[0], struct.unpack("<I", c[1:])[0]
                if not 16 <= lungo <= BLOCCO + 16 or (n > 0 if tipo == 0 else n == 0 or tipo > 2):
                    raise Guaio("rovinata")
                x, i = _pezzo(fd, lungo), struct.pack(">Q", n)
                if len(x) != lungo:
                    raise Guaio("rovinata")
                x = k.decrypt(bytes(4) + i, x, c[:1] + i)
                n += 1
                if tipo == 0:
                    d = json.loads(x)
                    self._voce("", d)   # se manca qualcosa è rovinata
                    if ogni is None:
                        return id, d
                elif tipo == 1:
                    h.update(x)
                    tot += len(x)
                    ogni(x)
                else:
                    if x != h.digest() + struct.pack("<Q", tot) or tot != d["grandezza"] or os.read(fd, 1):
                        raise Guaio("rovinata")
                    return id, d
        except (InvalidTag, ValueError, KeyError, TypeError, AttributeError):
            raise Guaio("rovinata") from None
        except OSError as e:
            raise _guaio(e) from None
        finally:
            os.close(fd)

    def elenco(self, tolte=False):
        """Le foto, dalla prima aggiunta, e i nomi dei file rovinati, che non fermano gli altri."""
        self._chiave()
        c = self.tolte if tolte else self.dati
        try:
            nomi = sorted(n for n in os.listdir(c) if n.endswith(".vis") and not n.startswith("."))
        except OSError as e:
            raise _guaio(e) from None

        def una(n):
            try:
                id, d = self._scorri(os.path.join(c, n))
                return self._voce(_testo(id), d) if _testo(id) + ".vis" == n else None
            except Guaio:
                return None
        with ThreadPoolExecutor(4) as e:
            v = list(e.map(una, nomi))
        self._chiave()   # chiusa a metà: non sono foto rovinate
        return sorted((x for x in v if x), key=lambda x: (x.aggiunta, x.id)), [n for n, x in zip(nomi, v) if x is None]

    def leggi(self, id):
        """La foto in memoria, per guardarla. Non passa mai dal disco in chiaro."""
        v = []
        x, _ = self._scorri(self._posto(id), v.append)
        if x != _numero(id):
            raise Guaio("rovinata")
        return b"".join(v)

    def ce(self, id):
        try:
            return os.path.exists(self._posto(id))
        except Guaio:
            return False

    def controlla(self, ferma=_mai):
        """Rilegge tutto da capo a fondo e dice quali foto sono rovinate."""
        v, male = self.elenco()
        for x in v:
            if ferma():
                raise Guaio("interrotto")
            try:
                self._scorri(self._posto(x.id), lambda _: None)
            except Guaio as e:
                if e.perche != "rovinata":
                    raise
                male.append(x.nome)
        return male

    def porta_fuori(self, id, c):
        """Rimette una foto, in chiaro, in una cartella normale. Non sovrascrive nulla e consegna il file solo se è integro."""
        p = os.path.join(c, ".visore-" + str(uuid.uuid4()).upper())
        try:
            f = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
            try:
                x, d = self._scorri(self._posto(id), lambda y: _tutto(f, y))
                if x != _numero(id):
                    raise Guaio("rovinata")
                os.fsync(f)
                try:
                    os.fchmod(f, 0o644)
                except OSError:
                    pass
            finally:
                os.close(f)
            v = self._voce("", d)
            if v.modificata is not None:
                try:
                    os.utime(p, (v.modificata, v.modificata))
                except (OSError, OverflowError, ValueError):
                    pass
            n = os.path.basename(v.nome.replace("\0", "")) or "foto"
            n = "foto" if n in (".", "..") else n
            b, e = os.path.splitext(n)
            while len(b.encode("utf-8", "replace")) + len(e.encode("utf-8", "replace")) > 240:
                b = b[:-1]
            for i in range(1, 100_000):
                u = os.path.join(c, b + (f" {i}" if i > 1 else "") + e)
                try:
                    _nomina(p, u)
                except FileExistsError:
                    continue
                _fissa_cartella(c)
                return u
            raise Guaio("esiste")
        except BaseException as e:
            _butta(p)
            raise (_guaio(e) if isinstance(e, OSError) else e) from None

    # --- Togliere

    def _sposta(self, id, a, b):
        self._chiave()
        n = os.path.basename(self._posto(id))
        try:
            _nomina(os.path.join(a, n), os.path.join(b, n))
        except OSError as e:
            raise _guaio(e) from None
        _fissa_cartella(a)
        _fissa_cartella(b)

    def togli(self, id):
        """Toglie una foto dall'elenco; resta recuperabile finché non si chiama `svuota_tolte`."""
        self._sposta(id, self.dati, self.tolte)

    def rimetti(self, id):
        self._sposta(id, self.tolte, self.dati)

    def svuota_tolte(self):
        """Definitivo: da chiamare solo dopo aver chiesto conferma."""
        for v in self.elenco(True)[0]:
            try:
                os.unlink(os.path.join(self.tolte, v.id + ".vis"))
                for n in os.listdir(self.dati):
                    if n.startswith(v.id + "."):
                        _butta(os.path.join(self.dati, n))
            except OSError as e:
                raise _guaio(e) from None

    # --- Dati di contorno (stelle, categorie): se si perdono, le foto restano

    def _accanto(self, id, tipo):
        n = _numero(id)
        if tipo == "vis" or not (tipo.isascii() and tipo.isalpha()):
            raise Guaio("manca")
        c = b"visore-contorno-1|" + tipo.encode() + b"|" + n
        return os.path.join(self.dati, f"{_testo(n)}.{tipo}"), _hkdf(self._chiave(), b"", c), c

    def metti(self, d, tipo, id):
        u, k, c = self._accanto(id, tipo)
        p = os.path.join(self.dati, ".prov-" + str(uuid.uuid4()).upper())
        try:
            _nuovo(p, _sigilla(d, k, c))
            os.replace(p, u)
        except OSError as e:
            _butta(p)
            raise _guaio(e) from None

    def prendi(self, tipo, id):
        u, k, c = self._accanto(id, tipo)
        try:
            d = _leggi(u)
            return AESGCM(k).decrypt(d[:12], d[12:], c)
        except (OSError, InvalidTag, ValueError):
            return None

    # --- Copia di riserva

    def _sana(self, p):
        try:
            return _testo(self._scorri(p, lambda _: None)[0]) + ".vis" == os.path.basename(p)
        except Guaio as e:
            if e.perche == "rovinata":
                return False
            raise

    def copia_riserva(self, dove, ferma=_mai, avanza=lambda i, n: None):
        """Copia o aggiorna, sempre cifrata, dentro `dove`. Dalla copia non si cancella mai niente: ciò che qui non c'è più, là finisce fra le tolte.
        Una foto buona della copia non viene mai sostituita, e ogni foto della copia viene riletta dal disco e decifrata."""
        try:
            return self._copia_riserva(dove, ferma, avanza)
        except OSError as e:
            raise _guaio(e) from None

    def _copia_riserva(self, dove, ferma, avanza):
        self._chiave()
        c = dove if e_riserva(dove) else os.path.join(dove, NOME_RISERVA)
        io, lei = os.path.realpath(self.cartella), os.path.realpath(c)
        if lei == io or lei.startswith(io + "/") or io.startswith(lei + "/"):
            raise Guaio("dentro")
        if os.path.lexists(c):
            if not e_riserva(c):
                raise Guaio("esiste")
            try:
                t = _testata(c)
            except Guaio as e:
                raise Guaio("copiarovinata") if e.perche == "chiavi" else e
            if t["id"] != self._t["id"]:
                raise Guaio("altra")
        else:
            # Nasce completa delle chiavi: anche se ci si ferma a metà, ciò che c'è si può aprire e riprendere.
            p = os.path.join(dove, ".cassaforte-" + str(uuid.uuid4()).upper())
            try:
                _impalca(p)
                for n in ("chiavi", "chiavi.copia"):
                    _scrivi_chiavi(_impacca(self._t), p, n)
                _nuovo(os.path.join(p, SEGNO_RISERVA), LEGGIMI_RISERVA.encode())
                _nomina_cartella(p, c)
            except BaseException:
                shutil.rmtree(p, ignore_errors=True)
                raise
            _fissa_cartella(dove)
        b = _blocca(c)
        try:
            return self._allinea(c, ferma, avanza)
        finally:
            if b >= 0:
                os.close(b)

    def _allinea(self, c, ferma, avanza):
        qui, la, r = (self.dati, self.tolte), (os.path.join(c, "dati"), os.path.join(c, "tolte")), Riserva(c)
        for u in la:
            for n in os.listdir(u):
                if n.startswith(".prov-"):
                    _butta(os.path.join(u, n))
        # Prima ogni foto al posto giusto, senza ricopiarla.
        mie, sue = [_foto(u) for u in qui], [_foto(u) for u in la]
        for i in (0, 1):
            for n in (sue[1 - i] & mie[i]) - sue[i]:
                _nomina(os.path.join(la[1 - i], n), os.path.join(la[i], n))
                sue[1 - i].discard(n)
                sue[i].add(n)
                r.spostate += 1
        for n in sue[0] - mie[0] - mie[1]:
            _nomina(os.path.join(la[0], n), os.path.join(la[1], n))
            sue[1].add(n)
        r.conservate = len(sue[1] - mie[0] - mie[1])
        tutte = [(i, n) for i in (0, 1) for n in sorted(mie[i])]
        avanza(0, len(tutte))
        for k, (i, n) in enumerate(tutte):
            if ferma():
                raise Guaio("interrotto")
            a, b = os.path.join(qui[i], n), os.path.join(la[i], n)
            cera = n in sue[i]
            if cera and self._sana(b):
                r.gia += 1
            else:
                try:
                    if self._sana(a):
                        self._travasa(a, b, ferma)
                        r.riparate, r.nuove = r.riparate + cera, r.nuove + (not cera)
                    else:
                        try:
                            r.rovinate.append(str(self._scorri(a)[1]["nome"]))
                        except Guaio:
                            r.rovinate.append(n)
                except Guaio as e:
                    if e.perche != "manca" or os.path.exists(a):   # tolta o eliminata proprio adesso: si passa oltre
                        raise
            avanza(k + 1, len(tutte))
        for n in os.listdir(self.dati):
            if n.startswith(".") or n.endswith(".vis"):
                continue
            try:
                d = _leggi(os.path.join(self.dati, n))
            except OSError:
                continue
            if not _uguale(os.path.join(la[0], n), d):
                p = os.path.join(la[0], ".prov-" + n)
                _butta(p)
                try:
                    _nuovo(p, d)
                    os.replace(p, os.path.join(la[0], n))
                except BaseException:
                    _butta(p)
                    raise
        for u in la:
            _fissa_cartella(u)
        # Per ultime le chiavi: così la copia segue anche un cambio di password.
        d = _impacca(self._t)
        for n in ("chiavi", "chiavi.copia"):
            if not _uguale(os.path.join(c, n), d):
                _scrivi_chiavi(d, c, n)
        self._chiave()
        return r

    def _travasa(self, a, b, ferma):
        """Copia un file già cifrato e lo consegna solo dopo averlo riletto dal disco di arrivo e decifrato."""
        p = os.path.join(os.path.dirname(b), ".prov-" + os.path.basename(b))
        _butta(p)
        try:
            with open(a, "rb") as o:
                f = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
                try:
                    while x := o.read(BLOCCO):
                        self._chiave()
                        if ferma():
                            raise Guaio("interrotto")
                        _tutto(f, x)
                    os.fsync(f)
                    _dimentica(f)
                finally:
                    os.close(f)
            try:
                buona = _testo(self._scorri(p, lambda _: None)[0]) + ".vis" == os.path.basename(b)
            except Guaio as e:
                if e.perche != "rovinata":
                    raise
                buona = False
            if not buona:
                raise Guaio("disco", "La foto appena scritta non si rilegge uguale. Il disco potrebbe essere guasto.")
            os.replace(p, b)
        except BaseException:
            _butta(p)
            raise


def ripristina(r, c):
    """Riporta una copia di riserva in una cartella nuova, file per file, confrontando ogni byte. La copia resta com'è."""
    if not e_riserva(r):
        raise Guaio("manca")
    if os.path.lexists(c):
        raise Guaio("esiste")
    p = os.path.join(os.path.dirname(os.path.abspath(c)), ".cassaforte-" + str(uuid.uuid4()).upper())
    try:
        _impalca(p)
        for d in ("", "dati", "tolte"):
            for n in os.listdir(os.path.join(r, d)):
                if n.startswith(".") or n == SEGNO_RISERVA or not d and n in ("dati", "tolte"):
                    continue
                h, k, b = hashlib.sha256(), hashlib.sha256(), os.path.join(p, d, n)
                with open(os.path.join(r, d, n), "rb") as x:
                    f = os.open(b, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
                    try:
                        while z := x.read(BLOCCO):
                            h.update(z)
                            _tutto(f, z)
                        os.fsync(f)
                        _dimentica(f)
                    finally:
                        os.close(f)
                with open(b, "rb") as x:
                    while z := x.read(BLOCCO):
                        k.update(z)
                if h.digest() != k.digest():
                    raise Guaio("disco", "Un file copiato non è uguale. Il disco potrebbe essere guasto.")
        if not os.path.exists(os.path.join(p, "LEGGIMI.txt")):
            _nuovo(os.path.join(p, "LEGGIMI.txt"), LEGGIMI.encode())
        _nomina_cartella(p, os.path.abspath(c))
    except BaseException as e:
        shutil.rmtree(p, ignore_errors=True)
        raise _guaio(e) from None
    _fissa_cartella(os.path.dirname(os.path.abspath(c)))
