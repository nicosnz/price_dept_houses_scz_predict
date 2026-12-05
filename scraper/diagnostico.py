import json
from pathlib import Path

import pandas as pd

RUTA = Path(__file__).resolve().parents[1] / "data/raw/muestra_nivel1.csv"
CLAVE = ["tipo", "precio", "m2Built", "bedrooms", "bathrooms", "latitude", "longitude"]


def marcar(d):
    v = pd.DataFrame(index=d.index)
    v["precio"] = d.precio.between(10_000, 3_000_000) & (d.moneda == "U$S")
    v["m2_construidos"] = d.m2Built.between(20, 2_000)
    v["zona"] = d.zona.notna()
    v["dormitorios"] = (d.bedrooms >= 1) | ((d.tipo == "Departamento") & (d.bedrooms == 0))
    v["banos"] = d.bathrooms >= 1
    v["precio_m2_creible"] = (d.precio / d.m2Built).between(100, 5_000)
    v["no_proyecto"] = ~(d.isProject | d.isProjectUnit | d.tiene_proyecto)
    v["no_repetido"] = ~(d.id.duplicated() | d.duplicated(CLAVE))
    return v


def main():
    d = pd.read_csv(RUTA)
    totales = json.loads(RUTA.with_suffix(".json").read_text())
    v = marcar(d)
    tabla = v.groupby(d.busqueda).mean().T
    tabla["total"] = v.mean()
    print((tabla * 100).round(1).to_string(), "\n")

    anio = pd.to_datetime(d.created_at).dt.year
    act = pd.to_datetime(d.updated_at).dt.year
    util = v.all(axis=1)
    casos = {
        "útiles": util,
        "útiles creados 2025+": util & (anio >= 2025),
        "útiles actualizados 2025+": util & (act >= 2025),
        "útiles creados 2026": util & (anio >= 2026),
    }
    for nombre, u in casos.items():
        tasas = u.groupby(d.busqueda).mean()
        n = d.busqueda.value_counts()
        est = sum(tasas[t] * totales[t] for t in totales)
        ee = sum((totales[t] ** 2) * tasas[t] * (1 - tasas[t]) / n[t] for t in totales) ** 0.5
        print(f"{nombre}: {u.sum()}/{len(d)} -> {est:.0f} estimados (+-{1.96 * ee:.0f})")

    print("\nAño de construcción válido:",
          f"{d.construction_year.between(1950, 2030).mean():.1%}")
    print("Coordenadas en zona de Santa Cruz:",
          f"{(d.latitude.between(-18.2, -17.3) & d.longitude.between(-63.6, -62.8)).mean():.1%}")
    print("Máximos:", d[["bedrooms", "bathrooms", "garage"]].max().to_dict())
    print("Páginas iguales:", d.groupby(["busqueda", "pagina"]).id.agg(frozenset).duplicated().sum())


if __name__ == "__main__":
    main()
