"""La partita al sicuro sui telefoni. Il server gratuito può essere riavviato in qualsiasi momento e non ha un disco che resti:
perciò dopo ogni mossa manda a tutti i telefoni una copia cifrata della partita. Se il server riparte da zero, il primo telefono
che si ricollega gliela restituisce e si riprende da dove si era. La copia è cifrata e firmata: nessuno può leggere i ruoli né ritoccarla."""
import base64, hashlib, hmac, json, os, secrets, zlib
from pathlib import Path

EPOCA = 2  # alzarla di uno, e pubblicare, annulla tutte le partite in corso: le copie rimaste sui telefoni non valgono più

def _chiave():
    seme = os.environ.get('SEGRETO') or os.environ.get('RENDER_SERVICE_ID')  # la stessa a ogni riavvio, e mai scritta nel codice
    if not seme and not os.environ.get('RENDER'):  # sul computer di casa: un file tutto suo
        f = Path(__file__).resolve().parent / '.segreto'
        if not f.exists(): f.write_text(secrets.token_hex(32))
        seme = f.read_text().strip()
    return hashlib.sha256((f'lupus-in-fabula|{EPOCA}|' + (seme or secrets.token_hex(32))).encode()).digest()
CHIAVE = _chiave()

def _maschera(sale, n):
    k = hmac.new(CHIAVE, b'cifra' + sale, hashlib.sha256).digest()
    return b''.join(hmac.new(k, i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range(n // 32 + 1))[:n]
def _xor(a, b): return (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).to_bytes(len(a), 'big')
def _firma(b): return hmac.new(CHIAVE, b'firma' + b, hashlib.sha256).digest()

def chiudi(stato):
    dati = zlib.compress(json.dumps(stato, ensure_ascii=False, separators=(',', ':')).encode(), 9)
    dati += bytes(-len(dati) % 256)  # lunghezze tonde: nemmeno la misura racconta qualcosa
    sale = secrets.token_bytes(16); corpo = sale + _xor(dati, _maschera(sale, len(dati)))
    return base64.b64encode(corpo + _firma(corpo)).decode()

def apri(testo):
    """Lo stato salvato, oppure None se la copia non è nostra o è rovinata."""
    try:
        b = base64.b64decode(testo, validate=True); corpo, firma = b[:-32], b[-32:]
        if len(corpo) < 17 or not hmac.compare_digest(firma, _firma(corpo)): return None
        z = zlib.decompressobj(); return json.loads(z.decompress(_xor(corpo[16:], _maschera(corpo[:16], len(corpo) - 16)), 1_000_000))
    except (ValueError, TypeError, zlib.error):
        return None
