import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

BASE = "https://www.infocasas.com.bo/venta/{tipo}/santa-cruz"
PAUSA = 5
PAGINAS_POR_TIPO = 10
SALIDA = Path(__file__).resolve().parents[1] / "data/raw/muestra_nivel1.csv"
CAMPOS = [
    "id", "m2", "m2Built", "m2Terrain", "bedrooms", "bathrooms", "garage",
    "construction_year", "latitude", "longitude", "created_at", "updated_at",
    "condominium", "isProject", "isProjectUnit", "price_amount_usd", "hidePrice",
]


def leer_pagina(sesion, tipo, pagina):
    url = BASE.format(tipo=tipo) + (f"/pagina{pagina}" if pagina > 1 else "")
    r = sesion.get(url, timeout=30)
    r.raise_for_status()
    m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
    if not m:
        raise RuntimeError(f"La página cambió de formato: {url}")
    res = json.loads(m[1])["props"]["pageProps"]["fetchResult"]["searchFast"]
    actual = res["paginatorInfo"]["currentPage"]
    if actual != pagina:
        raise RuntimeError(f"Pedí la página {pagina} y llegó la {actual}: {url}")
    return res


def extraer(aviso, tipo, pagina):
    fila = {c: aviso.get(c) for c in CAMPOS}
    ficha = {f["field"]: f["value"] for f in aviso.get("technicalSheet") or []}
    zonas = (aviso.get("locations") or {}).get("neighbourhood") or []
    precio = aviso.get("price") or {}
    fila.update(
        busqueda=tipo,
        pagina=pagina,
        tipo=(aviso.get("property_type") or {}).get("name"),
        operacion=(aviso.get("operation_type") or {}).get("name"),
        precio=precio.get("amount"),
        moneda=(precio.get("currency") or {}).get("name"),
        zona=zonas[0]["name"] if zonas else None,
        zona_ficha=ficha.get("neighborhood_name"),
        estado=ficha.get("construction_state_name"),
        piso=ficha.get("floor"),
        n_comodidades=len(aviso.get("facilities") or []),
        tiene_proyecto=bool(aviso.get("project")),
        fecha_extraccion=date.today().isoformat(),
    )
    return fila


def elegir_paginas(ultima, n):
    return sorted({round(1 + i * (ultima - 1) / (n - 1)) for i in range(n)})


def main():
    sesion = requests.Session()
    sesion.headers["User-Agent"] = "proyecto-academico-ml/1.0"
    filas, totales = [], {}
    for tipo in ("casas", "departamentos"):
        res = leer_pagina(sesion, tipo, 1)
        info = res["paginatorInfo"]
        totales[tipo] = info["total"]
        for p in elegir_paginas(info["lastPage"], PAGINAS_POR_TIPO):
            if p > 1:
                time.sleep(PAUSA)
                res = leer_pagina(sesion, tipo, p)
            filas += [extraer(a, tipo, p) for a in res["data"]]
            print(f"{tipo} página {p}: {len(res['data'])} avisos", flush=True)
        time.sleep(PAUSA)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(filas).to_csv(SALIDA, index=False)
    SALIDA.with_suffix(".json").write_text(json.dumps(totales))
    print(f"Guardado: {SALIDA} ({len(filas)} filas) | totales: {totales}")


if __name__ == "__main__":
    main()
