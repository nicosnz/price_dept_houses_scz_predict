import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ENTRADAS = ["m2Built", "m2Terrain", "bedrooms", "bathrooms", "garage", "n_comodidades",
            "condominium", "latitude", "longitude", "created_at", "tipo", "zona", "estado", "dolar"]
CENTRO = (-17.7834, -63.1821)
NUMERICAS = ["m2", "terreno", "dormitorios", "banos", "garajes", "comodidades",
             "condominio", "km_centro", "lat", "lon", "meses"]
CATEGORICAS = ["tipo", "zona", "estado", "dolar"]


class CrearVariables(BaseEstimator, TransformerMixin):

    def __init__(self, usar_log=True):
        self.usar_log = usar_log

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        casa = X["tipo"] == "Casa"
        terreno = X["m2Terrain"].where(casa & X["m2Terrain"].between(30, 20_000))
        la, lo = X["latitude"], X["longitude"]
        bien = la.between(-18.2, -17.3) & lo.between(-63.6, -62.8)
        la, lo = la.where(bien), lo.where(bien)
        f = np.log if self.usar_log else (lambda v: v)
        return pd.DataFrame({
            "m2": f(X["m2Built"].astype(float)), "terreno": f(terreno.astype(float)),
            "dormitorios": X["bedrooms"], "banos": X["bathrooms"], "garajes": X["garage"],
            "comodidades": X["n_comodidades"],
            "condominio": X["condominium"].fillna(False).astype(float),
            "km_centro": np.hypot((la - CENTRO[0]) * 111.2, (lo - CENTRO[1]) * 105.9),
            "lat": la, "lon": lo,
            "meses": (pd.to_datetime(X["created_at"]) - pd.Timestamp("2025-01-01")).dt.days / 30.4,
            "tipo": X["tipo"], "zona": X["zona"],
            "estado": X["estado"].fillna("No dice"), "dolar": X["dolar"].replace("ambos", "no_dice"),
        }, index=X.index)


def crear_preproceso(numericas=None, categoricas=None, usar_log=True):
    num = NUMERICAS if numericas is None else numericas
    cat = CATEGORICAS if categoricas is None else categoricas
    columnas = ColumnTransformer([
        ("num", Pipeline([("nulos", SimpleImputer(strategy="median")), ("escala", StandardScaler())]), num),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20,
                              sparse_output=False), cat),
    ])
    return Pipeline([("variables", CrearVariables(usar_log)), ("columnas", columnas)])
