import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVR

from evaluacion import META, RAIZ, anidada, cargar_train, con_log, metricas, tabla_cv
from preproceso import ENTRADAS, crear_preproceso

POCAS = dict(numericas=["m2", "terreno", "dormitorios", "banos", "lat", "lon", "km_centro"],
             categoricas=["tipo", "zona"])


def knn(k, pesos="distance", p=2, pocas=False):
    return con_log(make_pipeline(crear_preproceso(**(POCAS if pocas else {})),
                                 KNeighborsRegressor(k, weights=pesos, p=p)))


def svr(C, gamma, eps=0.05):
    return con_log(make_pipeline(crear_preproceso(), SVR(C=C, gamma=gamma, epsilon=eps)))


KNN = {f"knn k={k} {w} p={p}{' pocas' if q else ''}": knn(k, w, p, q)
       for k in (3, 5, 8, 12, 20, 30) for w in ("uniform", "distance") for p in (1, 2) for q in (False, True)}
SVRS = {f"svr C={C} g={g} e={e}": svr(C, g, e)
        for C in (1, 3, 10, 30, 100, 300) for g in (0.0003, 0.001, 0.003, 0.01, 0.03, 0.1) for e in (0.02, 0.1)}


def curva(ax, T, x, titulo, etiqueta, log=False):
    ax.plot(x, T.MAE / 1000, marker="o", ms=4, lw=2, color="#2a78d6", label="Validación")
    ax.plot(x, T.MAE_train / 1000, marker="o", ms=4, lw=2, color="#eb6834", label="Entrenamiento")
    ax.axhline(META / 1000, color="#52514e", lw=1, ls="--")
    ax.text(x[-1], META / 1000, " meta", va="center", color="#52514e", fontsize=9)
    ax.set(title=titulo, xlabel=etiqueta, ylabel="MAE (miles de USD)")
    if log:
        ax.set_xscale("log")
    ax.legend(frameon=False)


def main():
    pd.set_option("display.width", 250, "display.max_columns", 30)
    d = cargar_train()
    T_knn, _ = tabla_cv(KNN, d)
    T_svr, P_svr = tabla_cv(SVRS, d)
    print(T_knn.head(12).round(1).to_string(), "\n")
    print(T_svr.head(12).round(1).to_string(), "\n")
    pd.concat([T_knn, T_svr]).to_csv(RAIZ / "docs/nivel4b_resultados.csv")

    plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    mk = T_knn.index[0]
    sufijo = mk.split(" ", 2)[2]
    ks = [3, 5, 8, 12, 20, 30]
    curva(ax[0], T_knn.loc[[f"knn k={k} {sufijo}" for k in ks]], ks,
          f"KNN: vecinos ({sufijo})", "k vecinos")
    ms = T_svr.index[0]; _, C0, g0, e0 = ms.split(" ")
    Cs = [1, 3, 10, 30, 100, 300]; gs = [0.0003, 0.001, 0.003, 0.01, 0.03, 0.1]
    curva(ax[1], T_svr.loc[[f"svr C={c} {g0} {e0}" for c in Cs]], Cs, f"SVR: C ({g0}, {e0})", "C", True)
    curva(ax[2], T_svr.loc[[f"svr {C0} g={g} {e0}" for g in gs]], gs, f"SVR: gamma ({C0}, {e0})", "gamma", True)
    fig.tight_layout(); fig.savefig(RAIZ / "docs/figuras/curvas_no_lineal.png", dpi=130)

    a_knn, e_knn = anidada(KNN, d)
    a_svr, e_svr = anidada(SVRS, d)
    for n, a, e in (("KNN", a_knn, e_knn), ("SVR", a_svr, e_svr)):
        print("ANIDADA", n, e)
        print({k: round(v, 3) for k, v in metricas(d, a).items() if v == v})

    for n in (ms, mk):
        m = (SVRS | KNN)[n].fit(d[ENTRADAS], d.precio)
        t = time.perf_counter(); m.predict(d[ENTRADAS].head(500)); t = (time.perf_counter() - t) / 500 * 1000
        sv = len(m.regressor_[-1].support_) if "svr" in n else len(d)
        print(n, "| guarda", sv, "avisos | ms por predicción", round(t, 3))
    e = P_svr[ms] - d.precio
    q = pd.qcut(P_svr[ms], 4, labels=["25% más barato", "segundo", "tercero", "25% más caro"])
    print(pd.DataFrame({"mae": e.abs().groupby(q).mean(), "sesgo": e.groupby(q).mean()}).round(0))


if __name__ == "__main__":
    main()
