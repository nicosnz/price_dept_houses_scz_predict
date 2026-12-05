import time
from pathlib import Path

import pandas as pd
import requests

from dolar import etiquetar
from infocasas import PAUSA, extraer, leer_pagina

RAW = Path(__file__).resolve().parents[1] / "data/raw"
PAGINAS = RAW / "paginas"


def con_reintento(sesion, tipo, p):
    for intento in range(4):
        try:
            return leer_pagina(sesion, tipo, p)
        except (requests.ConnectionError, requests.Timeout) as e:
            error = e
        except requests.HTTPError as e:
            if e.response.status_code < 500:
                raise
            error = e
        print(f"reintento {tipo} {p}: {type(error).__name__}", flush=True)
        time.sleep(20 * (intento + 1))
    raise error


def main():
    PAGINAS.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers["User-Agent"] = "proyecto-academico-ml/1.0"
    for tipo in ("casas", "departamentos"):
        ultima = con_reintento(s, tipo, 1)["paginatorInfo"]["lastPage"]
        for p in range(1, ultima + 1):
            destino = PAGINAS / f"{tipo}_{p:03d}.csv"
            if destino.exists():
                continue
            time.sleep(PAUSA)
            filas = []
            for a in con_reintento(s, tipo, p)["data"]:
                f = extraer(a, tipo, p)
                f["dolar"] = etiquetar(a.get("description"))
                filas.append(f)
            tmp = destino.with_suffix(".tmp")
            pd.DataFrame(filas).to_csv(tmp, index=False)
            tmp.rename(destino)
            if p % 20 == 0 or p == ultima:
                print(f"{tipo} {p}/{ultima}", flush=True)
    d = pd.concat([pd.read_csv(f) for f in sorted(PAGINAS.glob("*.csv"))], ignore_index=True)
    d.to_csv(RAW / "completo.csv", index=False)
    print(f"Filas: {len(d)} | IDs distintos: {d.id.nunique()}")


if __name__ == "__main__":
    main()
