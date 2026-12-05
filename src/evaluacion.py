from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import TransformedTargetRegressor

from preproceso import ENTRADAS

RAIZ = Path(__file__).resolve().parents[1]
(RAIZ / "docs/figuras").mkdir(parents=True, exist_ok=True)
META = 76_000


def cargar_train():
    return pd.read_csv(RAIZ / "data/processed/train.csv")


def con_log(modelo):
    return TransformedTargetRegressor(modelo, func=np.log, inverse_func=np.exp)


def predecir_cv(modelo, d):
    pred, ajuste = np.empty(len(d)), []
    for k in sorted(d.fold.unique()):
        tr, va = d[d.fold != k], (d.fold == k).to_numpy()
        m = clone(modelo).fit(tr[ENTRADAS], tr.precio)
        pred[va] = m.predict(d.loc[va, ENTRADAS])
        ajuste.append((m.predict(tr[ENTRADAS]) - tr.precio).abs().mean())
    return pred, float(np.mean(ajuste))


def metricas(d, pred, mae_train=np.nan):
    e = pred - d.precio
    r = {"MAE": e.abs().mean(), "MAE_train": mae_train, "mediano": e.abs().median(),
         "RMSE": np.sqrt((e**2).mean()),
         "R2": 1 - (e**2).sum() / ((d.precio - d.precio.mean())**2).sum(),
         "casas": e.abs()[d.tipo == "Casa"].mean(), "deptos": e.abs()[d.tipo == "Departamento"].mean()}
    return r | {f"f{k}": e.abs()[d.fold == k].mean() for k in range(5)}


def _error_interno(modelo, tr):
    e = 0.0
    for j in sorted(tr.fold.unique()):
        a, b = tr[tr.fold != j], tr[tr.fold == j]
        e += (clone(modelo).fit(a[ENTRADAS], a.precio).predict(b[ENTRADAS]) - b.precio).abs().sum()
    return e / len(tr)


def anidada(candidatos, d, n_jobs=-1):
    from joblib import Parallel, delayed
    pred, elegidos = np.empty(len(d)), []
    nombres = list(candidatos)
    for k in sorted(d.fold.unique()):
        tr = d[d.fold != k]
        err = Parallel(n_jobs)(delayed(_error_interno)(candidatos[n], tr) for n in nombres)
        g = nombres[int(np.argmin(err))]
        elegidos.append(g)
        va = (d.fold == k).to_numpy()
        pred[va] = clone(candidatos[g]).fit(tr[ENTRADAS], tr.precio).predict(d.loc[va, ENTRADAS])
    return pred, elegidos


def tabla_cv(candidatos, d, n_jobs=-1):
    import time
    from joblib import Parallel, delayed

    def uno(m):
        t = time.perf_counter()
        p, mt = predecir_cv(m, d)
        return p, mt, (time.perf_counter() - t) / 5

    res = Parallel(n_jobs)(delayed(uno)(m) for m in candidatos.values())
    filas = {n: metricas(d, p, mt) | {"seg_por_fold": s} for n, (p, mt, s) in zip(candidatos, res)}
    preds = {n: r[0] for n, r in zip(candidatos, res)}
    return pd.DataFrame(filas).T.sort_values("MAE"), preds
