import { createContext, useContext, useEffect, useId, useRef, useState } from "react";
import { ETQ, mil, nf, pct, pl, usd } from "./formato.js";

export const Contexto = createContext({ ficha: null, ir: () => {}, tostada: () => {} });
export const useApp = () => useContext(Contexto);

export const Ico = ({ n, c = "" }) => (
  <svg className={`ico ${c}`} aria-hidden="true">
    <use href={`#i-${n}`} />
  </svg>
);

export const Logo = ({ t = 30 }) => <img src="/logo.svg" width={t} height={t} alt="" />;

export function Forma({ e, cx = 5, cy = 5, r = 5, cls = "" }) {
  const c = `m-${e || "normal"} ${cls}`;
  if (e === "barata") return <path className={c} d={`M${cx - r} ${cy - r * 0.75}L${cx + r} ${cy - r * 0.75}L${cx} ${cy + r * 0.95}Z`} />;
  if (e === "cara") return <path className={c} d={`M${cx - r} ${cy + r * 0.75}L${cx + r} ${cy + r * 0.75}L${cx} ${cy - r * 0.95}Z`} />;
  return <circle className={c} cx={cx} cy={cy} r={r * 0.8} />;
}
export const Glifo = ({ e }) => (
  <svg viewBox="0 0 10 10" aria-hidden="true">
    <Forma e={e} />
  </svg>
);

export function Etiqueta({ e, g = false }) {
  if (!e) return <span className="etq sin">Sin precio</span>;
  return (
    <span className={`etq ${e} ${g ? "g" : ""}`}>
      <Glifo e={e} />
      {ETQ[e]}
    </span>
  );
}

export function Conf({ a }) {
  const { ficha } = useApp();
  if (a.confianza !== "baja") return null;
  return (
    <span className="conf" title={`En las casas más caras el error promedio ronda los ${mil(ficha?.prueba.cuarto_caro)} USD`}>
      <Ico n="info" c="s" />
      Confianza baja
    </span>
  );
}

export function Q({ children }) {
  const [abierto, setAbierto] = useState(false);
  const id = useId();
  const ref = useRef(null);
  useEffect(() => {
    if (!abierto) return;
    const fuera = (e) => !ref.current?.contains(e.target) && setAbierto(false);
    const esc = (e) => e.key === "Escape" && setAbierto(false);
    document.addEventListener("click", fuera);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("click", fuera);
      document.removeEventListener("keydown", esc);
    };
  }, [abierto]);
  return (
    <span className="q" ref={ref}>
      <button className="qbtn" type="button" aria-expanded={abierto} aria-controls={id} aria-label="Qué significa" onClick={() => setAbierto(!abierto)}>
        <Ico n="ayuda" c="s" />
      </button>
      <span className="qtxt" id={id} role="tooltip" hidden={!abierto}>
        {children}
      </span>
    </span>
  );
}

export function Rango({ a }) {
  const vals = [a.bajo, a.alto, a.estimado, a.precio].filter((v) => v != null);
  const min = Math.min(...vals) * 0.9, max = Math.max(...vals) * 1.05, W = 520;
  const x = (v) => 20 + ((v - min) / (max - min)) * (W - 40);
  const fuera = a.etiqueta && a.etiqueta !== "normal";
  const desc = `Rango esperado de ${usd(a.bajo)} a ${usd(a.alto)}; estimado ${usd(a.estimado)}${
    a.precio ? "; publicado " + usd(a.precio) + (fuera ? ", fuera del rango" : ", dentro del rango") : ""
  }.`;
  return (
    <svg className="rango" viewBox={`0 0 ${W} 84`} role="img" aria-label={desc}>
      <line x1="20" x2={W - 20} y1="38" y2="38" className="eje" />
      <rect x={x(a.bajo)} y="28" width={x(a.alto) - x(a.bajo)} height="20" rx="10" className="franja" />
      <line x1={x(a.estimado)} x2={x(a.estimado)} y1="22" y2="54" className="est" />
      <text x={x(a.estimado)} y="70" textAnchor="middle" className="fuerte">estimado</text>
      {x(a.alto) - x(a.bajo) > 190 && (
        <>
          <text x={x(a.bajo) + 4} y="70" textAnchor="start">{mil(a.bajo)}</text>
          <text x={x(a.alto) - 4} y="70" textAnchor="end">{mil(a.alto)}</text>
        </>
      )}
      {a.precio != null && (
        <>
          <text x={x(a.precio)} y="12" textAnchor="middle" className="fuerte">publicado</text>
          <Forma e={a.etiqueta} cx={x(a.precio)} cy={38} r={8} cls="marca-p" />
        </>
      )}
    </svg>
  );
}

