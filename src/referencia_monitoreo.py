import json

import numpy as np
import pandas as pd

from evaluacion import RAIZ, cargar_train, predecir_cv
from modelo_lineal import poli
from sklearn.linear_model import Ridge

NUM = ["m2Built", "m2Terrain", "bedrooms", "bathrooms", "garage", "n_comodidades", "latitude", "longitude"]
CAT = ["zona", "estado", "dolar"]


def main():
    d = cargar_train()
    ref = {"tipico": {}, "faltantes": {}, "entrenamiento": {}, "zonas": {}, "confianza": {}}
    for t, g in d.groupby("tipo"):
        tip = {c: float(g[c].median()) for c in NUM}
        tip.update({c: g[c].mode()[0] for c in CAT})
        tip["condominium"] = bool(g.condominium.mode()[0])
        tip["created_at"] = str(pd.to_datetime(g.created_at).median().date())
        ref["tipico"][t] = tip
    casas = d[d.tipo == "Casa"]
    ref["faltantes"] = {
        "coordenadas": float((~(d.latitude.between(-18.2, -17.3) & d.longitude.between(-63.6, -62.8))).mean()),
        "terreno_casas": float((~casas.m2Terrain.between(30, 20000)).mean()),
        "estado": float(d.estado.isna().mean()),
    }
    oof, _ = predecir_cv(poli(Ridge(10)), d)
    r = np.log(d.precio) - np.log(oof)
    bien = d.latitude.between(-18.2, -17.3) & d.longitude.between(-63.6, -62.8)
    ref["zonas"] = {z: {"latitude": float(g.latitude.median()), "longitude": float(g.longitude.median()), "avisos": int(len(g))}
                    for z, g in d[bien].groupby("zona")}
    limite = float(np.quantile(oof, 0.75))
    caras = (d.tipo == "Casa") & (oof > limite)
    ref["confianza"] = {"limite_estimado": limite,
                        "casas_caras_mae_cv": float(np.abs(d.precio[caras] - oof[caras]).mean()),
                        "resto_mae_cv": float(np.abs(d.precio[~caras] - oof[~caras]).mean()),
                        "casas_caras_avisos": int(caras.sum())}
    ref["entrenamiento"] = {
        "mediana_log_m2": float(np.log(d.m2Built).median()),
        "desvio_log_m2": float(np.log(d.m2Built).std()),
        "mediana_log_precio": float(np.log(d.precio).median()),
        "sesgo_mediano_log": float(np.median(r)),
        "proporcion_casas": float((d.tipo == "Casa").mean()),
    }
    salida = RAIZ / "models/modelo_v1_referencia.json"
    salida.write_text(json.dumps(ref, indent=2, ensure_ascii=False))
    print(json.dumps(ref, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
