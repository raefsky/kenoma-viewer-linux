#!/usr/bin/env python3
# Kenoma Viewer per Linux
# Copyright (C) 2026-2027 Roberto Lanza (FreeDooMInd Studios)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lettore indipendente della cassaforte: scritto dal formato, senza usare il codice di Visore (solo la libreria di base).
Serve alle prove, per dimostrare che il formato e' quello descritto. Lento. Uso: apri-cassaforte.py CARTELLA password|recupero < segreto
Stampa per ogni foto: id, nome, SHA-256 del contenuto."""
import sys, json, hashlib, hmac, base64, struct, unicodedata, pathlib
def tabelle():
    S=[0]*256; p=q=1
    while True:
        p=p^((p<<1)&255)^(0x1b if p&128 else 0)
        q^=q<<1; q^=q<<2; q^=q<<4; q&=255
        if q&128: q^=9
        S[p]=q^(q<<1|q>>7)&255^(q<<2|q>>6)&255^(q<<3|q>>5)&255^(q<<4|q>>4)&255^0x63
        if p==1: break
    S[0]=0x63; return S
S=tabelle()
def x2(a): return (a<<1)&255^(0x1b if a&128 else 0)
def espandi(k):
    w=[list(k[i:i+4]) for i in range(0,32,4)]; rc=1
    for i in range(8,60):
        t=list(w[i-1])
        if i%8==0: t=[S[b] for b in t[1:]+t[:1]]; t[0]^=rc; rc=x2(rc)
        elif i%8==4: t=[S[b] for b in t]
        w.append([a^b for a,b in zip(w[i-8],t)])
    return [sum(w[i:i+4],[]) for i in range(0,60,4)]
def aes(rk,b):
    s=[a^c for a,c in zip(b,rk[0])]
    for r in range(1,15):
        s=[S[s[(i+4*(i%4))%16]] for i in range(16)]
        if r<14:
            o=[]
            for c in range(0,16,4):
                a=s[c:c+4]; t=a[0]^a[1]^a[2]^a[3]
                o+=[a[i]^t^x2(a[i]^a[(i+1)%4]) for i in range(4)]
            s=o
        s=[a^c for a,c in zip(s,rk[r])]
    return bytes(s)
def gf(x,y):
    z=0
    for i in range(127,-1,-1):
        if x>>i&1: z^=y
        y=y>>1^(0xe1<<120 if y&1 else 0)
    return z
def gcm(k,n,c,tag,aad):
    rk=espandi(k); H=int.from_bytes(aes(rk,bytes(16)),'big'); J=n+b'\0\0\0\1'; g=0
    pad=lambda d:d+bytes(-len(d)%16)
    d=pad(aad)+pad(c)+struct.pack('>QQ',len(aad)*8,len(c)*8)
    for i in range(0,len(d),16): g=gf(g^int.from_bytes(d[i:i+16],'big'),H)
    if not hmac.compare_digest(bytes(a^b for a,b in zip(g.to_bytes(16,'big'),aes(rk,J))),tag): raise ValueError('sigillo non valido')
    return b''.join(bytes(a^b for a,b in zip(c[i:i+16],aes(rk,n+struct.pack('>I',2+i//16)))) for i in range(0,len(c),16))
def hkdf(k,sale,info): return hmac.new(hmac.new(sale or bytes(32),k,hashlib.sha256).digest(),info+b'\1',hashlib.sha256).digest()
def unito(d,k,a): return gcm(k,d[:12],d[12:-16],d[-16:],a)
# controllo dell'AES-GCM con un caso ufficiale (NIST, caso 14)
assert gcm(bytes(32),bytes(12),bytes.fromhex('cea7403d4d606b6e074ec5d3baf39d18'),bytes.fromhex('d0d1c8a799996bf0265b98b5d48ab919'),b'')==bytes(16)
c=pathlib.Path(sys.argv[1]); segreto=sys.stdin.read().rstrip('\n')
i=json.loads((c/'chiavi').read_text()); t=base64.b64decode(i['testata']); assert hashlib.sha256(t).digest()==base64.b64decode(i['controllo'])
t=json.loads(t); b=lambda n:base64.b64decode(t[n])
if sys.argv[2]=='password':
    k=hashlib.pbkdf2_hmac('sha512',unicodedata.normalize('NFC',segreto).encode(),b('sale'),t['giri'],32); a=b'visore-chiavi-1|password|'+b('id')+struct.pack('<Q',t['giri'])+b('sale'); m=unito(b('conPassword'),k,a)
else:
    k=hkdf(''.join(segreto.split()).encode(),b('saleRecupero'),b'visore-recupero-1'); a=b'visore-chiavi-1|recupero|'+b('id')+struct.pack('<Q',0)+b('saleRecupero'); m=unito(b('conRecupero'),k,a)
for f in sorted((c/'dati').glob('*.vis')):
    d=f.read_bytes(); assert d[:8]==b'VISCASS1'; idf=d[8:24]; k=hkdf(m,d[24:56],b'visore-foto-1'+idf); p=56; n=0; h=hashlib.sha256(); nome=None
    while p<len(d):
        tipo,l=d[p],struct.unpack('<I',d[p+1:p+5])[0]; x=d[p+5:p+5+l]; p+=5+l
        y=gcm(k,bytes(4)+struct.pack('>Q',n),x[:-16],x[-16:],bytes([tipo])+struct.pack('>Q',n)); n+=1
        if tipo==0: nome=json.loads(y)['nome']
        elif tipo==1: h.update(y)
        else: assert y[:32]==h.digest() and p==len(d)
    print(idf.hex(),h.hexdigest(),nome)
