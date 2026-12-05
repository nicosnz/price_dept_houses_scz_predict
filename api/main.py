import asyncio
import itertools
import json
import random
import sys
import time
from collections import deque
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from preproceso import ENTRADAS

VERSION = "v1"
MODELO = joblib.load(RAIZ / f"models/modelo_{VERSION}.joblib")
FICHA = json.loads((RAIZ / f"models/modelo_{VERSION}.json").read_text())
REF = json.loads((RAIZ / f"models/modelo_{VERSION}_referencia.json").read_text())
PRUEBA = json.loads((RAIZ / f"models/modelo_{VERSION}_prueba.json").read_text())
LIMITE_CONFIANZA = REF["confianza"]["limite_estimado"]
BAJO, ALTO = FICHA["intervalo"]["factor_bajo"], FICHA["intervalo"]["factor_alto"]
ZONAS = set(FICHA["zonas"])
NUMERICAS = ["m2Built", "m2Terrain", "bedrooms", "bathrooms", "garage", "n_comodidades", "latitude", "longitude"]
REGISTRO = RAIZ / "logs/predicciones.jsonl"
REGISTRO.parent.mkdir(exist_ok=True)

GRUPOS = {"Metros": ["m2Built"], "Terreno": ["m2Terrain"], "Dormitorios": ["bedrooms"], "Baños": ["bathrooms"],
          "Garajes": ["garage"], "Comodidades": ["n_comodidades"], "Condominio": ["condominium"],
          "Ubicación": ["latitude", "longitude"], "Zona": ["zona"], "Estado": ["estado"], "Dólar": ["dolar"],
          "Fecha": ["created_at"]}

VENTANA, MINIMO, MINIMO_PRECIO = 50, 20, 40
UMBRAL_COBERTURA, VUELTA_COBERTURA = 0.60, 0.70
UMBRAL_SESGO, VUELTA_SESGO = np.log(1.25), np.log(1.15)
UMBRAL_ADVERTENCIAS = 0.30
UMBRAL_RECHAZOS = 0.20
UMBRAL_FALTANTES = 0.30

app = FastAPI(title="Precio de inmuebles en Santa Cruz", version=VERSION)
historial = deque(maxlen=200)
ventana = deque(maxlen=VENTANA)
pedidos = deque(maxlen=VENTANA)
alertas_activas: dict[str, dict] = {}
alertas_historial = deque(maxlen=100)
rechazos_recientes = deque(maxlen=30)
conexiones: set[WebSocket] = set()
numerador = itertools.count(10001)
demo_control = {"generador": True, "ritmo": "normal", "deriva": False}


class Aviso(BaseModel):
    id_aviso: Optional[str] = None
    tipo: Literal["Casa", "Departamento"]
    zona: str = Field(min_length=1)
    m2Built: float = Field(gt=0, description="m² construidos")
    m2Terrain: Optional[float] = Field(None, ge=0, description="m² de terreno (casas)")
    bedrooms: int = Field(ge=0, le=50)
    bathrooms: int = Field(ge=0, le=50)
    garage: Optional[int] = Field(None, ge=0, le=50)
    n_comodidades: Optional[int] = Field(None, ge=0)
    condominium: Optional[bool] = None
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    created_at: Optional[date] = None
    estado: Optional[str] = None
    dolar: Optional[Literal["oficial_7", "oficial", "paralelo", "ambos", "no_dice"]] = None
    precio_publicado: Optional[float] = Field(None, gt=0, description="USD")


def advertencias(a: Aviso) -> list[str]:
    r = FICHA["rangos_train"]
    av = []
    if not r["m2Built"][0] <= a.m2Built <= r["m2Built"][1]:
        av.append(f"m² construidos fuera de lo visto al entrenar ({r['m2Built'][0]:.0f} a {r['m2Built'][1]:.0f})")
    if a.bedrooms > r["bedrooms"][1] or a.bathrooms > r["bathrooms"][1]:
        av.append("más dormitorios o baños que los vistos al entrenar")
    if a.zona not in ZONAS:
        av.append(f"zona desconocida: {a.zona}")
    if a.latitude is None or a.longitude is None:
        av.append("faltan coordenadas")
    elif not (-18.2 <= a.latitude <= -17.3 and -63.6 <= a.longitude <= -62.8):
        av.append("coordenadas fuera de Santa Cruz")
    if a.precio_publicado and not r["precio"][0] <= a.precio_publicado <= r["precio"][1]:
        av.append("precio publicado fuera de lo visto al entrenar")
    if a.tipo == "Departamento" and a.m2Built > 300 and a.bedrooms <= 1:
        av.append("posible error de metros (¿falta una coma?)")
    if a.created_at and a.created_at > date.today():
        av.append("fecha de publicación en el futuro")
    return av


