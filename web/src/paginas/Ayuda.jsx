import { mil, pctS } from "../formato.js";
import { Conf, Etiqueta, Ico, Rango, useApp } from "../piezas.jsx";

export default function Ayuda({ verRecorrido }) {
  const { ficha } = useApp();
  const fb = ficha?.intervalo.factor_bajo ?? 0.697, fa = ficha?.intervalo.factor_alto ?? 1.476;
  const ej = { estimado: 100000, bajo: Math.round(100000 * fb), alto: Math.round(100000 * fa) };
  const p = ficha?.prueba;
  const f2 = (v) => v.toFixed(2).replace(".", ",");
  return (
    <>
      <section className="seccion">
        <h2>Qué es Lupa Cruceña</h2>
        <div className="prosa">
          <p>
            Revisa avisos de casas y departamentos en venta en Santa Cruz de la Sierra apenas llegan. A cada uno le <strong>estima el precio publicado</strong> según
            sus características y lo marca como <strong>barato, normal o caro</strong>, para revisar primero los que se salen de lo común.
          </p>
          <p>No es un tasador: aprende de lo que piden los vendedores, no de lo que se paga.</p>
        </div>
        <div className="dos">
          <ul className="sino">
            <li className="c-ok"><Ico n="ok" c="s" /><span className="t2">Revisar primero los avisos con precios raros</span></li>
            <li className="c-ok"><Ico n="ok" c="s" /><span className="t2">Detectar datos mal cargados</span></li>
            <li className="c-ok"><Ico n="ok" c="s" /><span className="t2">Encontrar avisos muy baratos para revisar</span></li>
          </ul>
          <ul className="sino">
            <li className="c-bad"><Ico n="rechazo" c="s" /><span className="t2">Tasar un inmueble o fijar su precio</span></li>
            <li className="c-bad"><Ico n="rechazo" c="s" /><span className="t2">Conocer el precio real de venta</span></li>
            <li className="c-bad"><Ico n="rechazo" c="s" /><span className="t2">Estimar casas caras con confianza</span></li>
          </ul>
        </div>
      </section>
      <hr className="div" />
      <section className="seccion">
        <h2>Cómo leer una etiqueta</h2>
        <div className="prosa">
          <p>La raya es el <strong>estimado</strong>. La franja es el <strong>rango esperado</strong>: en 8 de cada 10 avisos parecidos, el precio publicado cae dentro.</p>
        </div>
        <div className="dos">
          <div>
            <Rango a={{ ...ej, precio: 52000, etiqueta: "barata" }} />
            <p className="t2" style={{ marginTop: 6 }}><Etiqueta e="barata" /> · el publicado queda debajo del rango.</p>
          </div>
          <div>
            <Rango a={{ ...ej, precio: 182000, etiqueta: "cara" }} />
            <p className="t2" style={{ marginTop: 6 }}><Etiqueta e="cara" /> · el publicado queda encima del rango.</p>
          </div>
        </div>
      </section>
      <hr className="div" />
      <section className="seccion">
        <div className="cab">
          <h2>Qué tan preciso es</h2>
          <span className="t3 peq">medido una sola vez con {p?.avisos ?? 564} avisos que el modelo nunca vio</span>
        </div>
        <div className="kpis">
          <div><div className="cifra-t">Error típico</div><div className="cifra-v">{p ? pctS(p.error_tipico_pct, 1) : "—"}</div><div className="t3 peq">del precio, en un aviso típico</div></div>
          <div><div className="cifra-t">Error promedio</div><div className="cifra-v">{mil(p?.mae)}<small>USD</small></div><div className="t3 peq">{mil(p?.cuenta_simple)} USD con precio por m² de la zona</div></div>
          <div><div className="cifra-t">Dentro del rango</div><div className="cifra-v">{ficha ? pctS(ficha.intervalo.cobertura_test * 100, 1) : "—"}</div><div className="t3 peq">de los avisos; se buscaba 80 %</div></div>
          <div><div className="cifra-t">Departamentos · casas</div><div className="cifra-v m">{mil(p?.deptos)} · {mil(p?.casas)}</div><div className="t3 peq">USD de error promedio</div></div>
        </div>
        <p className="t2">
          Pesan más los metros construidos, el terreno, la ubicación y los baños. En el cuarto de avisos más caros el error ronda los {mil(p?.cuarto_caro)} USD; por eso
          las casas con estimado mayor a {mil(ficha?.limite_confianza)} USD llevan la marca <Conf a={{ confianza: "baja" }} />.
        </p>
      </section>
      <hr className="div" />
      <div className="dos">
        <section className="seccion">
          <h2>Glosario</h2>
          <dl className="glosario">
            <dt>Precio publicado</dt><dd>El que pide el vendedor.</dd>
            <dt>Estimado</dt><dd>El precio esperado para un aviso con esas características.</dd>
            <dt>Rango esperado</dt><dd>De {f2(fb)} a {f2(fa)} veces el estimado.</dd>
            <dt>Dentro del rango</dt><dd>Parte de los últimos avisos cuyo precio cae en su rango.</dd>
            <dt>Advertencia</dt><dd>Un dato raro pero posible; el aviso se analiza igual.</dd>
            <dt>Rechazo</dt><dd>Un dato imposible; el aviso no se analiza.</dd>
          </dl>
        </section>
        <section className="seccion">
          <h2>Atajos de teclado</h2>
          <div className="atajos">
            <span><kbd>1</kbd>–<kbd>5</kbd></span><span>Cambiar de página</span>
            <span><kbd>/</kbd></span><span>Buscar avisos</span>
            <span><kbd>P</kbd></span><span>Pausar o reanudar la vista</span>
            <span><kbd>S</kbd></span><span>Abrir la simulación</span>
            <span><kbd>Esc</kbd></span><span>Cerrar paneles</span>
          </div>
          <div><button className="btn" type="button" onClick={verRecorrido}><Ico n="play" c="s" />Ver el recorrido</button></div>
        </section>
      </div>
      <p className="legal">
        Trabajo académico; no es una tasación ni una recomendación de compra o venta. El modelo se entrenó con avisos de InfoCasas Bolivia, usados con aprobación del
        docente, solo con fines académicos y sin datos personales. La demostración usa avisos reservados que el modelo nunca vio.
      </p>
    </>
  );
}
