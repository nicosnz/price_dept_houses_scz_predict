from pathlib import Path

import numpy as np
import pandas as pd
DATA = Path(__file__).resolve().parents[1] / "data"
MANUAL = {193770525: 85.66, 192567833: 86.9, 192567814: 86.9, 193751474: 94.4}


def agrupar(d):
    padre = {i: i for i in d.index}

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    con_mapa = d[d.latitude.between(-18.2, -17.3) & d.longitude.between(-63.6, -62.8)]
    claves = [
        con_mapa.groupby([con_mapa.latitude.round(4), con_mapa.longitude.round(4)]),
        d.groupby(["tipo", "precio", "m2Built", "bedrooms", "bathrooms", "zona"]),
    ]
    for g in claves:
        for idx in g.groups.values():
            for i in idx[1:]:
                padre[raiz(i)] = raiz(idx[0])
    return d.index.map(raiz)


def limpiar(d):
    pasos = [("descargados", len(d))]

    def paso(nombre, filtro):
        nonlocal d
        d = d[filtro].copy()
        pasos.append((nombre, len(d)))

    paso("creados desde 2025", d.created_at >= "2025")
    paso("metros distintos del precio", d.m2Built != d.precio)
    crudo = d.m2Built.astype(float)
    dep = d.tipo == "Departamento"
    entre100 = dep & (crudo > 1000)
    entre10 = dep & crudo.between(200, 1000) & (d.bedrooms <= 1)
    d["m2Built"] = crudo.mask(entre100, crudo / 100).mask(entre10, crudo / 10)
    manual = d.id.map(MANUAL)
    d["m2Built"] = manual.fillna(d.m2Built)
    d["m2_corregido"] = entre100 | entre10 | manual.notna()
    d["correccion"] = np.select([manual.notna(), entre100, entre10], ["manual", "/100", "/10"], "")
    paso("precio de 10.000 a 3.000.000", d.precio.between(10_000, 3_000_000))
    paso("m2 de 20 a 2.000", d.m2Built.between(20, 2_000))
    paso("precio por m2 de 100 a 5.000", (d.precio / d.m2Built).between(100, 5_000))
    paso("no es proyecto", ~(d.isProject | d.isProjectUnit | d.tiene_proyecto))
    paso("dormitorios y baños", (d.bathrooms >= 1) & ((d.bedrooms >= 1) | (d.tipo == "Departamento")))
    d = d.sort_values("created_at")
    d["la"], d["lo"] = d.latitude.round(4), d.longitude.round(4)
    clave = ["tipo", "precio", "m2Built", "bedrooms", "bathrooms", "la", "lo"]
    paso("sin repetidos", ~(d.id.duplicated() | d.duplicated(clave, keep="last")))
    return d.drop(columns=["la", "lo"]).sort_values("id").reset_index(drop=True), pasos


def repartir(d):
    vieja = pd.read_csv(DATA / "processed/particion.csv").set_index("id")
    for c in ("parte", "fold", "grupo"):
        d[c] = d.id.map(vieja[c])
    d["g"] = agrupar(d)
    quitar = []
    for g, filas in d.groupby("g"):
        nuevas = filas.index[filas.parte.isna()]
        if not len(nuevas):
            continue
        previas = filas.dropna(subset="parte").drop_duplicates(["parte", "fold"])
        if len(previas) > 1:
            quitar += list(nuevas)
            continue
        if len(previas) == 1:
            x = previas.iloc[0]
            valores = [x.parte, x.fold, x.grupo]
        else:
            h = int(filas.id.min()) % 10
            parte = "test" if h < 2 else "demo" if h == 2 else "train"
            valores = [parte, int(filas.id.min()) % 5 if parte == "train" else -1, 100_000 + g]
        d.loc[nuevas, ["parte", "fold", "grupo"]] = valores
    print("avisos nuevos:", int((~d.id.isin(vieja.index)).sum()), "| quitados por ambiguos:", len(quitar))
    d = d.drop(index=quitar)
    cruces = d.groupby("g").parte.nunique()
    print("grupos que ahora cruzan partes:", int((cruces > 1).sum()))
    comun = d[d.id.isin(vieja.index)]
    assert (comun.parte.values == vieja.parte[comun.id].values).all()
    assert (d.groupby("grupo").parte.nunique() == 1).all() and d.id.is_unique
    return d.drop(columns="g").astype({"fold": int, "grupo": int})


def main():
    d, pasos = limpiar(pd.read_csv(DATA / "raw/completo.csv"))
    for n, c in pasos:
        print(f"{c:5d}  {n}")
    print("m2 corregidos que quedan:", int(d.m2_corregido.sum()))
    print("correcciones:", d.correccion.value_counts().to_dict())
    d = repartir(d)
    out = DATA / "processed"
    out.mkdir(parents=True, exist_ok=True)
    for p, g in d.groupby("parte"):
        g.drop(columns="parte").to_csv(out / f"{p}.csv", index=False)
    print(d.groupby("parte").agg(avisos=("id", "size"), grupos=("grupo", "nunique"),
                               casas=("tipo", lambda x: (x == "Casa").sum())))
    print("grupo mayor:", d.grupo.value_counts().head(3).to_dict())


if __name__ == "__main__":
    main()
