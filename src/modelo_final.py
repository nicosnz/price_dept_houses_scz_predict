import hashlib
import json
import sys
from datetime import date
from importlib.metadata import version

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from evaluacion import RAIZ, cargar_train, predecir_cv
from modelo_boosting import bootstrap_diferencia
from modelo_lineal import poli
from preproceso import ENTRADAS

VERSION = "v1"
RESULTADO = RAIZ / "docs/nivel5_test.json"
NIVEL = 0.80


def ic_mae(d, p, veces=5000):
    e = np.abs(p - d.precio.to_numpy())
    uniq, inv = np.unique(d.grupo.to_numpy(), return_inverse=True)
    s, n = np.bincount(inv, e), np.bincount(inv)
    idx = np.random.default_rng(0).integers(0, len(uniq), (veces, len(uniq)))
    return np.percentile(s[idx].sum(1) / n[idx].sum(1), [2.5, 97.5])


def resumen(d, p):
    e = p - d.precio
    return {"MAE": e.abs().mean(), "mediano": e.abs().median(), "RMSE": float(np.sqrt((e**2).mean())),
            "R2": 1 - (e**2).sum() / ((d.precio - d.precio.mean())**2).sum(),
            "error_pct_mediano": (e.abs() / d.precio).median(),
            "casas": e.abs()[d.tipo == "Casa"].mean(), "deptos": e.abs()[d.tipo == "Departamento"].mean()}


def main():
    if RESULTADO.exists() and "--forzar" not in sys.argv:
        sys.exit(f"La prueba final ya se usó ({RESULTADO}). No se repite.")
    tr = cargar_train()
    te = pd.read_csv(RAIZ / "data/processed/test.csv")
    assert not set(tr.grupo) & set(te.grupo) and not set(tr.id) & set(te.id)

    oof, _ = predecir_cv(poli(Ridge(10)), tr)
    r = np.log(tr.precio) - np.log(oof)
    q_bajo, q_alto = np.quantile(r, [(1 - NIVEL) / 2, 1 - (1 - NIVEL) / 2])
    print(f"Intervalo {NIVEL:.0%}: estimado x {np.exp(q_bajo):.3f} a x {np.exp(q_alto):.3f}")

    modelo = poli(Ridge(10)).fit(tr[ENTRADAS], tr.precio)
    p = modelo.predict(te[ENTRADAS])

    pm2 = (tr.precio / tr.m2Built).groupby([tr.tipo, tr.zona]).median().rename("m")
    base = te.join(pm2, on=["tipo", "zona"]).m.fillna(te.tipo.map((tr.precio / tr.m2Built).groupby(tr.tipo).median()))
    pb = (base * te.m2Built).to_numpy()

    R = {"modelo": resumen(te, p), "cuenta_simple": resumen(te, pb)}
    R["modelo"]["MAE_ic95"] = list(ic_mae(te, p))
    dif, ic, _ = bootstrap_diferencia(te, p, pb)
    R["mejora_vs_cuenta_simple"] = {"USD": dif, "ic95": list(ic), "pct": -dif / R["cuenta_simple"]["MAE"]}
    dentro = (te.precio >= p * np.exp(q_bajo)) & (te.precio <= p * np.exp(q_alto))
    R["intervalo"] = {"nivel": NIVEL, "cobertura_test": float(dentro.mean()),
                      "factor_bajo": float(np.exp(q_bajo)), "factor_alto": float(np.exp(q_alto))}
    q = pd.qcut(p, 4, labels=["25% más barato", "segundo", "tercero", "25% más caro"])
    e = pd.Series(p - te.precio.to_numpy())
    R["por_cuarto"] = {str(k): {"MAE": float(e.abs()[q == k].mean()), "sesgo": float(e[q == k].mean()),
                                "cobertura": float(dentro.to_numpy()[q == k].mean())} for k in q.categories}
    R["por_zona"] = e.abs().groupby(te.zona.to_numpy()).agg(["mean", "size"]).round(0).to_dict("index")
    R["avisos_test"] = len(te)
    R["fecha"] = date.today().isoformat()
    RESULTADO.write_text(json.dumps(R, indent=2, ensure_ascii=False, default=float))

    datos = (RAIZ / "data/processed/train.csv").read_bytes()
    meta = {"version": VERSION, "fecha": date.today().isoformat(), "modelo": "polinomial grado 2 + Ridge(10), log del precio",
            "entradas": ENTRADAS, "avisos_train": len(tr), "sha256_train": hashlib.sha256(datos).hexdigest(),
            "intervalo": R["intervalo"], "metricas_test": R["modelo"],
            "rangos_train": {c: [float(tr[c].min()), float(tr[c].max())] for c in ("m2Built", "precio", "bedrooms", "bathrooms")},
            "zonas": sorted(tr.zona.unique()), "versiones": {k: version(k) for k in ("scikit-learn", "pandas", "numpy")}}
    joblib.dump(modelo, RAIZ / f"models/modelo_{VERSION}.joblib")
    (RAIZ / f"models/modelo_{VERSION}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=float))
    print(json.dumps(R, indent=2, ensure_ascii=False, default=lambda x: round(float(x), 3)))


if __name__ == "__main__":
    main()
