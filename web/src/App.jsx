import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { hace, leer, guardar } from "./formato.js";
import { Contexto, Ico, Logo } from "./piezas.jsx";
import { enviarAviso, useEnVivo } from "./useEnVivo.js";
import EnVivo from "./paginas/EnVivo.jsx";
import Avisos from "./paginas/Avisos.jsx";
import Detalle from "./paginas/Detalle.jsx";
import Consultar from "./paginas/Consultar.jsx";
import Vigilancia, { ALERTAS } from "./paginas/Vigilancia.jsx";
import Ayuda from "./paginas/Ayuda.jsx";

const PAGINAS = [
  { id: "en-vivo", t: "En vivo", i: "vivo", k: "1" },
  { id: "avisos", t: "Avisos", i: "avisos", k: "2" },
  { id: "consultar", t: "Consultar", i: "consultar", k: "3" },
  { id: "vigilancia", t: "Vigilancia", i: "vigilancia", k: "4" },
  { id: "ayuda", t: "Ayuda", i: "ayuda", k: "5" },
];
const PASOS = [
  { t: "Bienvenido a Lupa Cruceña", d: "Cada aviso nuevo recibe un precio estimado y una etiqueta: barata, normal o cara." },
  { t: "Revisa lo importante", d: "Filtra en Avisos. En Vigilancia verás las alertas y qué hacer con ellas." },
  { t: "Prueba la demostración", d: "Con Simular puedes enviar avisos atípicos, detener el generador o hacer subir los precios." },
];
const leerRuta = () => {
  const h = decodeURIComponent(location.hash.slice(1)) || "en-vivo";
  return PAGINAS.some((p) => p.id === h) || h.startsWith("aviso-") ? h : "en-vivo";
};

