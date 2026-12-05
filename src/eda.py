from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor

from comparar_limpieza import evaluar
from preproceso import ENTRADAS, NUMERICAS, CrearVariables

RAIZ = Path(__file__).resolve().parents[1]
FIG = RAIZ / "docs/figuras"
AZUL, NARANJA = "#2a78d6", "#eb6834"
COLOR = {"Casa": AZUL, "Departamento": NARANJA}
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "text.color": "#0b0b0b",
    "axes.labelcolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e",
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c9c8c3",
    "axes.titleweight": "bold", "axes.titlesize": 11, "font.size": 10})


def guardar(fig, nombre):
    fig.tight_layout()
    fig.savefig(FIG / nombre, dpi=130)
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(RAIZ / "data/processed/train.csv")
    X = CrearVariables().fit_transform(d[ENTRADAS])

    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    ax[0].hist(d.precio / 1000, bins=50, color=AZUL, edgecolor="#fcfcfb")
    ax[0].set(title="Precio: muchos bajos y pocos muy altos", xlabel="Miles de USD", ylabel="Avisos")
    ax[1].hist(np.log(d.precio), bins=40, color=AZUL, edgecolor="#fcfcfb")
    ax[1].set(title="Logaritmo del precio: más parejo", xlabel="log(USD)", ylabel="Avisos")
    guardar(fig, "precio.png")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for t, g in d.groupby("tipo"):
        ax.scatter(g.m2Built, g.precio / 1000, s=14, alpha=.45, color=COLOR[t], label=t, linewidths=0)
    ax.set(xscale="log", yscale="log", title="A más metros, más precio",
           xlabel="m² construidos (escala log)", ylabel="Miles de USD (escala log)")
    ax.legend(frameon=False)
    guardar(fig, "metros_precio.png")

    pm2 = d.precio / d.m2Built
    z = pm2.groupby(d.zona).agg(["median", "size"]).sort_values("median")
    fig, ax = plt.subplots(figsize=(7, 4.8))
    ax.barh([f"{i} ({int(n)})" for i, n in zip(z.index, z["size"])], z["median"], color=AZUL, height=.6)
    for i, v in enumerate(z["median"]):
        ax.text(v + 15, i, f"{v:,.0f}".replace(",", "."), va="center", color="#52514e", fontsize=9)
    ax.set(title="Precio mediano por m² según zona (avisos)", xlabel="USD por m²")
    guardar(fig, "zonas.png")

    cols = [c for c in NUMERICAS if c not in ("lat", "lon")]
    c = X[cols].assign(precio=d.precio).corr("spearman")
    fig, ax = plt.subplots(figsize=(7.4, 6.2))
    mapa = matplotlib.colors.LinearSegmentedColormap.from_list("div", [NARANJA, "#f0efec", AZUL])
    im = ax.imshow(c, cmap=mapa, vmin=-1, vmax=1)
    ax.set_xticks(range(len(c)), c.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(c)), c.index)
    for i in range(len(c)):
        for j in range(len(c)):
            v = c.iloc[i, j]
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=8,
                    color="white" if v > .7 else "#0b0b0b")
    ax.set_title("Correlación de Spearman")
    fig.colorbar(im, shrink=.75)
    guardar(fig, "correlaciones.png")

    e = {"Precio normal": d.precio - evaluar(d, log_y=False, usar_log=False)}
    p = evaluar(d)
    e["log del precio"] = np.log(d.precio) - np.log(p)
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.9))
    pn = evaluar(d, log_y=False, usar_log=False)
    ax[0].scatter(pn / 1000, e["Precio normal"] / 1000, s=10, alpha=.4, color=AZUL, linewidths=0)
    ax[0].set(title="Precio normal: el error crece", xlabel="Estimado (miles de USD)", ylabel="Error (miles de USD)")
    ax[1].scatter(np.log(p), e["log del precio"], s=10, alpha=.4, color=AZUL, linewidths=0)
    ax[1].set(title="Con logaritmo: el error es más parejo", xlabel="log del estimado", ylabel="Error en log")
    for a in ax:
        a.axhline(0, color="#52514e", lw=1)
    guardar(fig, "residuos.png")

    print("asimetría precio", round(d.precio.skew(), 2), "log", round(np.log(d.precio).skew(), 2))
    D = X[NUMERICAS].fillna(X[NUMERICAS].median())
    C = sm.add_constant(D.join(pd.get_dummies(X[["tipo", "zona"]], drop_first=True).astype(float)))
    print("VIF", {k: round(variance_inflation_factor(C.values, C.columns.get_loc(k)), 1)
                  for k in NUMERICAS})
    Dn = CrearVariables(False).fit_transform(d[ENTRADAS])[NUMERICAS]
    Cn = C.assign(**Dn.fillna(Dn.median()))
    for n, y, M in (("normal", d.precio, Cn), ("log", np.log(d.precio), C)):
        r = sm.OLS(y, M).fit()
        bp = het_breuschpagan(r.resid, M)
        print(n, "R2", round(r.rsquared, 3), "BP LM", round(bp[0], 1), "p", f"{bp[1]:.1e}",
              "curtosis", round(stats.kurtosis(r.resid), 1),
              "asim", round(stats.skew(r.resid), 2), "DW", round(sm.stats.durbin_watson(r.resid), 2))
    X0 = CrearVariables().fit_transform(d[ENTRADAS])
    print("nulos", X0.isna().mean().round(3)[lambda s: s > 0].to_dict())
    print("por dólar, USD/m2", pm2.groupby([d.tipo, d.dolar]).median().round().to_dict())


if __name__ == "__main__":
    main()