def a_tabla(filas: list[dict]) -> pd.DataFrame:
    X = pd.DataFrame([{c: f.get(c) for c in ENTRADAS} for f in filas])
    X[NUMERICAS] = X[NUMERICAS].astype(float)
    return X


def explicar(fila: dict, log_estimado: float) -> list[dict]:
    tipico = REF["tipico"][fila["tipo"]]
    variantes = []
    for cols in GRUPOS.values():
        v = dict(fila)
        for c in cols:
            v[c] = tipico[c]
        variantes.append(v)
    pred = MODELO.predict(a_tabla(variantes))
    efectos = [{"dato": g, "efecto_pct": round((np.exp(log_estimado - np.log(p)) - 1) * 100, 1)}
               for g, p in zip(GRUPOS, pred)]
    efectos = [e for e in efectos if abs(e["efecto_pct"]) >= 0.5]
    return sorted(efectos, key=lambda e: -abs(e["efecto_pct"]))[:5]


def confianza(tipo: str, estimado: float) -> str:
    return "baja" if tipo == "Casa" and estimado > LIMITE_CONFIANZA else "normal"


def predecir(a: Aviso, registrar_codigo: bool = True) -> dict:
    inicio = time.perf_counter()
    fila = a.model_dump()
    fila["created_at"] = (a.created_at or date.today()).isoformat()
    fila["dolar"] = fila.get("dolar") or "no_dice"
    estimado = float(MODELO.predict(a_tabla([fila]))[0])
    t_modelo = (time.perf_counter() - inicio) * 1000
    bajo, alto = estimado * BAJO, estimado * ALTO
    etiqueta = dif = None
    if a.precio_publicado:
        p = a.precio_publicado
        etiqueta = "barata" if p < bajo else "cara" if p > alto else "normal"
        dif = (p - estimado) / estimado
    efectos = explicar(fila, np.log(estimado))
    return {
        "codigo": f"LC-{next(numerador)}" if registrar_codigo else None,
        "id_aviso": a.id_aviso, "tipo": a.tipo, "zona": a.zona, "m2": a.m2Built,
        "terreno": a.m2Terrain if a.tipo == "Casa" else None, "dormitorios": a.bedrooms,
        "banos": a.bathrooms, "garajes": a.garage, "confianza": confianza(a.tipo, estimado),
        "precio_publicado": a.precio_publicado, "estimado": round(estimado),
        "rango_bajo": round(bajo), "rango_alto": round(alto),
        "diferencia_pct": None if dif is None else round(dif * 100, 1), "etiqueta": etiqueta,
        "advertencias": advertencias(a), "influencias": efectos, "version_modelo": VERSION,
        "latencia_ms": round((time.perf_counter() - inicio) * 1000, 2), "latencia_modelo_ms": round(t_modelo, 2),
        "recibido_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "_faltantes": {"coordenadas": a.latitude is None or a.longitude is None,
                       "terreno": a.tipo == "Casa" and not (a.m2Terrain and 30 <= a.m2Terrain <= 20000),
                       "estado": a.estado is None},
    }


