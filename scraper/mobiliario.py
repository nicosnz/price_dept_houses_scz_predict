import json
import random
import re
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

SITEMAP = "https://mobiliario.app/sitemap.xml"
PAUSA = 5
RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "data/raw/mobiliario/muestra.csv"
CAMPOS = ["id", "transaction_type", "property_category", "listing_model", "city", "neighborhood",
          "price_amount", "price_currency", "price_view_usd", "area_sqm", "published_at", "created_at",
          "rental_mode", "price_period", "is_featured"]


def payload(html):
    partes = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    return "".join(json.loads('"' + p + '"') for p in partes)


def objetos_aviso(texto):
    dec, vistos = json.JSONDecoder(), {}
    for m in re.finditer(r'\{"id":"([0-9a-f-]{36})"', texto):
        if m[1] in vistos:
            continue
        try:
            o, _ = dec.raw_decode(texto, m.start())
        except json.JSONDecodeError:
            continue
        if "transaction_type" in o:
            vistos[m[1]] = o
    return list(vistos.values())


def fila_aviso(o, pagina):
    fila = {c: o.get(c) for c in CAMPOS}
    loc = o.get("location") or {}
    fila["lat"], fila["lng"] = loc.get("lat"), loc.get("lng")
    fila["atributos"] = json.dumps(o.get("attributes") or {}, ensure_ascii=False, sort_keys=True)
    fila["claves_aviso"] = "|".join(sorted(k for k in o if "photo" not in k))
    fila["pagina"] = pagina
    fila["fecha_extraccion"] = date.today().isoformat()
    return fila


def portal_origen(html):
    fuente = re.search(r'"source":\{"name":"([^"]*)"', payload(html))
    return fuente[1] if fuente else None


def ids_sitemap(sesion):
    xml = sesion.get(SITEMAP, timeout=60).text
    return re.findall(r"<loc>https://mobiliario\.app/listings/([0-9a-f-]{36})</loc>", xml)


def paginas_busqueda(sesion):
    xml = sesion.get(SITEMAP, timeout=60).text
    return [u for u in re.findall(r"<loc>(.*?)</loc>", xml)
            if re.search(r"/comprar/(casas|departamentos)/santa-cruz(/|$)", u)]


def main():
    s = requests.Session()
    s.headers["User-Agent"] = "proyecto-academico-ml/1.0"
    urls = paginas_busqueda(s)
    print(f"Páginas de búsqueda de Santa Cruz: {len(urls)}", flush=True)
    filas = []
    for u in urls:
        time.sleep(PAUSA)
        r = s.get(u, timeout=60)
        if r.status_code in (403, 429):
            sys.exit(f"BLOQUEO {r.status_code}")
        avisos = objetos_aviso(payload(r.text)) if r.ok else []
        filas += [fila_aviso(o, u.split("/comprar/")[1]) for o in avisos]
        print(f"{u.split('/comprar/')[1]}: {len(avisos)}", flush=True)
    d = pd.DataFrame(filas)
    print("filas", len(d), "| avisos distintos", d.id.nunique())
    d = d.drop_duplicates("id")

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    ventas = d[d.transaction_type == "sale"].sample(min(n, len(d)), random_state=42)
    portal = {}
    for uid in ventas.id:
        time.sleep(PAUSA)
        try:
            r = s.get(f"https://mobiliario.app/listings/{uid}", timeout=60)
        except requests.RequestException:
            continue
        if r.status_code in (403, 429):
            break
        portal[uid] = portal_origen(r.text) if r.ok else None
    d["portal_origen"] = d.id.map(portal)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(SALIDA, index=False)
    print("Guardado:", SALIDA, len(d))


if __name__ == "__main__":
    main()
