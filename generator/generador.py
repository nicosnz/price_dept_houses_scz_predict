import argparse
import json
import math
import random
import time
from pathlib import Path

import httpx
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
COLUMNAS = ["tipo", "zona", "m2Built", "m2Terrain", "bedrooms", "bathrooms", "garage", "n_comodidades",
            "condominium", "latitude", "longitude", "created_at", "estado", "dolar"]
ENTEROS = ("bedrooms", "bathrooms", "garage", "n_comodidades")
DEMO = RAIZ / "data/processed/demo.csv"
REFERENCIA = RAIZ / "models/modelo_v1_referencia.json"
_zonas = None


def aviso_ficticio(rng, n):
    global _zonas
    if _zonas is None:
        _zonas = {z: v for z, v in json.loads(REFERENCIA.read_text())["zonas"].items() if v["avisos"] >= 20}
    zona = rng.choices(list(_zonas), [v["avisos"] for v in _zonas.values()])[0]
    centro = _zonas[zona]
    if rng.random() < 0.45:
        m2 = round(min(250, max(32, 75 * math.exp(rng.gauss(0, 0.35)))))
        dorm = 1 if m2 < 60 else 2 if m2 < 110 else 3
        d = dict(tipo="Departamento", m2Built=float(m2), m2Terrain=None, bedrooms=dorm,
                 bathrooms=max(1, dorm - rng.randint(0, 1)), garage=rng.randint(0, 2), condominium=True)
    else:
        m2 = round(min(700, max(90, 240 * math.exp(rng.gauss(0, 0.4)))))
        dorm = min(5, max(2, round(m2 / 75)))
        d = dict(tipo="Casa", m2Built=float(m2), m2Terrain=float(round(m2 * rng.uniform(1.2, 2.4))), bedrooms=dorm,
                 bathrooms=min(3, dorm), garage=rng.randint(1, 3), condominium=rng.random() < 0.4)
    d.update(zona=zona, latitude=centro["latitude"] + rng.gauss(0, 0.008), longitude=centro["longitude"] + rng.gauss(0, 0.008),
             n_comodidades=rng.randint(2, 8), estado="Excelente estado",
             dolar=rng.choice(["no_dice", "no_dice", "oficial", "paralelo"]),
             created_at=f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}", id_aviso=f"ficticio-{n}")
    return d


def precio_ficticio(estimado, rng):
    return float(round(estimado * math.exp(rng.gauss(0, 0.26)) / 500) * 500)


def a_json(fila):
    d = {}
    for c in COLUMNAS:
        v = fila[c]
        d[c] = None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)
    for c in ENTEROS:
        if d[c] is not None:
            d[c] = int(d[c])
    d["id_aviso"] = str(fila["id"])
    d["precio_publicado"] = float(fila["precio"])
    return d


def atipico(d, rng):
    casos = ["coma_perdida", "zona_nueva", "fuera_de_ciudad", "mansion"]
    caso = rng.choice(casos + (["precio_x5", "precio_div5"] if d.get("precio_publicado") else []))
    if caso == "precio_x5":
        d["precio_publicado"] *= 5
    elif caso == "precio_div5":
        d["precio_publicado"] /= 5
    elif caso == "coma_perdida":
        d["m2Built"] *= 10
    elif caso == "zona_nueva":
        d["zona"] = "Zona nueva"
    elif caso == "fuera_de_ciudad":
        d["latitude"], d["longitude"] = -16.5, -68.15
    else:
        d.update(m2Built=3500.0, bedrooms=9, bathrooms=8, precio_publicado=6_000_000.0)
    d["id_aviso"] += f"-{caso}"
    return d


def faltante(d, rng):
    if rng.random() < 0.25:
        quitar = rng.choice(["m2Built", "bedrooms", "tipo"])
        d.pop(quitar)
        d["id_aviso"] += f"-sin_{quitar}"
    else:
        for c in rng.sample(["latitude", "m2Terrain", "estado", "garage", "dolar", "precio_publicado"], 2):
            d[c] = None
            if c == "latitude":
                d["longitude"] = None
        d["id_aviso"] += "-incompleto"
    return d


