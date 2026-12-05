import { useRef, useState } from "react";
import { ETQ, horaS, hora, mil, nf, pct, pctS } from "../formato.js";
import { Cifras, Conf, Etiqueta, Forma, Glifo, Ico, Notas, Q, Rango, Rasgos, Vacio, useApp } from "../piezas.jsx";

export default function EnVivo({ lista, m, alertas, recien, pausa }) {
  const a = lista[0];
  const cuenta = { barata: 0, normal: 0, cara: 0 };
  lista.forEach((x) => x.etiqueta && cuenta[x.etiqueta]++);
  return (
    <>
      <section className="hero" aria-labelledby="t-ult">
        <div className={recien && !pausa ? "llega" : ""} key={a?.id} style={{ borderRadius: 12 }}>
          {a ? (
            <>
              <div className="aviso-cab">
                <span className="eyebrow">Último aviso · {a.id} · {horaS(a.t)}</span>
                <div className="aviso-tit">
                  <h2 id="t-ult">{a.tipo} en {a.zona}</h2>
                  <Conf a={a} />
                  <Etiqueta e={a.etiqueta} g />
                </div>
                <Rasgos a={a} />
              </div>
              <Cifras a={a} />
              <Rango a={a} />
              {a.adv.length > 0 && <div style={{ marginTop: 16 }}><Notas a={a} /></div>}
              <div className="motivos">
                <span className="t3">Lo que más pesó:</span>
                {a.influ.slice(0, 3).map((e) => (
                  <span className="m" key={e.dato}>
                    {e.dato} <b className={e.efecto > 0 ? "c-sube" : "c-baja"}>{pct(e.efecto)}</b>
                  </span>
                ))}
                <a className="enlace" href={`#aviso-${a.id}`} style={{ marginLeft: "auto" }}>
                  Ver detalle <Ico n="der" c="s" />
                </a>
              </div>
            </>
          ) : (
            <Vacio ico="senal">
              <p><b>Esperando el primer aviso…</b></p>
              <p className="t3">Inicia el generador con <code>.venv/bin/python generator/generador.py</code> o usa «Simular».</p>
            </Vacio>
          )}
        </div>
        <aside className="estado-lat" aria-label="Estado del sistema">
          {alertas.length ? (
            <a className="resumen-est mal" href="#vigilancia">
              <Ico n="adv" />
              {alertas.length} alerta{alertas.length > 1 ? "s" : ""} activa{alertas.length > 1 ? "s" : ""}
            </a>
          ) : (
            <span className="resumen-est bien"><Ico n="ok" />Todo en orden</span>
          )}
          <div className="kv">
            Dentro del rango <Q>Parte de los últimos 50 avisos cuyo precio cae en su rango. Se espera cerca de 80 %.</Q>
            <b>{pctS(m.cob)}</b>
          </div>
          <div className="kv">Publicado vs. estimado<b>{pct(m.ses)}</b></div>
          <div className="kv">Respuesta<b>{m.p50 == null ? "—" : Math.round(m.p50) + " ms"}</b></div>
          <div className="kv">Avisos en la sesión<b>{nf.format(lista.length)}</b></div>
        </aside>
      </section>
      <hr className="div" />
      <div className="dos-col">
        <section className="seccion" aria-labelledby="t-graf">
          <div className="cab">
            <h2 id="t-graf">Distancia al estimado</h2>
            <div className="conteo">
              {["barata", "normal", "cara"].map((e) => (
                <span className={`etq ${e}`} key={e}><Glifo e={e} /><b>{cuenta[e]}</b></span>
              ))}
            </div>
            <Q>Cada marca es un aviso, el más reciente a la derecha. Sobre 0 %: publicado más caro que el estimado. La franja es el rango normal (−30 % a +48 %). Toca una marca para abrir el aviso.</Q>
          </div>
          <Grafico lista={lista} />
        </section>
        <section className="seccion" aria-labelledby="t-rec">
          <div className="cab">
            <h2 id="t-rec">Recientes</h2>
            <a className="enlace" href="#avisos">Ver todos <Ico n="der" c="s" /></a>
          </div>
          <ul className="lista">
            {lista.slice(1, 7).map((x) => (
              <li key={x.id}>
                <a href={`#aviso-${x.id}`}>
                  <span className="l1">{x.tipo} · {x.zona}</span>
                  <span className="l2">{hora(x.t)} · {x.precio ? mil(x.precio) + " USD" : "sin precio"}</span>
                  <Etiqueta e={x.etiqueta} />
                </a>
              </li>
            ))}
          </ul>
        </section>
      </div>
      <p className="legal">
        Trabajo académico. Estima el precio <b>publicado</b>, no el de venta, y no es una tasación. Error típico del modelo: 20,4 % del precio.
      </p>
    </>
  );
}

