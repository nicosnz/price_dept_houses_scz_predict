<div align="center">

<img src="web/public/logo.svg" alt="Lupa Cruceña" width="88">

# Lupa Cruceña

**Detección en tiempo real de avisos inmobiliarios caros o baratos en Santa Cruz de la Sierra, Bolivia**

Un modelo de regresión estima el precio publicado de cada casa o departamento y una aplicación web lo marca como **barato**, **normal** o **caro**, explica el resultado y avisa cuando el mercado cambia.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.9-F7931E?logo=scikitlearn&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-WebSocket-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-7-646CFF?logo=vite&logoColor=white)

<img src="capturas/en-vivo.png" alt="Página En vivo de Lupa Cruceña" width="900">

<sub>Las capturas usan avisos ficticios.</sub>

</div>

---

## Contenido

- [Resultados](#resultados)
- [Funcionalidades](#funcionalidades)
- [Arquitectura](#arquitectura)
- [Instalación](#instalación)
- [Uso](#uso)
- [API](#api)
- [Metodología](#metodología)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Datos y aviso legal](#datos-y-aviso-legal)
- [Limitaciones](#limitaciones)

## Resultados

Medidos **una sola vez** con 564 avisos que el modelo nunca vio, frente a una referencia simple: precio típico por m² del tipo y la zona × metros construidos.

| Medida | Modelo | Referencia simple |
|---|---:|---:|
| Error promedio (MAE) | **62.725 USD** | 71.701 USD |
| Error típico, en % del precio | **20,4 %** | 21,8 % |
| R² | **0,727** | 0,674 |
| Error en departamentos | **36.387 USD** | 37.612 USD |
| Error en casas | **79.822 USD** | 93.828 USD |
| Precios dentro del rango del 80 % | **80,3 %** | — |

- El modelo se equivoca un **12,5 % menos** que la referencia. Con un 95 % de confianza, la mejora está entre 410 y 15.170 USD.
- La aplicación responde en **11 a 31 ms** por aviso.

> **Para qué sirve:** como filtro para revisar primero los avisos con precios fuera de lo común. **No es un tasador.**

## Funcionalidades

| Página | Qué hace |
|---|---|
| **En vivo** | Último aviso con su precio estimado, rango esperado, etiqueta y los datos que más pesaron; gráfico de los últimos 50 avisos |
| **Avisos** | Historial con búsqueda, filtros por etiqueta, tipo, zona y advertencias, orden y paginación |
| **Detalle** | Ficha del aviso, resumen en una frase, influencia de cada dato y confiabilidad de la estimación |
| **Consultar** | Formulario para estimar un inmueble a mano, con validación y advertencias en el momento |
| **Vigilancia** | Alertas con su significado y qué hacer, medidores de salud del modelo y registro de eventos |
| **Ayuda** | Cómo leer una etiqueta, precisión medida, glosario y atajos de teclado |

**Qué más incluye:**
- **Explicaciones:** cuánto cambiaría el estimado si cada dato fuera el de un inmueble típico.
- **Confianza baja:** marca las casas con un estimado mayor a 320.000 USD, donde el error es mucho mayor.
- **Validación en dos niveles:**
  - Los datos imposibles se rechazan con el motivo.
  - Los datos raros pero posibles se procesan con una advertencia, por ejemplo «¿falta una coma en los metros?».
- **Alertas automáticas:** se activan cuando hay pocos precios dentro del rango, precios lejos del estimado, muchos datos raros o faltantes, muchos rechazos, cuando no llegan avisos o cuando se corta la conexión. Se apagan solas cuando la situación se normaliza.
- **Panel «Simular»:** envía avisos normales, atípicos o imposibles, detiene o acelera el generador, sube los precios para provocar una deriva y corta la conexión. Sirve para la demostración.
- **Diseño adaptable:** funciona en computadora y en celular. Tiene modo oscuro automático y atajos de teclado (`1`–`5`, `/`, `P`, `S`, `Esc`).

<table>
  <tr>
    <td><img src="capturas/detalle.png" alt="Detalle de un aviso"></td>
    <td><img src="capturas/consultar.png" alt="Consulta manual"></td>
  </tr>
  <tr>
    <td align="center"><sub>Detalle de un aviso con posible error de metros</sub></td>
    <td align="center"><sub>Consulta manual</sub></td>
  </tr>
  <tr>
    <td><img src="capturas/vigilancia.png" alt="Vigilancia con alertas"></td>
    <td><img src="capturas/avisos.png" alt="Historial de avisos"></td>
  </tr>
  <tr>
    <td align="center"><sub>Vigilancia durante una subida de precios</sub></td>
    <td align="center"><sub>Historial de avisos</sub></td>
  </tr>
</table>

## Arquitectura

```mermaid
flowchart LR
    G["Generador<br/>generator/generador.py"] -- "POST /predecir<br/>cada 4 a 10 s" --> A["API FastAPI<br/>api/main.py"]
    A -- "GET /demo/control" --> G
    M[("Modelo v1<br/>models/modelo_v1.joblib")] --> A
    A --> L[("Registro JSONL<br/>logs/")]
    A -- "WebSocket /ws" --> P["Pantalla React<br/>web/"]
    P -- "POST /estimar · /demo/*" --> A
```

- El modelo y su preparación se cargan **una sola vez**, al iniciar la API. No se reentrena en línea.
- Cada predicción se envía a la pantalla por **WebSocket** apenas ocurre.
- Un monitor revisa los últimos 50 avisos y decide cuándo activar o apagar las alertas.

## Instalación

**Requisitos:** Python 3.12 y Node.js 20 o superior.

```bash
git clone <url-del-repositorio>
cd precio_inmuebles_predict

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

cd web && npm install && cd ..
```

## Uso

Abre tres terminales en la carpeta del proyecto:

```bash
.venv/bin/uvicorn api.main:app --port 8000      # API
cd web && npm run dev                            # pantalla en http://localhost:5173
.venv/bin/python generator/generador.py          # un aviso cada 4 a 10 s
```

Si no está `data/processed/demo.csv`, el generador envía **avisos ficticios**. Para forzarlo, usa `--ficticios`.

**Escenarios de prueba del generador:**

```bash
.venv/bin/python generator/generador.py --escenario atipicos --prob 1 --cantidad 3
.venv/bin/python generator/generador.py --escenario faltantes --prob 0.5
.venv/bin/python generator/generador.py --escenario deriva --deriva 3 --min 0.5 --max 1 --cantidad 60
.venv/bin/python generator/generador.py --rafaga 200 --cantidad 200
```

## API

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/predecir` | Analiza un aviso: estimado, rango, etiqueta, confianza, advertencias e influencias. Se registra y cuenta para el monitor |
| `POST` | `/estimar` | Igual que `/predecir`, pero no se registra. Completa los datos faltantes con valores típicos |
| `GET` | `/ficha` | Zonas, inmueble típico, rango y errores medidos del modelo |
| `GET` | `/historial?n=50` | Últimos avisos analizados |
| `GET` | `/monitor` | Estado de los últimos 50 avisos, alertas activas y rechazos recientes |
| `GET` | `/salud` | Versión del modelo y estado del servicio |
| `GET` `POST` | `/demo/control` | Controles de la demostración: generador, ritmo y deriva |
| `GET` | `/demo/aviso` | Un aviso de prueba, normal o atípico |
| `WS` | `/ws` | Eventos en vivo: `prediccion`, `rechazo`, `alerta`, `monitor`, `control` |

**Ejemplo de uso:**

```bash
curl -X POST localhost:8000/estimar -H "Content-Type: application/json" -d '{
  "tipo": "Departamento", "zona": "Equipetrol",
  "m2Built": 85, "bedrooms": 2, "bathrooms": 2, "precio_publicado": 160000
}'
```

La documentación interactiva queda disponible en `http://localhost:8000/docs`.

## Metodología

1. **Datos.** Se descargaron 6.416 avisos de casas y departamentos en venta, de forma respetuosa: 5 s entre páginas y sin datos personales. Tras la limpieza quedaron **2.798 avisos** publicados desde 2025. Se corrigieron metros cargados sin coma decimal, verificados en la web.
2. **Separación por grupos.** Los avisos del mismo punto del mapa o con datos idénticos quedaron en el mismo grupo:
   - entrenamiento: 1.955 avisos;
   - prueba final: 564 avisos;
   - demostración: 279 avisos.
3. **Preparación.** Un `Pipeline` de scikit-learn aplica:
   - logaritmo del precio y de los metros;
   - distancia al centro de la ciudad;
   - meses desde la publicación;
   - codificación de tipo, zona, estado y tipo de dólar;
   - estandarización.

   Todo lo que se aprende de los datos sale solo del grupo de entrenamiento.
4. **Comparación de modelos.** Se compararon siete tipos de modelos con los mismos 5 folds y con validación anidada:
   - lineal, KNN y SVR;
   - árbol de decisión y Random Forest;
   - Gradient Boosting y XGBoost.
5. **Modelo final.** Regresión polinomial de grado 2 con Ridge (α = 10). Tuvo el menor error en validación anidada (80.307 USD), memoriza poco y es fácil de explicar.
6. **Prueba final.** Se usó una sola vez. El script se niega a repetirla.
7. **Rango del 80 %.** Va de 0,70 a 1,48 veces el estimado. Se calibró con los errores de entrenamiento y se comprobó en la prueba final.

**Reproducir el flujo completo** (requiere descargar los datos):

```bash
.venv/bin/python scraper/descargar_todo.py      # unos 45 minutos
.venv/bin/python src/preparar_datos.py
.venv/bin/python src/linea_base.py
.venv/bin/python src/eda.py
.venv/bin/python src/modelo_lineal.py           # también: modelo_no_lineal, modelo_bagging, modelo_boosting
.venv/bin/python src/comparacion_final.py
.venv/bin/python src/modelo_final.py
.venv/bin/python src/referencia_monitoreo.py
```

## Estructura del repositorio

```
api/          API FastAPI: predicción, explicaciones, monitor, alertas y WebSocket
generator/    Generador de avisos con escenarios de prueba
models/       Modelo entrenado, ficha, métricas de la prueba final y valores de referencia
scraper/      Descarga de avisos y etiquetado del tipo de dólar
src/          Limpieza, preparación, modelos y evaluación
web/          Pantalla «Lupa Cruceña» en React + Vite
capturas/     Imágenes de este README
```

## Datos y aviso legal

> Proyecto académico. **No es una tasación ni una recomendación de compra o venta.** El modelo estima el **precio publicado** en avisos, no el precio real de venta.

- **Fuente de los datos:** avisos públicos de InfoCasas Bolivia, usados con aprobación del docente y solo con fines académicos.
- **Datos no incluidos:** los términos del sitio no permiten republicar su información, por eso **los datos no están en este repositorio** y la aplicación está pensada para correr en local.
- **Privacidad:** no se guardaron nombres, teléfonos, correos, descripciones ni fotos.
- **Capturas:** todas las imágenes de este README usan avisos ficticios.

## Limitaciones

- **Casas caras:** el error es alto. En el 25 % de avisos más caros ronda los 154.000 USD.
- **Tipo de dólar:** el 63 % de los avisos no indica si usa el dólar oficial o el paralelo.
- **Datos que faltan:** el estado real, las terminaciones y la ubicación exacta del inmueble.
- **Una sola fuente:** los avisos de otros portales pueden ser distintos.
- **Desactualización:** los precios y el tipo de cambio varían. Conviene reentrenar si el rango deja de contener el 70 % de los precios.

---

<div align="center">
<sub>Proyecto final de Machine Learning · Ruta A: regresión · Santa Cruz de la Sierra, 2026 · Autor: <a href="https://github.com/nicosnz">nicosnz</a></sub>
</div>
