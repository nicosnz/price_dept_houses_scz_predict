import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin, clone
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, Ridge
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder

from evaluacion import RAIZ, anidada, cargar_train, con_log, metricas, predecir_cv
from preproceso import CATEGORICAS, ENTRADAS, NUMERICAS, CrearVariables, crear_preproceso


class PorTipo(BaseEstimator, TransformerMixin):

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return np.hstack([X[:, :-1], X[:, :-1] * X[:, -1:], X[:, -1:]])


def prep_tipo(grado=1):
    num = [("nulos", SimpleImputer(strategy="median")), ("escala", StandardScaler())]
    if grado > 1:
        num += [("poli", PolynomialFeatures(grado, include_bias=False)), ("escala2", StandardScaler())]
    cat = [c for c in CATEGORICAS if c != "tipo"]
    ct = ColumnTransformer([
        ("num", Pipeline(num), NUMERICAS),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20, sparse_output=False), cat),
        ("tipo", OneHotEncoder(categories=[["Casa", "Departamento"]], drop=["Departamento"], sparse_output=False), ["tipo"]),
    ])
    return [("variables", CrearVariables()), ("columnas", ct)]


def prep_poli(grado=2):
    ct = crear_preproceso()
    ct.named_steps["columnas"].transformers[0] = ("num", Pipeline([
        ("nulos", SimpleImputer(strategy="median")), ("escala", StandardScaler()),
        ("poli", PolynomialFeatures(grado, include_bias=False)), ("escala2", StandardScaler())]), NUMERICAS)
    return ct


def base(reg):
    return con_log(make_pipeline(crear_preproceso(), reg))


def tipo(reg):
    return con_log(Pipeline(prep_tipo() + [("por_tipo", PorTipo()), ("reg", reg)]))


def poli(reg):
    return con_log(make_pipeline(prep_poli(), reg))


ALFAS = [0.1, 1, 10, 100, 300]
CANDIDATOS = {"lineal simple": base(LinearRegression())}
for a in ALFAS:
    CANDIDATOS[f"ridge a={a}"] = base(Ridge(a))
    CANDIDATOS[f"por tipo, ridge a={a}"] = tipo(Ridge(a))
    CANDIDATOS[f"polinomial 2, ridge a={a}"] = poli(Ridge(a))
for a in (0.0003, 0.001, 0.003, 0.01):
    CANDIDATOS[f"lasso a={a}"] = base(Lasso(a, max_iter=20000))
    CANDIDATOS[f"elasticnet a={a}"] = base(ElasticNet(a, l1_ratio=.5, max_iter=20000))


def main():
    pd.set_option("display.width", 250, "display.max_columns", 30)
    d = cargar_train()
    filas, preds = {}, {}
    for n, m in CANDIDATOS.items():
        preds[n], t = predecir_cv(m, d)
        filas[n] = metricas(d, preds[n], t)
    T = pd.DataFrame(filas).T.sort_values("MAE")
    print(T.round(3).to_string())
    T.to_csv(RAIZ / "docs/nivel4a_resultados.csv")
    mejor = T.index[0]

    anid, elegidos = anidada(CANDIDATOS, d)
    print("\nANIDADA elegidos:", elegidos)
    print(pd.Series(metricas(d, anid)).round(3).to_dict())

    m = base(Ridge(1)).fit(d[ENTRADAS], d.precio)
    nom = m.regressor_[0].named_steps["columnas"].get_feature_names_out()
    print(pd.Series(m.regressor_[1].coef_, nom).sort_values(key=abs, ascending=False).round(3).head(22).to_string())

    p = preds[mejor]; e = p - d.precio
    q = pd.qcut(p, 4, labels=["25% más barato", "segundo", "tercero", "25% más caro"])
    print(pd.DataFrame({"mae": e.abs().groupby(q).mean(), "sesgo": e.groupby(q).mean(), "n": e.groupby(q).size()}).round(0))
    print("Peores 1%: % del error total", round(e.abs().nlargest(len(d)//100).sum() / e.abs().sum(), 3))
    plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(6, 5))
    for t, c in (("Casa", "#2a78d6"), ("Departamento", "#eb6834")):
        s = d.tipo == t
        ax.scatter(d.precio[s] / 1000, p[s] / 1000, s=12, alpha=.45, color=c, label=t, linewidths=0)
    ax.plot([15, 3000], [15, 3000], color="#52514e", lw=1)
    ax.set(xscale="log", yscale="log", xlabel="Publicado (miles de USD)", ylabel="Estimado (miles de USD)",
           title=f"Publicado y estimado: {mejor}")
    ax.legend(frameon=False); fig.tight_layout(); fig.savefig(RAIZ / "docs/figuras/lineal.png", dpi=130)


if __name__ == "__main__":
    main()