export default function App() {
  const vivo = useEnVivo();
  const { avisos, conexion, reintento, ficha, monitor, eventos, control, ultimaLlegada, nuevaAlerta, cortar, cambiarControl } = vivo;
  const [ruta, setRuta] = useState(leerRuta);
  const [congelado, setCongelado] = useState(null);
  const [tostadas, setTostadas] = useState([]);
  const [cajon, setCajon] = useState(false);
  const [paso, setPaso] = useState(null);
  const [ocultas, setOcultas] = useState(new Set());
  const [locales, setLocales] = useState({});
  const [eventosLocales, setEventosLocales] = useState([]);
  const [consulta, setConsulta] = useState(null);
  const [, setTic] = useState(0);
  const inicio = useRef(Date.now());
  const btnSim = useRef(null);

  const pausa = congelado != null;
  const lista = pausa ? congelado : avisos;

  const tostada = useCallback((texto, accion, fn) => {
    const id = Math.random();
    setTostadas((t) => [...t, { id, texto, accion, fn }]);
    setTimeout(() => setTostadas((t) => t.filter((x) => x.id !== id)), accion ? 6500 : 3200);
  }, []);
  const ir = useCallback((id) => {
    if (location.hash.slice(1) === id) setRuta(leerRuta());
    else location.hash = id;
  }, []);

  useEffect(() => {
    const f = () => { setRuta(leerRuta()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);

  useEffect(() => {
    const t = setInterval(() => setTic((x) => x + 1), 1000);
    return () => clearInterval(t);
  }, []);
  const segSinAvisos = Math.round((Date.now() - (ultimaLlegada ?? inicio.current)) / 1000);
  const condLocales = { generador: conexion === "vivo" && segSinAvisos > 20, api: conexion === "caida" || conexion === "reconectando" };
  const localesRef = useRef({});
  useEffect(() => {
    const prev = localesRef.current;
    let sig = prev;
    for (const k of Object.keys(condLocales)) {
      if (condLocales[k] && !prev[k]) {
        sig = { ...sig, [k]: { clave: k, desde: new Date().toISOString() } };
        setEventosLocales((e) => [{ tipo: "alerta", clave: k, texto: k === "api" ? "Reintentando la conexión" : "Sin avisos en 20 s", t: Date.now() }, ...e]);
      } else if (!condLocales[k] && prev[k]) {
        sig = { ...sig };
        delete sig[k];
        setEventosLocales((e) => [{ tipo: "resuelta", clave: k, t: Date.now() }, ...e]);
        setOcultas((o) => { const n = new Set(o); n.delete(k); return n; });
      }
    }
    if (sig !== prev) { localesRef.current = sig; setLocales(sig); }
  });

  useEffect(() => {
    if (nuevaAlerta) tostada(`Alerta: ${ALERTAS[nuevaAlerta.clave]?.titulo ?? nuevaAlerta.clave}`, "Ver", () => ir("vigilancia"));
  }, [nuevaAlerta, tostada, ir]);

  const textoLocal = { generador: `Último aviso ${hace(ultimaLlegada)}`, api: `Reintentando la conexión · ${reintento} s` };
  const activas = useMemo(
    () => [
      ...(monitor?.alertas_activas || []),
      ...Object.values(locales).map((a) => ({ ...a, texto: textoLocal[a.clave] })),
    ],
    [monitor, locales, reintento, ultimaLlegada, segSinAvisos]
  );
  const visibles = activas.filter((a) => !ocultas.has(a.clave));
  const todosEventos = useMemo(() => [...eventos, ...eventosLocales].sort((a, b) => b.t - a.t), [eventos, eventosLocales]);

  const m = {
    n: monitor?.pedidos_ventana ?? 0, nPred: monitor?.avisos_ventana ?? 0, conP: monitor?.con_precio ?? 0,
    cob: monitor?.cobertura_pct ?? null, ses: monitor?.sesgo_pct ?? null, adv: monitor?.advertencias_pct ?? null,
    rech: monitor?.pedidos_ventana ? monitor.rechazos_pct : null, p50: monitor?.latencia_p50_ms ?? null, p95: monitor?.latencia_p95_ms ?? null,
  };

  const alternarPausa = useCallback(() => {
    setCongelado((c) => {
      tostada(c ? "Vista reanudada." : "Vista en pausa. Los avisos se siguen analizando.");
      return c ? null : avisos.slice();
    });
  }, [avisos, tostada]);

  useEffect(() => {
    const f = (e) => {
      if (e.key === "Escape") { setCajon(false); return; }
      if (e.target.closest?.("input, select, textarea") || e.ctrlKey || e.metaKey || e.altKey) return;
      const p = PAGINAS.find((x) => x.k === e.key);
      if (p) { e.preventDefault(); ir(p.id); }
      else if (e.key === "/") { e.preventDefault(); ir("avisos"); setTimeout(() => document.getElementById("buscar")?.focus(), 30); }
      else if (e.key.toLowerCase() === "p") alternarPausa();
      else if (e.key.toLowerCase() === "s") setCajon(true);
    };
    document.addEventListener("keydown", f);
    return () => document.removeEventListener("keydown", f);
  }, [ir, alternarPausa]);

  useEffect(() => {
    if (!leer("lc-recorrido", false)) { const t = setTimeout(() => setPaso(0), 700); return () => clearTimeout(t); }
  }, []);
  const avanzar = (i) => {
    if (i == null || i >= PASOS.length) { setPaso(null); guardar("lc-recorrido", true); } else setPaso(i);
  };

  useEffect(() => {
    document.title = (visibles.length ? `(${visibles.length}) ` : "") + "Lupa Cruceña";
  }, [visibles.length]);

  const base = ruta.startsWith("aviso-") ? "avisos" : ruta;
  const pendientes = pausa ? avisos.findIndex((a) => a.id === congelado[0]?.id) : 0;
  const recien = avisos[0] && Date.now() - avisos[0].t < 1500;
  const titulo = ruta.startsWith("aviso-") ? "Detalle del aviso" : PAGINAS.find((p) => p.id === ruta)?.t;

  const NavItems = () =>
    PAGINAS.map((p) => (
      <a key={p.id} href={`#${p.id}`} aria-current={base === p.id ? "page" : undefined} aria-keyshortcuts={p.k}>
        <Ico n={p.i} />
        <span>{p.t}</span>
        {p.id === "vigilancia" && visibles.length > 0 && <span className="punto-al" aria-label={`${visibles.length} alertas`}>{visibles.length}</span>}
      </a>
    ));

  let pagina;
  if (ruta.startsWith("aviso-")) pagina = <Detalle id={ruta.slice(6)} todos={avisos} />;
  else if (ruta === "avisos") pagina = <Avisos lista={lista} todos={avisos} pausa={pausa} />;
  else if (ruta === "consultar") pagina = <Consultar resultado={consulta} setResultado={setConsulta} />;
  else if (ruta === "vigilancia")
    pagina = (
      <Vigilancia m={m} activas={activas} ocultas={ocultas} eventos={todosEventos} ultimaLlegada={ultimaLlegada} conexion={conexion}
        ocultar={(k) => { setOcultas((o) => new Set(o).add(k)); tostada("Alerta oculta.", "Deshacer", () => setOcultas((o) => { const n = new Set(o); n.delete(k); return n; })); }}
        mostrarOcultas={() => setOcultas(new Set())} />
    );
  else if (ruta === "ayuda") pagina = <Ayuda verRecorrido={() => setPaso(0)} />;
  else pagina = <EnVivo lista={lista} m={m} alertas={visibles} recien={recien} pausa={pausa} />;

  return (
    <Contexto.Provider value={{ ficha, ir, tostada }}>
      <div className="app">
        <aside className="lateral" aria-label="Navegación principal">
          <a className="marca" href="#en-vivo" aria-label="Lupa Cruceña, inicio"><Logo t={30} />Lupa Cruceña</a>
          <nav className="nav"><NavItems /></nav>
          <div className="lateral-pie">
            <b>Demostración</b>
            <span>Avisos de demo · modelo {ficha?.version ?? "—"}</span>
          </div>
        </aside>
        <div className="principal">
          <header className="barra-sup">
            <div className="barra-sup-in">
              <div className="marca-movil"><Logo t={26} />Lupa Cruceña</div>
              <div className="titulo-pag">
                {ruta.startsWith("aviso-") && (
                  <div className="migas"><a href="#avisos">Avisos</a><Ico n="der" c="s" /><span aria-current="page">{ruta.slice(6)}</span></div>
                )}
                <h1>{titulo}</h1>
              </div>
              <Estado conexion={conexion} reintento={reintento} pausa={pausa} ultimaLlegada={ultimaLlegada} />
              {pendientes > 0 && (
                <button className="btn nuevos chico" type="button" onClick={() => setCongelado(null)}>
                  {pendientes} nuevo{pendientes > 1 ? "s" : ""}
                </button>
              )}
              <button className="btn solo" type="button" aria-keyshortcuts="p" onClick={alternarPausa}
                aria-label={pausa ? "Reanudar la vista (P)" : "Pausar la vista (P)"} title={pausa ? "Reanudar (P)" : "Pausar la vista (P)"}>
                <Ico n={pausa ? "play" : "pausa"} c="s" />
              </button>
              <button className="btn" type="button" aria-keyshortcuts="s" ref={btnSim} onClick={() => setCajon(true)}>
                <Ico n="simular" c="s" /><span className="ocultar-movil">Simular</span>
              </button>
            </div>
          </header>
          <main className="contenido" tabIndex={-1}>{pagina}</main>
        </div>
      </div>
      <nav className="nav-movil" aria-label="Navegación"><NavItems /></nav>
      <div className="tostadas" aria-live="polite">
        {tostadas.map((t) => (
          <div className="tostada" key={t.id}>
            <span>{t.texto}</span>
            {t.accion && <button type="button" onClick={() => { t.fn(); setTostadas((x) => x.filter((y) => y.id !== t.id)); }}>{t.accion}</button>}
          </div>
        ))}
      </div>
      {cajon && (
        <Simular cerrar={() => { setCajon(false); btnSim.current?.focus(); }} control={control} cambiarControl={cambiarControl} cortar={cortar} tostada={tostada} ir={ir} />
      )}
      {paso != null && (
        <section className="recorrido" role="dialog" aria-labelledby="t-r" aria-describedby="d-r">
          <span className="eyebrow">{paso + 1} de {PASOS.length}</span>
          <h2 id="t-r">{PASOS[paso].t}</h2>
          <p id="d-r" className="t2">{PASOS[paso].d}</p>
          <div className="acciones">
            <button className="btn lig chico" type="button" onClick={() => avanzar(null)}>Saltar</button>
            <button className="btn prim chico" type="button" onClick={() => avanzar(paso + 1)}>{paso === PASOS.length - 1 ? "Empezar" : "Siguiente"}</button>
          </div>
        </section>
      )}
    </Contexto.Provider>
  );
}

function Estado({ conexion, reintento, pausa, ultimaLlegada }) {
  if (conexion === "conectando")
    return <span className="estado espera" role="status"><span className="dot" />Conectando…</span>;
  if (conexion !== "vivo")
    return <span className="estado espera" role="status"><span className="dot" />Reconectando <span className="t3">· {reintento} s</span></span>;
  if (pausa)
    return <span className="estado pausa" role="status"><span className="dot" />En pausa <span className="t3 ocultar-movil">· el análisis sigue</span></span>;
  return <span className="estado" role="status"><span className="dot" />En vivo <span className="t3 ocultar-movil">· {hace(ultimaLlegada)}</span></span>;
}

const IMPOSIBLES = [
  { tipo: "Oficina", zona: "Norte", m2Built: 120, bedrooms: 0, bathrooms: 1 },
  { tipo: "Departamento", zona: "Norte", m2Built: -5, bedrooms: 2, bathrooms: 1 },
  { tipo: "Casa", zona: "Norte", m2Built: 180, bathrooms: 2 },
];

function Simular({ cerrar, control, cambiarControl, cortar, tostada, ir }) {
  const cerrarRef = useRef(null);
  useEffect(() => cerrarRef.current?.focus(), []);
  const c = control ?? { generador: true, ritmo: "normal", deriva: false };

  async function enviarDemo(caso) {
    try {
      const aviso = await fetch(`/demo/aviso?caso=${caso}`).then((r) => { if (!r.ok) throw new Error(); return r.json(); });
      const a = await enviarAviso(aviso);
      if (!a) return tostada("La API rechazó el aviso.");
      if (caso === "normal") tostada("Aviso normal enviado.");
      else tostada("Aviso atípico enviado.", "Abrir", () => { cerrar(); ir("aviso-" + a.id); });
    } catch {
      tostada("No se pudo enviar. ¿Está encendida la API?");
    }
  }
  async function enviarImposible() {
    const aviso = IMPOSIBLES[Math.floor(Math.random() * IMPOSIBLES.length)];
    try {
      await enviarAviso({ ...aviso, id_aviso: "demo-imposible" });
      tostada("Envío rechazado.", "Ver", () => { cerrar(); ir("vigilancia"); });
    } catch {
      tostada("No se pudo enviar. ¿Está encendida la API?");
    }
  }
  const cambiar = async (cambios, texto) => {
    try { await cambiarControl(cambios); tostada(texto); } catch { tostada("No se pudo cambiar. ¿Está encendida la API?"); }
  };

  return (
    <>
      <div className="fondo-cajon" onClick={cerrar} />
      <aside className="cajon" role="dialog" aria-modal="true" aria-labelledby="t-sim">
        <div className="cab">
          <h2 id="t-sim">Simular</h2>
          <button className="btn lig solo" type="button" aria-label="Cerrar (Esc)" onClick={cerrar} ref={cerrarRef}><Ico n="cerrar" c="s" /></button>
        </div>
        <p className="t2 peq">Para la demostración. Los avisos salen del grupo de demo, que el modelo nunca vio; los atípicos se alteran a propósito.</p>
        <div className="grupo-sim">
          <span className="eyebrow">Enviar</span>
          <button className="btn" type="button" onClick={() => enviarDemo("normal")}><Ico n="envio" c="s" />Aviso normal</button>
          <button className="btn" type="button" onClick={() => enviarDemo("atipico")}><Ico n="adv" c="s" />Aviso atípico</button>
          <button className="btn" type="button" onClick={enviarImposible}><Ico n="rechazo" c="s" />Datos imposibles</button>
        </div>
        <div className="grupo-sim">
          <span className="eyebrow">Generador</span>
          <button className="btn" type="button" onClick={() => cambiar({ generador: !c.generador }, c.generador ? "Generador detenido. La alerta aparece a los 20 s." : "Generador encendido.")}>
            {c.generador ? <><Ico n="detener" c="s" />Detener</> : <><Ico n="play" c="s" />Encender</>}
          </button>
          <label className="sr" htmlFor="velo">Ritmo</label>
          <select id="velo" value={c.ritmo} onChange={(e) => cambiar({ ritmo: e.target.value }, e.target.value === "rapido" ? "Ritmo rápido." : "Ritmo normal.")}>
            <option value="normal">Un aviso cada 4 a 10 s</option>
            <option value="rapido">Rápido: cada 0,5 a 1 s</option>
          </select>
          <p className="t3 peq">El generador se inicia aparte: <code>.venv/bin/python generator/generador.py</code></p>
        </div>
        <div className="grupo-sim">
          <span className="eyebrow">Fallas</span>
          <button className="btn" type="button" aria-pressed={c.deriva} onClick={() => cambiar({ deriva: !c.deriva }, c.deriva ? "Precios normales." : "Los precios subirán con cada aviso.")}>
            <Ico n="deriva" c="s" />{c.deriva ? "Detener la subida de precios" : "Subir precios 3 % por aviso"}
          </button>
          <button className="btn" type="button" onClick={() => { cortar(10); cerrar(); tostada("Conexión de la pantalla cortada por 10 s."); }}>
            <Ico n="corte" c="s" />Cortar la conexión 10 s
          </button>
          <button className="btn" type="button" onClick={() => cambiar({ generador: true, ritmo: "normal", deriva: false }, "Todo normal. Las alertas se apagan cuando los datos se normalizan.")}>
            <Ico n="limpiar" c="s" />Volver a la normalidad
          </button>
        </div>
        <p className="t3 peq">Con la subida de precios y el ritmo rápido, las alertas aparecen en menos de un minuto.</p>
      </aside>
    </>
  );
}
