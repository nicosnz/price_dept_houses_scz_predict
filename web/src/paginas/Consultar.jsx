import { useEffect, useState } from "react";
import { guardar, horaS, leer } from "../formato.js";
import { Cifras, Conf, Etiqueta, Frase, Ico, Influencias, Notas, Rango, useApp } from "../piezas.jsx";
import { estimar } from "../useEnVivo.js";

const EJ = {
  depto: { tipo: "Departamento", zona: "Equipetrol", m2: 85, ter: "", dorm: 2, banos: 2, gar: 1, precio: 160000 },
  casa: { tipo: "Casa", zona: "Urubó", m2: 280, ter: 600, dorm: 4, banos: 4, gar: 2, precio: 390000 },
  coma: { tipo: "Departamento", zona: "Norte", m2: 345, ter: "", dorm: 1, banos: 1, gar: 0, precio: 36000 },
};
const VACIO = { m2: "", ter: "", dorm: "", banos: "", gar: "", precio: "" };
const COMPLETADOS = {
  latitude: "ubicación (centro de la zona)", longitude: null, garage: "garajes", n_comodidades: "comodidades",
  condominium: "condominio", estado: "estado", m2Terrain: "terreno",
};
const n = (x) => (x === "" || x == null ? null : Number(x));

function validar(d) {
  const err = {}, avi = {};
  const m2 = n(d.m2), dorm = n(d.dorm), banos = n(d.banos), gar = n(d.gar), ter = n(d.ter), precio = n(d.precio);
  if (m2 == null) err.m2 = "Escribe los metros construidos.";
  else if (!(m2 > 0)) err.m2 = "Deben ser mayores que 0.";
  else if (d.tipo === "Departamento" && m2 > 300 && dorm != null && dorm <= 1) avi.m2 = `¿Falta una coma? ¿Quisiste decir ${String(m2 / 10).replace(".", ",")} m²?`;
  else if (m2 > 2000 || m2 < 20) avi.m2 = "Fuera de lo que el sistema conoce (20 a 2.000 m²).";
  const entero = (x, k, nom, ob) => {
    if (x == null) { if (ob) err[k] = `Escribe los ${nom}.`; }
    else if (!Number.isInteger(x) || x < 0 || x > 50) err[k] = "Usa un entero de 0 a 50.";
  };
  entero(dorm, "dorm", "dormitorios", true);
  entero(banos, "banos", "baños", true);
  entero(gar, "gar", "garajes", false);
  if (ter != null && ter < 0) err.ter = "No puede ser negativo.";
  if (precio != null && !(precio > 0)) err.precio = "Debe ser mayor que 0.";
  else if (precio != null && (precio < 10000 || precio > 3000000)) avi.precio = "Fuera de 10 mil a 3 millones. ¿Sobra o falta un cero?";
  return { err, avi };
}