function explica(dato, a, v, tip) {
  if (!tip) return "";
  const t = tip[a.tipo];
  switch (dato) {
    case "Metros": return `${nf.format(a.m2)} m², frente a ${nf.format(t.m2)} m² de uno típico.`;
    case "Terreno": return a.ter ? `${nf.format(a.ter)} m² de terreno, frente a ${nf.format(t.terreno)} m².` : "Sin dato de terreno: se usó uno típico.";
    case "Baños": return `${pl(a.banos, "baño")}, frente a ${t.banos}.`;
    case "Garajes": return a.gar == null ? "Sin dato de garajes." : `${pl(a.gar, "garaje")}, frente a ${t.garajes}.`;
    case "Dormitorios": return `${pl(a.dorm, "dormitorio")}, frente a ${t.dormitorios}.`;
    case "Zona": return `${a.zona}, frente a ${t.zona}.`;
    case "Ubicación": return `Su punto en el mapa, frente al de uno típico: allí los precios suelen ser ${v > 0 ? "más altos" : "más bajos"}.`;
    case "Comodidades": return "Cantidad de comodidades del aviso (piscina, parrillero…).";
    case "Condominio": return "Estar o no en un condominio.";
    case "Estado": return "El estado declarado del inmueble.";
    case "Dólar": return "El tipo de dólar que menciona el aviso.";
    case "Fecha": return "Cuándo se publicó: los precios cambian con el tiempo.";
    default: return "";
  }
}

export function Influencias({ a, conTexto = true }) {
  const { ficha } = useApp();
  if (!a.influ.length) return <p className="t2">Se parece mucho a un inmueble típico.</p>;
  const tope = Math.max(10, ...a.influ.map((e) => Math.abs(e.efecto)));
  return (
    <>
      <ul className="influ">
        {a.influ.map((e) => {
          const w = (Math.min(Math.abs(e.efecto), tope) / tope) * 50, sube = e.efecto > 0;
          return (
            <li key={e.dato}>
              <span className="nom">{e.dato}</span>
              <span className="bi" role="img" aria-label={`${sube ? "Sube" : "Baja"} ${pct(e.efecto)}`}>
                <span className={`rel ${sube ? "sube" : "baja"}`} style={sube ? { left: "50%", width: w + "%" } : { left: 50 - w + "%", width: w + "%" }} />
              </span>
              <span className={`v ${sube ? "c-sube" : "c-baja"}`}>{pct(e.efecto)}</span>
              {conTexto && <span className="exp">{explica(e.dato, a, e.efecto, ficha?.tipico)}</span>}
            </li>
          );
        })}
      </ul>
      <p className="t3 peq" style={{ marginTop: 14 }}>
        Comparado con {a.tipo === "Casa" ? "una casa típica" : "un departamento típico"}. <span className="c-sube">Naranja</span> sube el
        estimado, <span className="c-baja">azul</span> lo baja. Es una relación, no una causa.
      </p>
    </>
  );
}

export function Notas({ a }) {
  if (!a.adv.length) return null;
  return (
    <div style={{ display: "grid", gap: 8 }}>
      {a.adv.map((w, i) => (
        <div className="nota" key={i}>
          <Ico n="adv" c="s" />
          <span>
            <b>{w.t}.</b> {w.d}
          </span>
          {w.h && <span className="h">{w.h}</span>}
        </div>
      ))}
    </div>
  );
}

export function Rasgos({ a }) {
  return (
    <div className="rasgos">
      <span><Ico n="metros" c="s" />{nf.format(a.m2)} m²</span>
      {a.ter ? <span><Ico n="terreno" c="s" />{nf.format(a.ter)} m² terreno</span> : null}
      <span><Ico n="cama" c="s" />{pl(a.dorm, "dormitorio")}</span>
      <span><Ico n="bano" c="s" />{pl(a.banos, "baño")}</span>
      <span><Ico n="auto" c="s" />{a.gar == null ? "garajes —" : pl(a.gar, "garaje")}</span>
    </div>
  );
}

export const UsdN = ({ v }) => (v == null ? "—" : <>{nf.format(Math.round(v))}<small>USD</small></>);

