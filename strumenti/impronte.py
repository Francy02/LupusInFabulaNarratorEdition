"""Scrive public/impronte.json: l'impronta di voci, musica, suoni e immagini, pubblicata accanto a loro su GitHub Pages.
   python strumenti/impronte.py
Ogni server la confronta con i propri file e manda i telefoni a prendere da GitHub soltanto quelli identici (vedi DEPOSITO in server.py).
Va rilanciato dopo aver cambiato uno di quei file: le prove controllano che sia aggiornata."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server import PUB, impronte

if __name__ == '__main__':
    t = impronte()
    (PUB / 'impronte.json').write_bytes((json.dumps(t, indent=0, ensure_ascii=False) + '\n').encode('utf8'))
    print(len(t), 'file')
