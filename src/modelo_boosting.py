import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.base import clone
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from xgboost import XGBRegressor

from evaluacion import RAIZ, anidada, cargar_train, con_log, metricas, predecir_cv, tabla_cv
from modelo_bagging import bosque
from modelo_lineal import poli
from modelo_no_lineal import svr
from preproceso import ENTRADAS, crear_preproceso


def gb(lr, n, prof, perdida="squared_error", sub=0.8):
    return con_log(make_pipeline(crear_preproceso(), GradientBoostingRegressor(
        loss=perdida, learning_rate=lr, n_estimators=n, max_depth=prof, subsample=sub, random_state=0)))


def xgb(lr, n, prof, hijo=1, sub=0.8, col=0.7, sem=0):
    return con_log(make_pipeline(crear_preproceso(), XGBRegressor(
        learning_rate=lr, n_estimators=n, max_depth=prof, min_child_weight=hijo, subsample=sub,
        colsample_bytree=col, n_jobs=1, random_state=sem, verbosity=0)))


GBS = {f"gb lr={lr} n={n} prof={p} {l}": gb(lr, n, p, l)
       for lr in (0.03, 0.1) for n in (300, 800) for p in (3, 5) for l in ("squared_error", "huber")}
XGBS = {f"xgb lr={lr} n={n} prof={p} hijo={h}": xgb(lr, n, p, h)
        for lr in (0.03, 0.1) for n in (300, 800) for p in (3, 5, 7) for h in (1, 5)}


def config(nombre):
    partes = nombre.split(" ")[1:]
    kw = {}
    for p in partes:
        if "=" in p:
            k, v = p.split("=")
            kw[k] = float(v) if "." in v else int(v)
        else:
            kw["perdida"] = p
    return {"lr": kw["lr"], "n": kw["n"], "prof": kw["prof"]} | {k: v for k, v in kw.items() if k in ("hijo", "perdida")}


def curva_iteraciones(nombre_gb, nombre_xgb, d):
    salida = {}
    for tipo, nombre in (("Gradient Boosting", nombre_gb), ("XGBoost", nombre_xgb)):
        c = config(nombre); c["n"] = 1500
        va_e, tr_e = [], []
        for k in range(5):
            tr, va = d[d.fold != k], d[d.fold == k]
            m = (gb if tipo.startswith("G") else xgb)(**c).fit(tr[ENTRADAS], tr.precio)
            pre = m.regressor_[0]; est = m.regressor_[-1]
            Xt, Xv = pre.transform(tr[ENTRADAS]), pre.transform(va[ENTRADAS])
            if tipo.startswith("G"):
                pv = np.array(list(est.staged_predict(Xv))); pt = np.array(list(est.staged_predict(Xt)))
            else:
                pasos = range(1, 1501)
                pv = np.array([est.predict(Xv, iteration_range=(0, i)) for i in pasos[::10]])
                pt = np.array([est.predict(Xt, iteration_range=(0, i)) for i in pasos[::10]])
            va_e.append(np.abs(np.exp(pv) - va.precio.to_numpy()).mean(axis=1))
            tr_e.append(np.abs(np.exp(pt) - tr.precio.to_numpy()).mean(axis=1))
        x = np.arange(1, 1501) if tipo.startswith("G") else np.arange(1, 1501)[::10]
        salida[tipo] = (x, np.mean(va_e, axis=0), np.mean(tr_e, axis=0))
    return salida


def curva_aprendizaje(modelos, d, fracciones=(0.2, 0.4, 0.6, 0.8, 1.0)):
    def uno(nombre, m, f):
        rng = np.random.default_rng(0)
        va_e, tr_e = [], []
        for k in range(5):
            tr, va = d[d.fold != k], d[d.fold == k]
            grupos = tr.grupo.unique()
            elegidos = rng.choice(grupos, max(1, int(len(grupos) * f)), replace=False)
            sub = tr[tr.grupo.isin(elegidos)]
            mm = clone(m).fit(sub[ENTRADAS], sub.precio)
            va_e.append((mm.predict(va[ENTRADAS]) - va.precio).abs().mean())
            tr_e.append((mm.predict(sub[ENTRADAS]) - sub.precio).abs().mean())
        return nombre, f, np.mean(va_e), np.mean(tr_e), len(sub)
    res = Parallel(-1)(delayed(uno)(n, m, f) for n, m in modelos.items() for f in fracciones)
    return pd.DataFrame(res, columns=["modelo", "fraccion", "validacion", "train", "avisos"])


def bootstrap_diferencia(d, pa, pb, veces=5000):
    ea, eb = np.abs(pa - d.precio.to_numpy()), np.abs(pb - d.precio.to_numpy())
    g = d.grupo.to_numpy()
    uniq, inv = np.unique(g, return_inverse=True)
    sa, sb, n = np.bincount(inv, ea), np.bincount(inv, eb), np.bincount(inv)
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(uniq), (veces, len(uniq)))
    dif = (sa[idx].sum(1) - sb[idx].sum(1)) / n[idx].sum(1)
    return ea.mean() - eb.mean(), np.percentile(dif, [2.5, 97.5]), (dif < 0).mean()


