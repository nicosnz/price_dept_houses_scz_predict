import { useEffect, useState } from "react";
import { ETQ, guardar, hora, leer, nf, pct, usd } from "../formato.js";
import { Etiqueta, Glifo, Ico, useApp } from "../piezas.jsx";

export const FILTROS0 = { q: "", etiqueta: "todas", tipo: "todos", zona: "todas", adv: false };
const POR = 15;
const VAL = { t: (a) => a.t, m2: (a) => a.m2, precio: (a) => a.precio ?? -1, estimado: (a) => a.estimado, dif: (a) => a.dif ?? -999 };

export default function Avisos({ lista, todos, pausa }) {
  const { ir } = useApp();
  const [f, setF] = useState(() => ({ ...FILTROS0, ...leer("lc-filtros", {}) }));
  const [orden, setOrden] = useState({ col: "t", dir: -1 });
  const [pagina, setPagina] = useState(1);
  useEffect(() => guardar("lc-filtros", f), [f]);
  const cambiar = (c) => { setF((v) => ({ ...v, ...c })); setPagina(1); };

  const zonas = [...new Set(todos.map((a) => a.zona))].sort();
  const qq = f.q.trim().toLowerCase();
  const l = lista
    .filter((a) => (f.etiqueta === "todas" || a.etiqueta === f.etiqueta) && (f.tipo === "todos" || a.tipo === f.tipo) &&
      (f.zona === "todas" || a.zona === f.zona) && (!f.adv || a.adv.length) && (!qq || `${a.id} ${a.zona} ${a.tipo}`.toLowerCase().includes(qq)))
    .sort((a, b) => (VAL[orden.col](a) - VAL[orden.col](b)) * orden.dir);
  const pags = Math.max(1, Math.ceil(l.length / POR));
  const pag = Math.min(pagina, pags);
  const desde = (pag - 1) * POR, vis = l.slice(desde, desde + POR);

  const chips = [];
  if (f.q) chips.push(["q", `«${f.q}»`]);
  if (f.etiqueta !== "todas") chips.push(["etiqueta", ETQ[f.etiqueta] + "s"]);
  if (f.tipo !== "todos") chips.push(["tipo", f.tipo]);
  if (f.zona !== "todas") chips.push(["zona", f.zona]);
  if (f.adv) chips.push(["adv", "Con advertencias"]);

  const th = (c, t, n) => {
    const act = orden.col === c;
    return (
      <th key={c} className={n ? "n" : ""} aria-sort={act ? (orden.dir > 0 ? "ascending" : "descending") : undefined}>
        <button type="button" onClick={() => setOrden({ col: c, dir: orden.col === c ? -orden.dir : -1 })}>
          {t}
          <Ico n={act ? (orden.dir > 0 ? "orden-a" : "orden-d") : "orden"} c="s" />
        </button>
      </th>
    );
  };

  return (
    <section className="seccion" aria-label="Avisos analizados">
      <div className="herr">
        <div className="busca">
          <Ico n="buscar" c="s" />
          <label className="sr" htmlFor="buscar">Buscar</label>
          <input id="buscar" type="search" placeholder="Buscar por código, zona o tipo" value={f.q} onChange={(e) => cambiar({ q: e.target.value })} aria-keyshortcuts="/" />
        </div>
        <div className="seg" role="group" aria-label="Etiqueta">
          {["todas", "barata", "normal", "cara"].map((e) => (
            <button type="button" key={e} aria-pressed={f.etiqueta === e} onClick={() => cambiar({ etiqueta: e })}>
              {e === "todas" ? "Todas" : <><Glifo e={e} />{ETQ[e] + (e === "normal" ? "es" : "s")}</>}
            </button>
          ))}
        </div>
        <label className="sr" htmlFor="f-tipo">Tipo</label>
        <select id="f-tipo" value={f.tipo} onChange={(e) => cambiar({ tipo: e.target.value })}>
          <option value="todos">Todos los tipos</option>
          <option>Casa</option>
          <option>Departamento</option>
        </select>
        <label className="sr" htmlFor="f-zona">Zona</label>
        <select id="f-zona" value={f.zona} onChange={(e) => cambiar({ zona: e.target.value })}>
          <option value="todas">Todas las zonas</option>
          {zonas.map((z) => <option key={z}>{z}</option>)}
        </select>
        <label className="check">
          <input type="checkbox" checked={f.adv} onChange={(e) => cambiar({ adv: e.target.checked })} />
          Con advertencias
        </label>
      </div>
      <div className="seccion">
        {(chips.length > 0 || pausa) && (
          <div className="chips">
            {chips.map(([k, t]) => (
              <span className="chip" key={k}>
                {t}
                <button type="button" aria-label={`Quitar filtro ${t}`} onClick={() => cambiar({ [k]: FILTROS0[k] })}><Ico n="cerrar" c="s" /></button>
              </span>
            ))}
            {chips.length > 0 && <button className="btn lig chico" type="button" onClick={() => cambiar(FILTROS0)}>Limpiar</button>}
            {pausa && <span className="t3" style={{ marginLeft: "auto" }}><Ico n="pausa" c="s" /> Vista en pausa: no se suman avisos nuevos</span>}
          </div>
        )}
        {vis.length ? (
          <>
            <div className="tabla-caja">
              <table>
                <thead>
                  <tr>
                    {th("t", "Hora")}<th>Inmueble</th>{th("m2", "m²", true)}{th("precio", "Publicado", true)}
                    {th("estimado", "Estimado", true)}{th("dif", "Diferencia", true)}<th>Etiqueta</th><th><span className="sr">Notas</span></th>
                  </tr>
                </thead>
                <tbody>
                  {vis.map((a) => (
                    <tr key={a.id} onClick={(e) => !e.target.closest("a") && ir("aviso-" + a.id)}>
                      <td className="t2">{hora(a.t)}</td>
                      <td><a href={`#aviso-${a.id}`}>{a.tipo} · {a.zona}</a><span className="sec">{a.id}</span></td>
                      <td className="n">{nf.format(a.m2)}</td>
                      <td className="n">{usd(a.precio)}</td>
                      <td className="n t2">{usd(a.estimado)}</td>
                      <td className="n">{pct(a.dif)}</td>
                      <td><Etiqueta e={a.etiqueta} /></td>
                      <td>
                        {a.adv.length > 0 && <span className="c-warn" title={a.adv.map((w) => w.t).join(" · ")} aria-label={`${a.adv.length} advertencia`}><Ico n="adv" c="s" /></span>}
                        {a.confianza === "baja" && <span className="c-warn" title="Confianza baja" aria-label="Confianza baja"><Ico n="info" c="s" /></span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="paginas">
              <span>{desde + 1}–{desde + vis.length} de {nf.format(l.length)}</span>
              <div className="acciones">
                <button className="btn chico" type="button" disabled={pag <= 1} aria-label="Página anterior" onClick={() => setPagina(pag - 1)}><Ico n="izq" c="s" /></button>
                <span>{pag} / {pags}</span>
                <button className="btn chico" type="button" disabled={pag >= pags} aria-label="Página siguiente" onClick={() => setPagina(pag + 1)}><Ico n="der" c="s" /></button>
              </div>
            </div>
          </>
        ) : (
          <div className="vacio">
            <Ico n="buscar" />
            <p><b>{lista.length ? "Ningún aviso coincide." : "Todavía no hay avisos analizados."}</b></p>
            {lista.length > 0 && <><p className="t3">Prueba con menos filtros u otra palabra.</p><button className="btn" type="button" onClick={() => cambiar(FILTROS0)}>Limpiar filtros</button></>}
          </div>
        )}
      </div>
    </section>
  );
}