export default function Consultar({ resultado, setResultado }) {
  const { ficha, tostada } = useApp();
  const [d, setD] = useState(() => leer("lc-borrador", null) ?? { ...EJ.depto });
  const [tocado, setTocado] = useState(false);
  const [cargando, setCargando] = useState(false);
  useEffect(() => guardar("lc-borrador", d), [d]);
  const zonas = ficha ? [...ficha.zonas].sort() : [d.zona];
  const { err, avi } = validar(d);

  async function calcular(datos = d) {
    setCargando(true);
    try {
      const casa = datos.tipo === "Casa";
      const r = await estimar({
        tipo: datos.tipo, zona: datos.zona, m2Built: n(datos.m2), m2Terrain: casa ? n(datos.ter) : null,
        bedrooms: n(datos.dorm), bathrooms: n(datos.banos), garage: n(datos.gar), precio_publicado: n(datos.precio),
      });
      setResultado(r);
    } catch (e) {
      tostada(`No se pudo estimar: ${e.message}. ¿Está encendida la API?`);
    } finally {
      setCargando(false);
    }
  }
  function enviar(e) {
    e.preventDefault();
    setTocado(true);
    const k = Object.keys(err);
    if (k.length) {
      document.getElementById("c-" + k[0])?.focus();
      tostada(`Revisa ${k.length === 1 ? "el campo marcado" : "los " + k.length + " campos marcados"}.`);
      return;
    }
    calcular();
  }
  const cambiar = (k) => (e) => setD({ ...d, [k]: e.target.value });
  const Msg = ({ k, def = "" }) => {
    const ver = err[k] && (tocado || d[k] !== "");
    if (ver) return <div className="msg err" id={"m-" + k}><Ico n="rechazo" c="s" />{err[k]}</div>;
    if (avi[k]) return <div className="msg avi" id={"m-" + k}><Ico n="adv" c="s" />{avi[k]}</div>;
    return <div className="msg" id={"m-" + k}>{def}</div>;
  };
  const inv = (k) => (err[k] && (tocado || d[k] !== "") ? "true" : undefined);

  return (
    <div className="dos-col" style={{ gridTemplateColumns: "minmax(0,1fr) minmax(0,1fr)" }}>
      <section className="panel seccion" aria-labelledby="t-form">
        <div className="cab">
          <h2 id="t-form">Datos del inmueble</h2>
          <label className="sr" htmlFor="ej">Cargar un ejemplo</label>
          <select id="ej" value="" style={{ fontSize: ".82rem", padding: "5px 9px" }}
            onChange={(e) => { if (!e.target.value) return; const nd = { ...EJ[e.target.value] }; setD(nd); calcular(nd); }}>
            <option value="">Cargar ejemplo…</option>
            <option value="depto">Departamento en Equipetrol</option>
            <option value="casa">Casa en Urubó</option>
            <option value="coma">Con error de metros</option>
          </select>
        </div>
        <form onSubmit={enviar} noValidate>
          <div className="campos">
            <div className="campo ancho">
              <span className="lbl" id="l-tipo">Tipo</span>
              <div className="seg" role="radiogroup" aria-labelledby="l-tipo">
                {["Departamento", "Casa"].map((t) => (
                  <button type="button" role="radio" key={t} aria-pressed={d.tipo === t} aria-checked={d.tipo === t} onClick={() => setD({ ...d, tipo: t })}>
                    <Ico n={t === "Casa" ? "casa" : "depto"} c="s" />{t}
                  </button>
                ))}
              </div>
            </div>
            <div className="campo">
              <label htmlFor="c-zona">Zona</label>
              <select id="c-zona" value={d.zona} onChange={cambiar("zona")}>
                {zonas.map((z) => <option key={z}>{z}</option>)}
              </select>
            </div>
            <div className="campo">
              <label htmlFor="c-m2">Construidos</label>
              <div className="unidad"><input id="c-m2" type="number" inputMode="decimal" min="1" step="any" value={d.m2} onChange={cambiar("m2")} aria-invalid={inv("m2")} aria-describedby="m-m2" /><span>m²</span></div>
              <Msg k="m2" />
            </div>
            <div className="campo">
              <label htmlFor="c-dorm">Dormitorios</label>
              <input id="c-dorm" type="number" inputMode="numeric" min="0" max="50" step="1" value={d.dorm} onChange={cambiar("dorm")} aria-invalid={inv("dorm")} aria-describedby="m-dorm" />
              <Msg k="dorm" />
            </div>
            <div className="campo">
              <label htmlFor="c-banos">Baños</label>
              <input id="c-banos" type="number" inputMode="numeric" min="0" max="50" step="1" value={d.banos} onChange={cambiar("banos")} aria-invalid={inv("banos")} aria-describedby="m-banos" />
              <Msg k="banos" />
            </div>
            <div className="campo">
              <label htmlFor="c-gar">Garajes <span className="opc">· opcional</span></label>
              <input id="c-gar" type="number" inputMode="numeric" min="0" max="50" step="1" value={d.gar} onChange={cambiar("gar")} aria-invalid={inv("gar")} aria-describedby="m-gar" />
              <Msg k="gar" />
            </div>
            <div className="campo">
              <label htmlFor="c-ter">Terreno <span className="opc">· opcional</span></label>
              <div className="unidad"><input id="c-ter" type="number" inputMode="decimal" min="0" step="any" value={d.tipo === "Casa" ? d.ter : ""} disabled={d.tipo !== "Casa"} onChange={cambiar("ter")} aria-invalid={inv("ter")} aria-describedby="m-ter" /><span>m²</span></div>
              <Msg k="ter" def={d.tipo === "Casa" ? "Si no lo sabes, se usa uno típico." : "Solo para casas."} />
            </div>
            <div className="campo ancho">
              <label htmlFor="c-precio">Precio publicado <span className="opc">· opcional, sin él no hay etiqueta</span></label>
              <div className="unidad"><input id="c-precio" type="number" inputMode="numeric" min="1" step="any" value={d.precio} onChange={cambiar("precio")} aria-invalid={inv("precio")} aria-describedby="m-precio" /><span>USD</span></div>
              <Msg k="precio" />
            </div>
          </div>
          <div className="acciones">
            <button className="btn prim" type="submit" disabled={cargando}>{cargando ? "Estimando…" : "Estimar precio"}</button>
            <button className="btn lig" type="button" onClick={() => { setD({ ...d, ...VACIO }); setTocado(false); setResultado(null); document.getElementById("c-m2")?.focus(); }}>Vaciar</button>
          </div>
        </form>
      </section>
      <section className="seccion" aria-live="polite" aria-labelledby="t-res">
        {resultado ? <Resultado a={resultado} /> : (
          <div className="vacio">
            <Ico n="consultar" />
            <p><b>Completa los datos y pulsa «Estimar precio».</b></p>
            <p className="t3">Verás el estimado, el rango y qué datos lo movieron.</p>
          </div>
        )}
      </section>
    </div>
  );
}

function Resultado({ a }) {
  const comp = a.completados.map((c) => COMPLETADOS[c]).filter(Boolean);
  return (
    <>
      <div className="aviso-cab">
        <span className="eyebrow">Resultado · {horaS(a.t)}</span>
        <div className="aviso-tit"><h2 id="t-res">{a.tipo} en {a.zona}</h2><Conf a={a} /><Etiqueta e={a.etiqueta} g /></div>
        <Frase a={a} />
      </div>
      <Cifras a={a} rango />
      <Rango a={a} />
      <Notas a={a} />
      <h3 style={{ marginTop: 8 }}>Qué movió el estimado</h3>
      <Influencias a={a} />
      <p className="t3 peq">
        {comp.length > 0 && <>Se completó con valores típicos: {comp.join(", ")}. </>}
        La consulta no se suma al historial ni a la vigilancia.
      </p>
    </>
  );
}
