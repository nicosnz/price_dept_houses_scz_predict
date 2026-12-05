import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.base import clone
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import make_pipeline
from sklearn.tree import DecisionTreeRegressor

from evaluacion import RAIZ, anidada, cargar_train, con_log, metricas, predecir_cv, tabla_cv
from preproceso import CATEGORICAS, ENTRADAS, NUMERICAS, crear_preproceso


def arbol(prof, hoja, log=True):
    m = make_pipeline(crear_preproceso(), DecisionTreeRegressor(max_depth=prof, min_samples_leaf=hoja, random_state=0))
    return con_log(m) if log else m


def bosque(mf, hoja, log=True, n=300, sem=0, **kw):
    m = make_pipeline(crear_preproceso(**kw), RandomForestRegressor(
        n, max_features=mf, min_samples_leaf=hoja, n_jobs=1, random_state=sem))
    return con_log(m) if log else m


ARBOLES = {f"arbol prof={p} hoja={h}{'' if l else ' sin log'}": arbol(p, h, l)
           for p in (3, 5, 8, 12, None) for h in (1, 5, 10, 20) for l in (True, False)}
BOSQUES = {f"bosque mf={mf} hoja={h}{'' if l else ' sin log'}": bosque(mf, h, l)
           for mf in (0.2, 0.33, 0.5, 1.0) for h in (1, 3, 5, 10) for l in (True, False)}

GRUPOS = {"metros": ["m2Built"], "terreno": ["m2Terrain"], "dormitorios": ["bedrooms"], "baños": ["bathrooms"],
          "garajes": ["garage"], "comodidades": ["n_comodidades"], "condominio": ["condominium"],
          "ubicación (lat, lon)": ["latitude", "longitude"], "fecha": ["created_at"], "tipo": ["tipo"],
          "zona": ["zona"], "estado": ["estado"], "dólar": ["dolar"]}


def permutacion(modelo, d, repeticiones=5):
    filas = []
    for k in range(5):
        tr, va = d[d.fold != k], d[d.fold == k]
        m = clone(modelo).fit(tr[ENTRADAS], tr.precio)
        base = (m.predict(va[ENTRADAS]) - va.precio).abs().mean()
        rng = np.random.default_rng(k)
        for g, cols in GRUPOS.items():
            for _ in range(repeticiones):
                X = va[ENTRADAS].copy()
                idx = rng.permutation(len(X))
                X[cols] = X[cols].to_numpy()[idx]
                filas.append({"variable": g, "fold": k, "sube": (m.predict(X) - va.precio).abs().mean() - base})
    return pd.DataFrame(filas).groupby("variable").sube.agg(["mean", "std"]).sort_values("mean")


def sin(*quitar):
    return {"numericas": [c for c in NUMERICAS if c not in quitar],
            "categoricas": [c for c in CATEGORICAS if c not in quitar]}


def main():
    pd.set_option("display.width", 250, "display.max_columns", 30)
    d = cargar_train()
    T_a, P_a = tabla_cv(ARBOLES, d)
    T_b, P_b = tabla_cv(BOSQUES, d)
    print(T_a.head(6).round(0).to_string(), "\n")
    print(T_b.head(10).round(0).to_string(), "\n")
    pd.concat([T_a, T_b]).to_csv(RAIZ / "docs/nivel4c_resultados.csv")
    ma, mb = T_a.index[0], T_b.index[0]
    _, mf, h, *resto = mb.split(" ")
    cfg = dict(mf=float(mf.split("=")[1]), hoja=int(h.split("=")[1]), log=not resto)

    def semillas(fab):
        return [metricas(d, predecir_cv(fab(s), d)[0])["MAE"] for s in range(5)]
    prof = ma.split(" ")[1].split("=")[1]
    va_a = semillas(lambda s: con_log(make_pipeline(crear_preproceso(), DecisionTreeRegressor(
        max_depth=None if prof == "None" else int(prof), min_samples_leaf=int(ma.split(" ")[2].split("=")[1]),
        max_features=0.7, random_state=s))))
    va_b = semillas(lambda s: bosque(cfg["mf"], cfg["hoja"], cfg["log"], sem=s))
    print("semillas árbol (70% columnas por corte)", np.round(va_a), "| bosque", np.round(va_b))

    n_arb = (10, 25, 50, 100, 200, 400, 800)
    curva = Parallel(-1)(delayed(lambda n: metricas(d, predecir_cv(bosque(cfg["mf"], cfg["hoja"], cfg["log"], n=n), d)[0])["MAE"])(n) for n in n_arb)
    print("MAE por número de árboles", dict(zip(n_arb, np.round(curva))))

    a_a, e_a = anidada(ARBOLES, d)
    a_b, e_b = anidada(BOSQUES, d)
    for n, a, e in (("ARBOL", a_a, e_a), ("BOSQUE", a_b, e_b)):
        print("ANIDADA", n, e, {k: round(float(v), 3) for k, v in metricas(d, a).items() if v == v})

    mejor = bosque(cfg["mf"], cfg["hoja"], cfg["log"])
    m = clone(mejor).fit(d[ENTRADAS], d.precio)
    rf = m.regressor_ if cfg["log"] else m
    nom = rf[0].named_steps["columnas"].get_feature_names_out()
    imp = pd.Series(rf[-1].feature_importances_, nom).sort_values(ascending=False)
    print("\nIMPUREZA\n", imp.head(15).round(3).to_string())
    perm = permutacion(mejor, d)
    print("\nPERMUTACIÓN (USD que sube el MAE)\n", perm.round(0).to_string())

    casos = {"todas": {}, "sin dólar": sin("dolar"), "sin condominio": sin("condominio"),
             "sin estado": sin("estado"), "sin fecha": sin("meses"), "sin comodidades": sin("comodidades"),
             "sin garajes": sin("garajes"), "sin km al centro": sin("km_centro"),
             "reducido": sin("dolar", "condominio", "estado", "meses", "garajes")}
    red = Parallel(-1)(delayed(lambda kw: metricas(d, predecir_cv(bosque(cfg["mf"], cfg["hoja"], cfg["log"], **kw), d)[0]))(kw) for kw in casos.values())
    print("\nREDUCCIÓN\n", pd.DataFrame(red, index=list(casos))[["MAE", "casas", "deptos", "f0", "f4"]].round(0).to_string())

    e = P_b[mb] - d.precio
    q = pd.qcut(P_b[mb], 4, labels=["25% más barato", "segundo", "tercero", "25% más caro"])
    print(pd.DataFrame({"mae": e.abs().groupby(q).mean(), "sesgo": e.groupby(q).mean()}).round(0))

    plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    ax[0].barh(perm.index, perm["mean"] / 1000, xerr=perm["std"] / 1000, color="#2a78d6", height=.6,
               error_kw={"ecolor": "#52514e", "lw": 1})
    ax[0].axvline(0, color="#52514e", lw=1)
    ax[0].set(title="Cuánto empeora al mezclar cada dato", xlabel="Sube el MAE (miles de USD)")
    ax[1].plot(n_arb, np.array(curva) / 1000, marker="o", ms=4, lw=2, color="#2a78d6")
    ax[1].set(xscale="log", title="Error según cantidad de árboles", xlabel="Árboles", ylabel="MAE (miles de USD)")
    fig.tight_layout(); fig.savefig(RAIZ / "docs/figuras/bagging.png", dpi=130)


if __name__ == "__main__":
    main()