function Grafico({ lista }) {
  const { ficha } = useApp();
  const [tip, setTip] = useState(null);
  const caja = useRef(null);
  const pts = lista.filter((a) => a.dif != null).slice(0, 50).reverse();
  if (!pts.length) return <Vacio ico="vivo"><p>Aún no hay avisos con precio.</p></Vacio>;
  const fb = ficha?.intervalo.factor_bajo ?? 0.697, fa = ficha?.intervalo.factor_alto ?? 1.476;
  const W = 720, H = 300, iz = 48, de = 10, ar = 12, ab = 26, yMin = -80, yMax = 160;
  const x = (i) => iz + (pts.length === 1 ? 0.5 : i / (pts.length - 1)) * (W - iz - de);
  const y = (v) => ar + ((yMax - Math.max(yMin, Math.min(yMax, v))) / (yMax - yMin)) * (H - ar - ab);
  const ver = (a, el) => {
    const s = caja.current.querySelector("svg").getBoundingClientRect(), r = el.getBoundingClientRect();
    setTip({ a, left: Math.max(100, Math.min(s.width - 100, r.left + r.width / 2 - s.left)), top: r.top - s.top });
  };
  return (
    <>
      <div className="graf-caja" ref={caja}>
        <svg className="graf" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Diferencia entre publicado y estimado de los últimos ${pts.length} avisos`}>
          <rect x={iz} width={W - iz - de} y={y((fa - 1) * 100)} height={y((fb - 1) * 100) - y((fa - 1) * 100)} rx="4" className="franja" />
          {[-80, -40, 0, 40, 80, 120, 160].map((v) => (
            <g key={v}>
              <line x1={iz} x2={W - de} y1={y(v)} y2={y(v)} className={v === 0 ? "cero" : "grilla"} />
              <text x={iz - 10} y={y(v) + 4} textAnchor="end">{v === 0 ? "0 %" : pct(v)}{v === yMax ? "+" : ""}</text>
            </g>
          ))}
          {pts.map((a, i) => (
            <a
              key={a.id}
              href={`#aviso-${a.id}`}
              aria-label={`${a.tipo} en ${a.zona}, ${pct(a.dif)}, ${ETQ[a.etiqueta]}`}
              onMouseEnter={(e) => ver(a, e.currentTarget)}
              onFocus={(e) => ver(a, e.currentTarget)}
              onMouseLeave={() => setTip(null)}
              onBlur={() => setTip(null)}
            >
              <Forma e={a.etiqueta} cx={x(i)} cy={y(a.dif)} r={6} cls="marca-p" />
              <circle cx={x(i)} cy={y(a.dif)} r="13" fill="transparent" />
            </a>
          ))}
          <text x={iz} y={H - 4}>antes</text>
          <text x={W - de} y={H - 4} textAnchor="end">ahora</text>
        </svg>
        {tip && (
          <div className="tip" style={{ left: tip.left, top: tip.top }}>
            <b>{tip.a.tipo} en {tip.a.zona}</b>
            {mil(tip.a.precio)} publicado · {mil(tip.a.estimado)} estimado
            <br />
            {pct(tip.a.dif)} · {ETQ[tip.a.etiqueta]}
          </div>
        )}
      </div>
      <div className="leyenda">
        {["barata", "normal", "cara"].map((e) => (
          <span className={`etq ${e}`} style={{ fontWeight: 600 }} key={e}><Glifo e={e} />{ETQ[e]}</span>
        ))}
        <span><span className="cuadro" />Rango normal</span>
        <span>Sobre +160 % se dibuja en el borde</span>
      </div>
    </>
  );
}
