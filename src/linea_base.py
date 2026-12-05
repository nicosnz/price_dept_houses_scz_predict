from pathlib import Path

import numpy as np
import pandas as pd

d = pd.read_csv(Path(__file__).resolve().parents[1] / "data/processed/train.csv")
d["pm2"] = d.precio / d.m2Built
d["pred"] = np.nan
maes = []
for k in sorted(d.fold.unique()):
    a, b = d[d.fold != k], d[d.fold == k]
    assert not set(a.grupo) & set(b.grupo)
    med = a.groupby(["tipo", "zona"]).pm2.median().rename("m")
    m = b.join(med, on=["tipo", "zona"]).m
    m = m.fillna(b.tipo.map(a.groupby("tipo").pm2.median()))
    d.loc[b.index, "pred"] = m * b.m2Built
    maes.append((d.pred[b.index] - b.precio).abs().mean())
e = d.pred - d.precio
print("avisos:", len(d), "| precio mediano:", d.precio.median())
print("MAE por fold:", np.round(maes), "| promedio", round(np.mean(maes)), "desvío", round(np.std(maes, ddof=1)))
print(f"MAE {e.abs().mean():.0f} | error absoluto mediano {e.abs().median():.0f} | RMSE {np.sqrt((e**2).mean()):.0f} | R2 {1-(e**2).sum()/((d.precio-d.precio.mean())**2).sum():.3f}")
print(f"error % mediano {(e.abs()/d.precio).median():.1%}")
d["ae"], d["ape"] = e.abs(), e.abs() / d.precio
for c in ("tipo", "dolar"):
    print(d.groupby(c).agg(n=("ae", "size"), mae=("ae", "mean"), precio_mediano=("precio", "median"), ape=("ape", "median")).round(2))
print(d.tipo.value_counts().to_dict(), d.dolar.value_counts(normalize=True).round(3).to_dict())