export function Cifras({ a, rango = false }) {
  const { ficha } = useApp();
  const fb = ficha ? ficha.intervalo.factor_bajo.toFixed(2).replace(".", ",") : "0,70";
  const fa = ficha ? ficha.intervalo.factor_alto.toFixed(2).replace(".", ",") : "1,48";
  return (
    <div className="cifras">
      <div><div className="cifra-t">Publicado</div><div className="cifra-v"><UsdN v={a.precio} /></div></div>
      <div><div className="cifra-t">Estimado</div><div className="cifra-v"><UsdN v={a.estimado} /></div></div>
      {rango ? (
        <div>
          <div className="cifra-t">
            Rango esperado <Q>En 8 de cada 10 avisos parecidos, el precio publicado cae aquí: de {fb} a {fa} veces el estimado.</Q>
          </div>
          <div className="cifra-v m">{mil(a.bajo)} – {mil(a.alto)}</div>
        </div>
      ) : (
        <div><div className="cifra-t">Diferencia</div><div className="cifra-v">{pct(a.dif)}</div></div>
      )}
    </div>
  );
}

export function Frase({ a }) {
  if (!a.precio) return <p className="veredicto">Sin precio publicado. El estimado es de <b>{usd(a.estimado)}</b>.</p>;
  const d = Math.abs(a.dif).toFixed(0);
  if (a.etiqueta === "cara")
    return <p className="veredicto">El precio publicado está <b>{d} % por encima</b> del estimado y <b>fuera del rango</b> esperado. Conviene revisarlo.</p>;
  if (a.etiqueta === "barata")
    return <p className="veredicto">El precio publicado está <b>{d} % por debajo</b> del estimado y <b>fuera del rango</b> esperado. Puede ser una oportunidad o un error de carga.</p>;
  return <p className="veredicto">El precio publicado está {d} % {a.dif >= 0 ? "por encima" : "por debajo"} del estimado, <b>dentro del rango</b> esperado.</p>;
}

export function Medidor({ titulo, v, min, max, u, meta, mal: tipoMal, fmt, nota, listo }) {
  const W = 400, x = (val) => 2 + ((Math.max(min, Math.min(max, val)) - min) / (max - min)) * (W - 4);
  const mal = v != null && listo && (tipoMal === "bajo" ? v < u : tipoMal === "alto" ? v > u : Math.abs(v) > u);
  const zonas = tipoMal === "bajo" ? [[min, u]] : tipoMal === "alto" ? [[u, max]] : [[min, -u], [u, max]];
  const base = tipoMal === "abs" ? x(0) : x(min);
  const marcas = tipoMal === "abs" ? [-u, u] : [u];
  return (
    <div className="medidor">
      <div className="cab">
        <h3>{titulo}</h3>
        {!listo ? (
          <span className="est-chip espera"><Ico n="reloj" c="s" />Juntando datos</span>
        ) : mal ? (
          <span className="est-chip mal"><Ico n="adv" c="s" />Fuera de lo normal</span>
        ) : (
          <span className="est-chip bien"><Ico n="ok" c="s" />Normal</span>
        )}
      </div>
      <div className="v">{v == null ? "—" : fmt(v)}</div>
      <svg viewBox={`0 0 ${W} 34`} role="img" aria-label={`${titulo}: ${v == null ? "sin datos" : fmt(v)}. ${nota}`}>
        <rect x="2" y="6" width={W - 4} height="8" rx="4" className="pista" />
        {zonas.map(([a, b]) => <rect key={a} x={x(a)} y="6" width={x(b) - x(a)} height="8" rx="4" className="zona-mal" />)}
        {v != null && <rect x={Math.min(base, x(v))} y="6" width={Math.max(4, Math.abs(x(v) - base))} height="8" rx="4" className={`val ${mal ? "mal" : ""}`} />}
        {marcas.map((m) => (
          <g key={m}>
            <line x1={x(m)} x2={x(m)} y1="1" y2="19" className="umbral" />
            <text x={x(m)} y="31" textAnchor="middle">{tipoMal === "abs" ? pct(m) : m + " %"}</text>
          </g>
        ))}
        {meta != null && <line x1={x(meta)} x2={x(meta)} y1="2" y2="18" className="meta" />}
      </svg>
      <p className="t3 peq">{nota}{meta != null ? " La raya verde marca lo esperado." : ""}</p>
    </div>
  );
}

export function Vacio({ ico, children }) {
  return (
    <div className="vacio">
      <Ico n={ico} />
      {children}
    </div>
  );
}
