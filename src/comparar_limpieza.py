from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import TransformedTargetRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline

from preproceso import CATEGORICAS, ENTRADAS, NUMERICAS, crear_preproceso


def evaluar(d, log_y=True, **kw):
    pred = np.empty(len(d))
    for k in sorted(d.fold.unique()):
        tr, va = d[d.fold != k], (d.fold == k).to_numpy()
        m = make_pipeline(crear_preproceso(**kw), Ridge(1.0))
        if log_y:
            m = TransformedTargetRegressor(m, func=np.log, inverse_func=np.exp)
        m.fit(tr[ENTRADAS], tr.precio)
        pred[va] = m.predict(d.loc[va, ENTRADAS])
    return pred


def sin(*quitar):
    return {"numericas": [c for c in NUMERICAS if c not in quitar],
            "categoricas": [c for c in CATEGORICAS if c not in quitar]}


CASOS = {
    "precio normal, metros normales": dict(log_y=False, usar_log=False),
    "precio normal, log de metros": dict(log_y=False),
    "log de precio, metros normales": dict(usar_log=False),
    "log de precio y de metros (todo)": {},
    "sin terreno": sin("terreno"),
    "sin dormitorios, baños y garajes": sin("dormitorios", "banos", "garajes"),
    "sin comodidades": sin("comodidades"),
    "sin condominio": sin("condominio"),
    "sin zona": sin("zona"),
    "sin ubicación (km, lat, lon)": sin("km_centro", "lat", "lon"),
    "sin estado": sin("estado"),
    "sin fecha": sin("meses"),
    "sin dólar": sin("dolar"),
}


def tabla(d):
    filas = []
    for n, kw in CASOS.items():
        p = evaluar(d, **kw)
        e = p - d.precio
        filas.append({"caso": n, "MAE": e.abs().mean(), "mediano": e.abs().median(),
                      "RMSE": np.sqrt((e**2).mean()),
                      "R2": 1 - (e**2).sum() / ((d.precio - d.precio.mean())**2).sum(),
                      "negativos": int((p < 0).sum()),
                      **{f"f{k}": e[d.fold == k].abs().mean() for k in range(5)}})
    return pd.DataFrame(filas).set_index("caso")


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 30)
    d = pd.read_csv(Path(__file__).resolve().parents[1] / "data/processed/train.csv")
    print(tabla(d).round(3).to_string())