def main():
    pd.set_option("display.width", 250, "display.max_columns", 30)
    d = cargar_train()
    T_gb, P_gb = tabla_cv(GBS, d)
    T_x, P_x = tabla_cv(XGBS, d)
    print(T_gb.head(8).round(0).to_string(), "\n")
    print(T_x.head(8).round(0).to_string(), "\n")
    pd.concat([T_gb, T_x]).to_csv(RAIZ / "docs/nivel4d_resultados.csv")
    mg, mx = T_gb.index[0], T_x.index[0]

    sem = [metricas(d, predecir_cv(xgb(**config(mx), sem=s), d)[0])["MAE"] for s in range(5)]
    print("semillas xgb", np.round(sem))

    a_gb, e_gb = anidada(GBS, d)
    a_x, e_x = anidada(XGBS, d)
    for n, a, e in (("GB", a_gb, e_gb), ("XGB", a_x, e_x)):
        print("ANIDADA", n, e, {k: round(float(v)) for k, v in metricas(d, a).items() if v == v and k != "R2"},
              "R2", round(metricas(d, a)["R2"], 3))

    otros = {"lineal (poli ridge 10)": poli(Ridge(10)), "SVR (C=300 g=0.001)": svr(300, 0.001, 0.02),
             "Random Forest": bosque(0.5, 1)}
    P = dict(zip(otros, Parallel(-1)(delayed(lambda m: predecir_cv(m, d)[0])(m) for m in otros.values())))
    P["Gradient Boosting"] = P_gb[mg]; P["XGBoost"] = P_x[mx]
    print("\nMAE (folds fijos):", {k: round((v - d.precio).abs().mean()) for k, v in P.items()})
    pares = [("XGBoost", "Random Forest"), ("Gradient Boosting", "Random Forest"), ("XGBoost", "Gradient Boosting"),
             ("XGBoost", "lineal (poli ridge 10)"), ("XGBoost", "SVR (C=300 g=0.001)")]
    for a, b in pares:
        dif, ic, prob = bootstrap_diferencia(d, P[a], P[b])
        print(f"{a} - {b}: {dif:,.0f} USD | IC95 [{ic[0]:,.0f}, {ic[1]:,.0f}] | veces que {a} gana: {prob:.1%}")
    from scipy.stats import wilcoxon
    fx = [(np.abs(P["XGBoost"] - d.precio))[d.fold == k].mean() for k in range(5)]
    fr = [(np.abs(P["Random Forest"] - d.precio))[d.fold == k].mean() for k in range(5)]
    print("XGB por fold", np.round(fx), "RF por fold", np.round(fr), "folds que gana XGB", sum(a < b for a, b in zip(fx, fr)))

    q = pd.qcut(P["XGBoost"], 4, labels=["25% más barato", "segundo", "tercero", "25% más caro"])
    tab = {k: (v - d.precio).abs().groupby(q).mean() for k, v in P.items()}
    print(pd.DataFrame(tab).round(0).to_string())
    print("sesgo xgb", (P["XGBoost"] - d.precio).groupby(q).mean().round(0).to_dict())
    print("por tipo", {k: (v - d.precio).abs().groupby(d.tipo).mean().round(0).to_dict() for k, v in P.items()})

    it = curva_iteraciones(mg, mx, d)
    ap = curva_aprendizaje({"XGBoost": xgb(**config(mx)), "Random Forest": bosque(0.5, 1),
                            "Lineal": poli(Ridge(10))}, d)
    print(ap.round(0).to_string())
    for t, (x, v, tr) in it.items():
        i = int(np.argmin(v)); print(t, "mejor en", x[i], "árboles:", round(v[i]), "| con 1500:", round(v[-1]), "| train 1500:", round(tr[-1]))

    plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    col = {"Gradient Boosting": "#2a78d6", "XGBoost": "#eb6834"}
    for t, (x, v, tr) in it.items():
        ax[0].plot(x, v / 1000, lw=2, color=col[t], label=f"{t}, validación")
        ax[0].plot(x, tr / 1000, lw=1.5, ls="--", color=col[t], label=f"{t}, entrenamiento")
    ax[0].axhline(76, color="#52514e", lw=1, ls=":"); ax[0].text(1500, 76, " meta", va="center", color="#52514e", fontsize=9)
    ax[0].set(xscale="log", title="Error según cantidad de árboles", xlabel="Árboles", ylabel="MAE (miles de USD)")
    ax[0].legend(frameon=False, fontsize=8)
    col2 = {"XGBoost": "#eb6834", "Random Forest": "#1baf7a", "Lineal": "#2a78d6"}
    for t, g in ap.groupby("modelo"):
        ax[1].plot(g.avisos, g.validacion / 1000, marker="o", ms=4, lw=2, color=col2[t], label=t)
    ax[1].axhline(76, color="#52514e", lw=1, ls=":")
    ax[1].set(title="Curva de aprendizaje (validación)", xlabel="Avisos para entrenar", ylabel="MAE (miles de USD)")
    ax[1].legend(frameon=False)
    fig.tight_layout(); fig.savefig(RAIZ / "docs/figuras/boosting.png", dpi=130)


if __name__ == "__main__":
    main()
