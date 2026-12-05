import json
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
TIPO = {"house": "Casa", "apartment": "Departamento"}


def main():
    pd.set_option("display.width", 220)
    m = pd.read_csv(RAIZ / "data/raw/mobiliario/muestra.csv")
    print("avisos distintos:", len(m))
    print(m.groupby(["transaction_type", "property_category"]).size().to_string(), "\n")
    v = m[(m.transaction_type == "sale") & m.property_category.isin(TIPO)].copy()
    v["tipo"] = v.property_category.map(TIPO)
    a = pd.json_normalize(v.atributos.map(json.loads)).set_index(v.index)
    v = v.join(a.add_prefix("at_"))
    print("claves de atributos (% de avisos):", (a.notna().mean() * 100).round(0).sort_values(ascending=False).to_dict())
    print("monedas:", v.price_currency.value_counts().to_dict(), "| modelo:", v.listing_model.value_counts().to_dict())

    v["precio"] = pd.to_numeric(v.price_view_usd, errors="coerce")
    v["m2"] = pd.to_numeric(v.area_sqm, errors="coerce")
    v["creado"] = pd.to_datetime(v.created_at.str[:10], errors="coerce")
    v["publicado"] = pd.to_datetime(v.published_at.str[:10], errors="coerce")
    print("año de creación:", v.creado.dt.year.value_counts().sort_index().to_dict())
    print("año de publicación:", v.publicado.dt.year.value_counts().sort_index().to_dict())

    reglas = pd.DataFrame({
        "precio": v.precio.between(10_000, 3_000_000),
        "m2": v.m2.between(20, 2_000),
        "precio_m2": (v.precio / v.m2).between(100, 5_000),
        "dormitorios": v.get("at_bedrooms", pd.Series(np.nan, v.index)).notna(),
        "banos": v.get("at_bathrooms", pd.Series(np.nan, v.index)).notna(),
        "coordenadas": v.lat.between(-18.2, -17.3) & v.lng.between(-63.6, -62.8),
        "zona": v.neighborhood.notna(),
    })
    t = reglas.groupby(v.tipo).mean().T * 100
    t["total"] = reglas.mean() * 100
    print("\n% válido\n", t.round(1).to_string())
    print("útiles (precio, m2, precio_m2, dormitorios, baños, coordenadas):",
          int(reglas.drop(columns="zona").all(axis=1).sum()), "de", len(v))
    print("\nprecio USD/m2 mediano:", (v.precio / v.m2).groupby(v.tipo).median().round().to_dict())
    print("portal de origen (submuestra):", m.portal_origen.value_counts(dropna=False).to_dict())

    ic = pd.read_csv(RAIZ / "data/raw/completo.csv")
    ic = ic[ic.tipo.isin(TIPO.values())]
    coinc = 0
    for r in v.itertuples():
        c = ic[(ic.tipo == r.tipo) & (ic.precio == r.precio)]
        c = c[(np.hypot((c.latitude - r.lat) * 111, (c.longitude - r.lng) * 106) < 0.2) & ((c.m2Built - r.m2).abs() <= 2)]
        coinc += len(c) > 0
    print(f"parecen el mismo aviso en InfoCasas: {coinc} de {len(v)} ({coinc / max(len(v), 1):.0%})")


if __name__ == "__main__":
    main()
