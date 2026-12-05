import time

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.base import clone
from sklearn.linear_model import Ridge

from evaluacion import RAIZ, cargar_train, metricas, predecir_cv
from modelo_bagging import bosque
from modelo_boosting import bootstrap_diferencia, gb, xgb
from modelo_lineal import poli
from modelo_no_lineal import knn, svr
from preproceso import ENTRADAS

FINALISTAS = {
    "Lineal (polinomial, Ridge 10)": poli(Ridge(10)),
    "KNN (k=5)": knn(5, "distance", 1, True),
    "SVR (C=300, gamma=0,001)": svr(300, 0.001, 0.02),
    "Random Forest": bosque(0.5, 1),
    "Gradient Boosting": gb(0.1, 300, 5, "huber"),
    "XGBoost": xgb(0.03, 800, 5, 5),
}
ANIDADA = {"Lineal (polinomial, Ridge 10)": 80307, "KNN (k=5)": 98464, "SVR (C=300, gamma=0,001)": 82154,
           "Random Forest": 86867, "Gradient Boosting": 83014, "XGBoost": 83453}


def main():
    d = cargar_train()

    def uno(m):
        t = time.perf_counter(); p, mt = predecir_cv(m, d); te = (time.perf_counter() - t) / 5
        f = clone(m).fit(d[ENTRADAS], d.precio)
        t = time.perf_counter(); f.predict(d[ENTRADAS]); tp = (time.perf_counter() - t) / len(d) * 1000
        return p, mt, te, tp
    res = dict(zip(FINALISTAS, Parallel(-1)(delayed(uno)(m) for m in FINALISTAS.values())))
    ref = res["Lineal (polinomial, Ridge 10)"][0]
    filas = []
    for n, (p, mt, te, tp) in res.items():
        m = metricas(d, p, mt)
        folds = [m[f"f{k}"] for k in range(5)]
        dif, ic, _ = bootstrap_diferencia(d, p, ref) if n != "Lineal (polinomial, Ridge 10)" else (0, [0, 0], 0)
        filas.append({"modelo": n, "MAE": m["MAE"], "MAE_anidada": ANIDADA[n], "desvio_folds": np.std(folds, ddof=1),
                      "MAE_train": mt, "brecha": m["MAE"] - mt, "RMSE": m["RMSE"], "R2": m["R2"],
                      "casas": m["casas"], "deptos": m["deptos"], "dif_vs_lineal": dif,
                      "ic_inf": ic[0], "ic_sup": ic[1], "seg_entrenar": te, "ms_predecir": tp})
    T = pd.DataFrame(filas).set_index("modelo").sort_values("MAE_anidada")
    T.to_csv(RAIZ / "docs/nivel5_comparacion.csv")
    pd.set_option("display.width", 250)
    print(T.round(3).to_string())


if __name__ == "__main__":
    main()
