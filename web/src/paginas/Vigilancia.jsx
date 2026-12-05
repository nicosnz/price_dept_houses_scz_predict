import { useState } from "react";
import { hace, hora, horaS, pct, pctS } from "../formato.js";
import { Ico, Medidor, Q } from "../piezas.jsx";

export const ALERTAS = {
  cobertura: { grav: "alta", titulo: "Pocos precios dentro del rango", significa: "Lo normal es que 8 de cada 10 precios caigan en su rango. Ahora caen muchos menos: el mercado o los datos cambiaron.", hacer: "Revisar si cambió el tipo de dólar o los precios de la zona. Si sigue, reentrenar el modelo." },
  sesgo: { grav: "alta", titulo: "Precios publicados lejos del estimado", significa: "El aviso del medio está más de 25 % por encima o por debajo de lo estimado. Puede ser una subida general de precios.", hacer: "Comparar con la semana anterior. Si es una tendencia, reentrenar el modelo." },
  advertencias: { grav: "media", titulo: "Muchos avisos con datos raros", significa: "Más de 3 de cada 10 avisos tienen advertencias, como metros sospechosos o zonas desconocidas.", hacer: "Abrir algunos avisos con advertencias y revisar la fuente." },
  faltantes: { grav: "media", titulo: "Faltan datos en muchos avisos", significa: "A más de 3 de cada 10 avisos les falta el mismo dato: coordenadas, terreno o estado.", hacer: "Revisar la fuente de los avisos: puede haber cambiado el formato." },
  rechazos: { grav: "media", titulo: "Muchos avisos rechazados", significa: "Más de 2 de cada 10 envíos llegan con datos imposibles o incompletos.", hacer: "Revisar el proceso que envía los avisos: puede haber cambiado el formato." },
  generador: { grav: "media", titulo: "No llegan avisos nuevos", significa: "Pasaron más de 20 s sin avisos. Lo normal es uno cada 4 a 10 s.", hacer: "Verificar que el generador esté encendido." },
  api: { grav: "alta", titulo: "Sin conexión con el servicio", significa: "La pantalla no recibe respuestas; los avisos no se están analizando.", hacer: "La pantalla reintenta sola. Si no vuelve en un minuto, reiniciar la API." },
};
const IE = { alerta: ["adv", "c-bad"], resuelta: ["ok", "c-ok"], rechazo: ["rechazo", "c-warn"], atipico: ["simular", "c-info"] };