def estado_monitor() -> dict:
    v = list(ventana)
    con_precio = [r for r in v if r["precio_publicado"]]
    lat = sorted(r["latencia_ms"] for r in v)
    m = {"avisos_ventana": len(v), "ventana": VENTANA, "pedidos_ventana": len(pedidos),
         "con_precio": len(con_precio), "minimo_precio": MINIMO_PRECIO, "minimo": MINIMO,
         "rechazos_pct": round((1 - np.mean(pedidos)) * 100, 1) if pedidos else 0.0,
         "latencia_p50_ms": lat[len(lat) // 2] if lat else None,
         "latencia_p95_ms": lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else None}
    if con_precio:
        m["cobertura_pct"] = round(np.mean([r["etiqueta"] == "normal" for r in con_precio]) * 100, 1)
        m["sesgo_pct"] = round((np.exp(np.median([np.log(r["precio_publicado"] / r["estimado"]) for r in con_precio])) - 1) * 100, 1)
    if v:
        m["advertencias_pct"] = round(np.mean([bool(r["advertencias"]) for r in v]) * 100, 1)
        m["faltantes_pct"] = {k: round(np.mean([r["_faltantes"][k] for r in v]) * 100, 1) for k in ("coordenadas", "terreno", "estado")}
        m["m2_mediana"] = round(float(np.median([r["m2"] for r in v])))
    m["alertas_activas"] = list(alertas_activas.values())
    return m


def revisar_alertas() -> list[dict]:
    m = estado_monitor()
    condiciones = {}
    con_precio = sum(1 for r in ventana if r["precio_publicado"])
    if con_precio >= MINIMO_PRECIO:
        cob = m["cobertura_pct"] / 100
        ses = abs(np.log1p(m["sesgo_pct"] / 100))
        cob_mal = cob < (VUELTA_COBERTURA if "cobertura" in alertas_activas else UMBRAL_COBERTURA)
        ses_mal = ses > (VUELTA_SESGO if "sesgo" in alertas_activas else UMBRAL_SESGO)
        condiciones["cobertura"] = (cob_mal,
            f"Solo {m['cobertura_pct']:.0f} % de los últimos avisos cae en el rango (se espera 80 %). Posible deriva.")
        condiciones["sesgo"] = (ses_mal,
            f"Los precios publicados están {m['sesgo_pct']:+.0f} % frente a lo estimado. El mercado puede haber cambiado.")
    if m["avisos_ventana"] >= MINIMO:
        condiciones["advertencias"] = (m["advertencias_pct"] > UMBRAL_ADVERTENCIAS * 100,
            f"{m['advertencias_pct']:.0f} % de los últimos avisos tiene datos raros.")
        peor = max(m["faltantes_pct"], key=m["faltantes_pct"].get)
        condiciones["faltantes"] = (m["faltantes_pct"][peor] > UMBRAL_FALTANTES * 100,
            f"Faltan datos de {peor} en {m['faltantes_pct'][peor]:.0f} % de los últimos avisos.")
    if m["pedidos_ventana"] >= MINIMO:
        condiciones["rechazos"] = (m["rechazos_pct"] > UMBRAL_RECHAZOS * 100,
            f"{m['rechazos_pct']:.0f} % de los últimos envíos fue rechazado por datos inválidos.")
    cambios = []
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for clave, (activa, texto) in condiciones.items():
        if activa and clave not in alertas_activas:
            alertas_activas[clave] = {"clave": clave, "texto": texto, "desde": ahora, "estado": "activa"}
            cambios.append(alertas_activas[clave])
        elif activa:
            alertas_activas[clave]["texto"] = texto
        elif clave in alertas_activas:
            fin = dict(alertas_activas.pop(clave), estado="resuelta", hasta=ahora)
            cambios.append(fin)
    alertas_historial.extend(cambios)
    return cambios


def registrar(evento: dict):
    with REGISTRO.open("a") as f:
        f.write(json.dumps(evento, ensure_ascii=False, default=str) + "\n")


def motivo(e: dict) -> str:
    t, ctx = e["type"], e.get("ctx") or {}
    if t == "missing":
        return "es un dato obligatorio"
    if t == "literal_error":
        return "solo se estiman casas y departamentos" if e["loc"][-1] == "tipo" else "valor no permitido"
    if t == "greater_than":
        return f"debe ser mayor que {ctx.get('gt')}"
    if t == "greater_than_equal":
        return "no puede ser negativo" if ctx.get("ge") == 0 else f"debe ser al menos {ctx.get('ge')}"
    if t == "less_than_equal":
        return f"debe ser como máximo {ctx.get('le')}"
    if t in ("int_parsing", "int_from_float"):
        return "debe ser un número entero"
    if t == "float_parsing":
        return "debe ser un número"
    if t == "string_too_short":
        return "no puede estar vacío"
    return e["msg"]


@app.exception_handler(RequestValidationError)
async def rechazo(request: Request, exc: RequestValidationError):
    errores = [{"campo": ".".join(map(str, e["loc"][1:])), "motivo": motivo(e),
                "valor": None if e.get("input") is None or isinstance(e.get("input"), dict) else str(e["input"])[:40]}
               for e in exc.errors()]
    if request.url.path != "/predecir":
        return JSONResponse(status_code=422, content={"detalle": "datos inválidos", "errores": errores})
    pedidos.append(False)
    rechazos_recientes.append({"en": datetime.now(timezone.utc).isoformat(timespec="seconds"), "errores": errores})
    registrar({"evento": "rechazo", "en": datetime.now(timezone.utc).isoformat(), "errores": errores})
    await avisar({"evento": "rechazo", "datos": {"errores": errores}})
    for c in revisar_alertas():
        await avisar({"evento": "alerta", "datos": c})
    return JSONResponse(status_code=422, content={"detalle": "aviso rechazado", "errores": errores})


@app.get("/salud")
def salud():
    return {"estado": "ok", "version_modelo": VERSION, "fecha_modelo": FICHA["fecha"],
            "predicciones_en_memoria": len(historial),
            "intervalo": {"nivel": FICHA["intervalo"]["nivel"], "factor_bajo": BAJO, "factor_alto": ALTO},
            "error_tipico_pct": round(FICHA["metricas_test"]["error_pct_mediano"] * 100, 1)}


@app.post("/predecir")
async def predecir_aviso(aviso: Aviso):
    try:
        r = predecir(aviso)
    except Exception as e:
        registrar({"evento": "error", "en": datetime.now(timezone.utc).isoformat(), "error": repr(e),
                   "entrada": aviso.model_dump(mode="json")})
        return JSONResponse(status_code=500, content={"detalle": "no se pudo predecir este aviso"})
    pedidos.append(True)
    ventana.append(r)
    publico = {k: v for k, v in r.items() if not k.startswith("_")}
    historial.append(publico)
    registrar({"evento": "prediccion", "entrada": aviso.model_dump(mode="json"), "salida": publico})
    await avisar({"evento": "prediccion", "datos": publico})
    for c in revisar_alertas():
        await avisar({"evento": "alerta", "datos": c})
    await avisar({"evento": "monitor", "datos": estado_monitor()})
    return publico


@app.post("/estimar")
def estimar(aviso: Aviso):
    tipico = REF["tipico"][aviso.tipo]
    centro = REF["zonas"].get(aviso.zona)
    extra = {}
    if aviso.latitude is None and centro:
        extra |= {"latitude": centro["latitude"], "longitude": centro["longitude"]}
    for c in ("garage", "n_comodidades", "condominium", "estado"):
        if getattr(aviso, c) is None:
            extra[c] = tipico[c] if c != "garage" else int(tipico[c])
    if aviso.tipo == "Casa" and not aviso.m2Terrain:
        extra["m2Terrain"] = tipico["m2Terrain"]
    completo = aviso.model_copy(update=extra)
    r = predecir(completo, registrar_codigo=False)
    r["completados"] = sorted(extra)
    return {k: v for k, v in r.items() if not k.startswith("_")}


@app.get("/ficha")
def ficha():
    t = PRUEBA["modelo"]
    return {"version": VERSION, "fecha": FICHA["fecha"], "zonas": FICHA["zonas"],
            "tipico": {k: {"m2": v["m2Built"], "terreno": v["m2Terrain"], "dormitorios": v["bedrooms"],
                           "banos": v["bathrooms"], "garajes": v["garage"], "zona": v["zona"]} for k, v in REF["tipico"].items()},
            "intervalo": FICHA["intervalo"], "limite_confianza": LIMITE_CONFIANZA,
            "prueba": {"mae": t["MAE"], "error_tipico_pct": t["error_pct_mediano"] * 100, "casas": t["casas"],
                       "deptos": t["deptos"], "cuenta_simple": PRUEBA["cuenta_simple"]["MAE"],
                       "cuarto_caro": PRUEBA["por_cuarto"]["25% más caro"]["MAE"], "avisos": 564},
            "rangos": FICHA["rangos_train"]}


_demo = None


def avisos_demo() -> pd.DataFrame:
    global _demo
    if _demo is None:
        archivo = RAIZ / "data/processed/demo.csv"
        if not archivo.exists():
            raise HTTPException(404, "no están los avisos de demo (data/processed/demo.csv)")
        _demo = pd.read_csv(archivo)
    return _demo


@app.get("/demo/control")
def ver_control():
    return demo_control


@app.post("/demo/control")
async def cambiar_control(cambios: dict):
    for k, v in cambios.items():
        if k in demo_control:
            demo_control[k] = v
    await avisar({"evento": "control", "datos": demo_control})
    return demo_control


@app.get("/demo/aviso")
def aviso_demo(caso: Literal["normal", "atipico"] = "normal"):
    import generador
    rng = random.Random()
    if (RAIZ / "data/processed/demo.csv").exists():
        d = avisos_demo()
        aviso = generador.a_json(d.iloc[rng.randrange(len(d))])
    else:
        aviso = generador.aviso_ficticio(rng, rng.randrange(10**6))
        estimado = predecir(Aviso(**aviso), registrar_codigo=False)["estimado"]
        aviso["precio_publicado"] = generador.precio_ficticio(estimado, rng)
    return generador.atipico(aviso, rng) if caso == "atipico" else aviso


sys.path.insert(0, str(RAIZ / "generator"))


@app.get("/historial")
def ver_historial(n: int = 50):
    return list(historial)[-n:][::-1]


@app.get("/monitor")
def monitor():
    return estado_monitor() | {"alertas_recientes": list(alertas_historial)[-20:][::-1],
                               "rechazos_recientes": list(rechazos_recientes)[::-1]}


@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    conexiones.add(socket)
    try:
        while True:
            await socket.receive_text()
    except WebSocketDisconnect:
        conexiones.discard(socket)


async def avisar(mensaje: dict):
    caidas = []
    for c in list(conexiones):
        try:
            await asyncio.wait_for(c.send_json(mensaje), timeout=2)
        except Exception:
            caidas.append(c)
    for c in caidas:
        conexiones.discard(c)