def preparar(d, escenario, n, rng, a):
    if escenario == "mixto":
        escenario = rng.choice(["atipicos", "faltantes"]) if rng.random() < a.prob else "normal"
    elif escenario in ("atipicos", "faltantes") and rng.random() >= a.prob:
        return d
    if escenario == "atipicos":
        return atipico(d, rng)
    if escenario == "faltantes":
        return faltante(d, rng)
    if escenario == "deriva" and d.get("precio_publicado"):
        d["precio_publicado"] *= (1 + a.deriva / 100) ** n
        d["id_aviso"] += f"-deriva{n}"
    return d


def enviar(cliente, url, aviso, intentos=5):
    for k in range(intentos):
        try:
            return cliente.post(url, json=aviso, timeout=10)
        except httpx.HTTPError as e:
            espera = 2 ** k
            print(f"  API no disponible ({type(e).__name__}); reintento en {espera} s", flush=True)
            time.sleep(espera)
    return None


def mostrar(i, aviso, r):
    if r is None:
        print(f"[{i}] no se pudo enviar el aviso {aviso.get('id_aviso')}", flush=True)
    elif r.status_code == 200:
        j = r.json()
        pub = f"{j['precio_publicado']:,.0f}" if j["precio_publicado"] else "sin precio"
        av = f" | ⚠ {'; '.join(j['advertencias'])}" if j["advertencias"] else ""
        print(f"[{i}] {j['tipo']} {j['zona']}: publicado {pub} | estimado {j['estimado']:,} -> {j['etiqueta']}{av}", flush=True)
    else:
        print(f"[{i}] rechazado {r.status_code}: {r.text[:160]}", flush=True)


def control(cliente, url):
    try:
        r = cliente.get(url.replace("/predecir", "/demo/control"), timeout=3)
        return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000/predecir")
    p.add_argument("--min", type=float, default=4)
    p.add_argument("--max", type=float, default=10)
    p.add_argument("--cantidad", type=int, default=0, help="0 = sin fin")
    p.add_argument("--escenario", default="normal", choices=["normal", "atipicos", "faltantes", "deriva", "mixto"])
    p.add_argument("--prob", type=float, default=0.3)
    p.add_argument("--deriva", type=float, default=2.0)
    p.add_argument("--rafaga", type=int, default=0)
    p.add_argument("--semilla", type=int, default=None)
    p.add_argument("--ficticios", action="store_true", help="avisos inventados en vez de los avisos de demo")
    a = p.parse_args()
    rng = random.Random(a.semilla)
    ficticios = a.ficticios or not DEMO.exists()
    demo = None if ficticios else pd.read_csv(DEMO)
    origen = "avisos ficticios" if ficticios else "avisos de demo"
    print(f"Escenario: {a.escenario} | {origen} | intervalo {a.min}-{a.max} s | cantidad {a.cantidad or 'sin fin'}", flush=True)
    enviados = 0
    subida = 0
    with httpx.Client() as cliente:
        while a.cantidad == 0 or enviados < a.cantidad:
            c = control(cliente, a.url) or {}
            if c.get("generador") is False:
                time.sleep(1)
                continue
            subida = subida + 1 if c.get("deriva") else 0
            tanda = max(1, a.rafaga)
            for _ in range(tanda):
                if a.cantidad and enviados >= a.cantidad:
                    break
                if ficticios:
                    base = aviso_ficticio(rng, enviados)
                    try:
                        r = cliente.post(a.url.replace("/predecir", "/estimar"), json=base, timeout=10)
                        base["precio_publicado"] = precio_ficticio(r.json()["estimado"], rng)
                    except (httpx.HTTPError, KeyError, ValueError):
                        base["precio_publicado"] = None
                else:
                    base = a_json(demo.iloc[rng.randrange(len(demo))])
                aviso = preparar(base, a.escenario, enviados, rng, a)
                if subida and aviso.get("precio_publicado"):
                    aviso["precio_publicado"] *= 1.03 ** subida
                enviados += 1
                mostrar(enviados, aviso, enviar(cliente, a.url, aviso))
            if a.cantidad == 0 or enviados < a.cantidad:
                lento = (a.min, a.max) if c.get("ritmo", "normal") == "normal" else (0.5, 1.0)
                time.sleep(rng.uniform(*lento))


if __name__ == "__main__":
    main()