export default function Vigilancia({ m, activas, ocultas, ocultar, mostrarOcultas, eventos, ultimaLlegada, conexion }) {
  const [fe, setFe] = useState("todo");
  const vis = activas.filter((a) => !ocultas.has(a.clave));
  const ocul = activas.length - vis.length;
  const evs = eventos
    .filter((e) => fe === "todo" || (fe === "alertas" && ["alerta", "resuelta"].includes(e.tipo)) || (fe === "rechazos" && e.tipo === "rechazo") || (fe === "atipicos" && e.tipo === "atipico"))
    .slice(0, 60);
  const textoEvento = (e) =>
    e.tipo === "alerta" ? `${ALERTAS[e.clave]?.titulo ?? "Alerta"} · ${e.texto}` : e.tipo === "resuelta" ? `Resuelta · ${ALERTAS[e.clave]?.titulo ?? e.clave}` : e.texto;
  return (
    <>
      <section className="seccion" aria-labelledby="t-al">
        <div className="cab">
          <h2 id="t-al">{vis.length ? `${vis.length} alerta${vis.length > 1 ? "s" : ""} activa${vis.length > 1 ? "s" : ""}` : "Sin alertas"}</h2>
          {ocul > 0 && <button className="btn lig chico" type="button" onClick={mostrarOcultas}>Mostrar {ocul} oculta{ocul > 1 ? "s" : ""}</button>}
        </div>
        {vis.length ? (
          vis.map((a) => {
            const d = ALERTAS[a.clave] ?? { grav: "media", titulo: a.clave, significa: "", hacer: "" };
            return (
              <article className={`alerta ${d.grav}`} key={a.clave}>
                <div className="cab">
                  <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
                    <span className={d.grav === "alta" ? "c-bad" : "c-warn"}><Ico n={d.grav === "alta" ? "adv" : "info"} /></span>
                    <h3>{d.titulo}</h3>
                    <span className={`grav ${d.grav}`}>{d.grav === "alta" ? "Importante" : "Revisar"}</span>
                  </div>
                  <button className="btn lig chico" type="button" onClick={() => ocultar(a.clave)}>Ocultar</button>
                </div>
                <dl>
                  <dt>Ahora</dt><dd>{a.texto} · desde {hora(a.desde)}</dd>
                  <dt>Qué significa</dt><dd>{d.significa}</dd>
                  <dt>Qué hacer</dt><dd>{d.hacer}</dd>
                </dl>
              </article>
            );
          })
        ) : (
          <p className="t2"><Ico n="ok" c="s c-ok" /> Todo funciona como se espera. Las alertas aparecen aquí y se apagan solas cuando la situación se normaliza.</p>
        )}
      </section>
      <hr className="div" />
      <section className="seccion" aria-labelledby="t-med">
        <div className="cab">
          <h2 id="t-med">Salud de las predicciones</h2>
          <span className="t3 peq">últimos {m.n} envíos</span>
          <Q>Las alertas de precio esperan al menos 40 avisos con precio: con menos, el azar mueve demasiado los números. Los umbrales se eligieron simulando 5.000 grupos de avisos normales.</Q>
        </div>
        <div className="medidores">
          <Medidor titulo="Dentro del rango" v={m.cob} min={0} max={100} u={60} meta={80} mal="bajo" fmt={(v) => pctS(v)} nota="Se espera 80 %. Alerta bajo 60 %, se apaga en 70 %." listo={m.conP >= 40} />
          <Medidor titulo="Publicado frente a estimado" v={m.ses} min={-50} max={50} u={25} meta={0} mal="abs" fmt={(v) => pct(v)} nota="Alerta si se aleja más de 25 %, se apaga bajo 15 %." listo={m.conP >= 40} />
          <Medidor titulo="Con datos raros" v={m.adv} min={0} max={100} u={30} mal="alto" fmt={(v) => pctS(v)} nota="Alerta sobre 30 %." listo={m.nPred >= 20} />
          <Medidor titulo="Rechazados" v={m.rech} min={0} max={100} u={20} mal="alto" fmt={(v) => pctS(v)} nota="Alerta sobre 20 %." listo={m.n >= 20} />
        </div>
        <div className="rasgos">
          <span><Ico n="rayo" c="s" />Respuesta {m.p50 == null ? "—" : Math.round(m.p50) + " ms"} (95 % bajo {m.p95 == null ? "—" : Math.round(m.p95) + " ms"})</span>
          <span><Ico n="reloj" c="s" />Último aviso {hace(ultimaLlegada)}</span>
          <span><Ico n="senal" c="s" />Conexión {conexion === "vivo" ? "estable" : "caída"}</span>
        </div>
      </section>
      <hr className="div" />
      <section className="seccion" aria-labelledby="t-ev">
        <div className="cab">
          <h2 id="t-ev">Registro</h2>
          <div className="seg" role="group" aria-label="Filtrar registro">
            {[["todo", "Todo"], ["alertas", "Alertas"], ["rechazos", "Rechazos"], ["atipicos", "Atípicos"]].map(([k, t]) => (
              <button type="button" key={k} aria-pressed={fe === k} onClick={() => setFe(k)}>{t}</button>
            ))}
          </div>
        </div>
        {evs.length ? (
          <ul className="linea-t">
            {evs.map((e, i) => (
              <li key={i}>
                <span className="h">{horaS(e.t)}</span>
                <span className={IE[e.tipo][1]}><Ico n={IE[e.tipo][0]} c="s" /></span>
                <span>
                  {textoEvento(e)}
                  {e.id && <> · <a href={`#aviso-${e.id}`}>{e.id}</a></>}
                  {e.extra && <span className="sec">Valor recibido: {e.extra.valor} · Qué hacer: {e.extra.hacer}</span>}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="t3">No hay eventos de este tipo.</p>
        )}
      </section>
    </>
  );
}
