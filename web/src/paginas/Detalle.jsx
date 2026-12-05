import { horaS, mil, pct } from "../formato.js";
import { Cifras, Conf, Etiqueta, Frase, Ico, Influencias, Notas, Q, Rango, useApp } from "../piezas.jsx";

export default function Detalle({ id, todos }) {
  const { ficha } = useApp();
  const i = todos.findIndex((a) => a.id === id), a = todos[i];
  if (!a)
    return (
      <div className="vacio">
        <Ico n="avisos" />
        <p><b>No encontramos el aviso {id}.</b></p>
        <p className="t3">La pantalla guarda los últimos 300 avisos analizados.</p>
        <a className="btn" href="#avisos">Volver a Avisos</a>
      </div>
    );
  const mas = todos[i - 1], menos = todos[i + 1];
  const Nav = ({ b, t, dir }) => {
    const cont = dir === "izq" ? <><Ico n="izq" c="s" />{t}</> : <>{t}<Ico n="der" c="s" /></>;
    return b ? <a className="btn chico" href={`#aviso-${b.id}`} aria-label={t}>{cont}</a> : <span className="btn chico" aria-disabled="true">{cont}</span>;
  };
  const errorTipo = a.tipo === "Casa" ? ficha?.prueba.casas : ficha?.prueba.deptos;
  return (
    <>
      <section className="seccion" aria-labelledby="t-ver">
        <div className="aviso-cab">
          <div className="cab">
            <span className="eyebrow">{a.id} · recibido {horaS(a.t)}</span>
            <div className="acciones"><Nav b={menos} t="Anterior" dir="izq" /><Nav b={mas} t="Siguiente" dir="der" /></div>
          </div>
          <div className="aviso-tit"><h2 id="t-ver">{a.tipo} en {a.zona}</h2><Conf a={a} /><Etiqueta e={a.etiqueta} g /></div>
          <Frase a={a} />
        </div>
        <Cifras a={a} rango />
        <Rango a={a} />
        <Notas a={a} />
      </section>
      <hr className="div" />
      <div className="dos-col">
        <section className="seccion" aria-labelledby="t-inf">
          <div className="cab">
            <h2 id="t-inf">Qué movió el estimado</h2>
            <Q>Cuánto cambiaría el estimado si ese dato fuera el de un inmueble típico. Es una relación que aprendió el modelo, no una causa comprobada.</Q>
          </div>
          <Influencias a={a} />
        </section>
        <section className="seccion" aria-labelledby="t-ficha">
          <h2 id="t-ficha">Ficha</h2>
          <Ficha a={a} />
          <h3 style={{ marginTop: 8 }}>Confiabilidad</h3>
          {a.confianza === "baja" ? (
            <div className="nota">
              <Ico n="info" c="s" />
              <span><b>Confianza baja.</b> En las casas más caras el error promedio ronda los {mil(ficha?.prueba.cuarto_caro)} USD.</span>
              <span className="h">Úsalo solo como referencia.</span>
            </div>
          ) : (
            <p className="t2">En {a.tipo === "Casa" ? "casas" : "departamentos"}, el error promedio medido es de <b>{mil(errorTipo)} USD</b>.</p>
          )}
          <details className="tec">
            <summary>Datos técnicos</summary>
            <dl>
              <dt>Modelo</dt><dd>{a.version}</dd>
              <dt>Respuesta</dt><dd>{String(a.lat).replace(".", ",")} ms</dd>
              <dt>Diferencia exacta</dt><dd>{pct(a.dif, 1)}</dd>
              {a.origen && <><dt>Código de origen</dt><dd>{a.origen}</dd></>}
              {a.atipico && <><dt>Simulación</dt><dd>{a.atipico}</dd></>}
            </dl>
          </details>
        </section>
      </div>
    </>
  );
}

export function Ficha({ a }) {
  const nf = new Intl.NumberFormat("es-BO", { maximumFractionDigits: 1 });
  return (
    <dl className="ficha">
      <div><dt><Ico n={a.tipo === "Casa" ? "casa" : "depto"} c="s" />Tipo</dt><dd>{a.tipo}</dd></div>
      <div><dt><Ico n="ubicacion" c="s" />Zona</dt><dd>{a.zona}</dd></div>
      <div><dt><Ico n="metros" c="s" />Construidos</dt><dd>{nf.format(a.m2)} m²</dd></div>
      {a.tipo === "Casa" && <div><dt><Ico n="terreno" c="s" />Terreno</dt><dd>{a.ter ? nf.format(a.ter) + " m²" : "—"}</dd></div>}
      <div><dt><Ico n="cama" c="s" />Dormitorios</dt><dd>{a.dorm}</dd></div>
      <div><dt><Ico n="bano" c="s" />Baños</dt><dd>{a.banos}</dd></div>
      <div><dt><Ico n="auto" c="s" />Garajes</dt><dd>{a.gar ?? "—"}</dd></div>
    </dl>
  );
}
