import { useCallback, useEffect, useRef, useState } from "react";
import { nf } from "./formato.js";

const MAXIMO = 300;

const ATIPICOS = {
  precio_x5: "precio multiplicado por 5",
  precio_div5: "precio dividido entre 5",
  coma_perdida: "metros sin coma decimal",
  zona_nueva: "zona que no existe en el entrenamiento",
  fuera_de_ciudad: "coordenadas fuera de Santa Cruz",
  mansion: "mansión de 3.500 m²",
};

function advertencia(texto, r) {
  const s = texto.toLowerCase();
  if (s.startsWith("posible error de metros"))
    return {
      t: "Posible error de metros",
      d: `${nf.format(r.m2)} m² con ${r.dormitorios} dormitorio${r.dormitorios === 1 ? "" : "s"} es muy raro en un departamento. Puede faltar una coma.`,
      h: "Revisa los metros en el aviso original.",
    };
  if (s.startsWith("zona desconocida"))
    return { t: "Zona desconocida", d: `«${r.zona}» no estaba en los datos de entrenamiento.`, h: "Toma el estimado como orientativo." };
  if (s.startsWith("m² construidos fuera"))
    return { t: "Metros fuera de lo conocido", d: `El modelo aprendió con ${texto.slice(texto.indexOf("(") + 1, -1)} m².`, h: "El estimado puede estar muy lejos de la realidad." };
  if (s.startsWith("precio publicado fuera"))
    return { t: "Precio fuera de lo conocido", d: "Los avisos de entrenamiento iban de 16 mil a 2,9 millones de USD.", h: "Revisa si sobra o falta un cero." };
  if (s.startsWith("coordenadas fuera"))
    return { t: "Ubicación fuera de Santa Cruz", d: "Las coordenadas del aviso caen fuera de la ciudad; se usó una ubicación típica.", h: "Revisa la ubicación en el aviso original." };
  if (s.startsWith("faltan coordenadas"))
    return { t: "Faltan coordenadas", d: "El aviso no trae ubicación; se usó una típica.", h: "El estimado pierde precisión." };
  if (s.startsWith("más dormitorios"))
    return { t: "Más ambientes que los conocidos", d: "Tiene más dormitorios o baños que los avisos de entrenamiento.", h: "Toma el estimado como orientativo." };
  if (s.startsWith("fecha"))
    return { t: "Fecha en el futuro", d: "La fecha de publicación es posterior a hoy.", h: "Revisa la fecha del aviso." };
  return { t: texto.charAt(0).toUpperCase() + texto.slice(1), d: "", h: "" };
}

export function normalizar(r) {
  const caso = Object.keys(ATIPICOS).find((k) => r.id_aviso?.endsWith("-" + k));
  return {
    id: r.codigo || r.id_aviso || "sin-codigo",
    origen: r.id_aviso,
    t: r.recibido_en ? Date.parse(r.recibido_en) : Date.now(),
    tipo: r.tipo, zona: r.zona, m2: r.m2, ter: r.terreno ?? null,
    dorm: r.dormitorios, banos: r.banos, gar: r.garajes ?? null,
    precio: r.precio_publicado, estimado: r.estimado, bajo: r.rango_bajo, alto: r.rango_alto,
    etiqueta: r.etiqueta, dif: r.diferencia_pct,
    influ: (r.influencias || []).map((e) => ({ dato: e.dato, efecto: e.efecto_pct })),
    adv: (r.advertencias || []).map((a) => advertencia(a, r)),
    confianza: r.confianza || "normal",
    lat: r.latencia_ms, version: r.version_modelo,
    completados: r.completados || [],
    atipico: caso ? ATIPICOS[caso] : null,
  };
}

const CAMPOS = { tipo: "Tipo", m2Built: "Metros construidos", bedrooms: "Dormitorios", bathrooms: "Baños", zona: "Zona", precio_publicado: "Precio" };
function rechazoEvento(errores, t = Date.now()) {
  const e = errores[0] || { campo: "?", motivo: "dato inválido" };
  const campo = CAMPOS[e.campo] || e.campo;
  const falta = /obligatorio/i.test(e.motivo);
  return {
    tipo: "rechazo", t,
    texto: `Rechazado · ${campo}: ${e.motivo}`,
    extra: { valor: e.valor ?? "vacío", hacer: falta ? `completar ${campo.toLowerCase()}` : e.campo === "tipo" ? "descartar el aviso" : "corregir el dato en el origen" },
  };
}

export function useEnVivo() {
  const [avisos, setAvisos] = useState([]);
  const [conexion, setConexion] = useState("conectando");
  const [ficha, setFicha] = useState(null);
  const [monitor, setMonitor] = useState(null);
  const [eventos, setEventos] = useState([]);
  const [control, setControl] = useState(null);
  const [ultimaLlegada, setUltimaLlegada] = useState(null);
  const [reintento, setReintento] = useState(0);
  const [nuevaAlerta, setNuevaAlerta] = useState(null);
  const intento = useRef(0);
  const socket = useRef(null);
  const pausaHasta = useRef(0);
  const conectarRef = useRef(null);

  const evento = useCallback((e) => setEventos((prev) => [e, ...prev].slice(0, 120)), []);

  useEffect(() => {
    let temporizador;
    let cuenta;
    let cerrado = false;

    async function cargarInicial() {
      try {
        const [h, m, f, c] = await Promise.all([
          fetch("/historial?n=" + MAXIMO).then((r) => r.json()),
          fetch("/monitor").then((r) => r.json()),
          fetch("/ficha").then((r) => r.json()),
          fetch("/demo/control").then((r) => r.json()),
        ]);
        const lista = h.map(normalizar);
        setAvisos(lista);
        setMonitor(m);
        setFicha(f);
        setControl(c);
        setEventos(
          [
            ...m.alertas_recientes.map((a) => ({
              tipo: a.estado === "resuelta" ? "resuelta" : "alerta", clave: a.clave, texto: a.texto,
              t: Date.parse(a.hasta || a.desde),
            })),
            ...(m.rechazos_recientes || []).map((r) => rechazoEvento(r.errores, Date.parse(r.en))),
            ...lista.filter((a) => a.atipico).map((a) => ({ tipo: "atipico", texto: `Atípico: ${a.atipico}`, id: a.id, t: a.t })),
          ].sort((a, b) => b.t - a.t)
        );
        if (lista.length) setUltimaLlegada(lista[0].t);
      } catch {
      }
    }

    function esperar(ms) {
      clearInterval(cuenta);
      const fin = Date.now() + ms;
      setReintento(Math.ceil(ms / 1000));
      cuenta = setInterval(() => setReintento(Math.max(0, Math.ceil((fin - Date.now()) / 1000))), 250);
      temporizador = setTimeout(() => { clearInterval(cuenta); conectar(); }, ms);
    }

    function conectar() {
      if (cerrado) return;
      const resta = pausaHasta.current - Date.now();
      if (resta > 0) return esperar(resta);
      setConexion(intento.current === 0 ? "conectando" : "reconectando");
      const protocolo = location.protocol === "https:" ? "wss" : "ws";
      const s = new WebSocket(`${protocolo}://${location.host}/ws`);
      socket.current = s;
      s.onopen = () => {
        intento.current = 0;
        setConexion("vivo");
        cargarInicial();
      };
      s.onmessage = (e) => {
        const { evento: tipo, datos } = JSON.parse(e.data);
        if (tipo === "prediccion") {
          const a = normalizar(datos);
          setAvisos((prev) => [a, ...prev].slice(0, MAXIMO));
          setUltimaLlegada(Date.now());
          if (a.atipico) evento({ tipo: "atipico", texto: `Atípico: ${a.atipico}`, id: a.id, t: a.t });
        } else if (tipo === "monitor") {
          setMonitor((prev) => ({ ...prev, ...datos }));
        } else if (tipo === "alerta") {
          const resuelta = datos.estado === "resuelta";
          evento({ tipo: resuelta ? "resuelta" : "alerta", clave: datos.clave, texto: datos.texto, t: Date.now() });
          setMonitor((prev) => {
            const otras = (prev?.alertas_activas || []).filter((x) => x.clave !== datos.clave);
            return { ...prev, alertas_activas: resuelta ? otras : [...otras, datos] };
          });
          if (!resuelta) setNuevaAlerta({ clave: datos.clave, t: Date.now() });
        } else if (tipo === "rechazo") {
          evento(rechazoEvento(datos.errores));
          setUltimaLlegada(Date.now());
        } else if (tipo === "control") {
          setControl(datos);
        }
      };
      s.onclose = () => {
        if (cerrado) return;
        setConexion("caida");
        const espera = Math.max(Math.min(15000, 1000 * 2 ** intento.current), pausaHasta.current - Date.now());
        intento.current += 1;
        esperar(espera);
      };
    }
    conectarRef.current = conectar;

    cargarInicial();
    conectar();
    return () => {
      cerrado = true;
      clearTimeout(temporizador);
      clearInterval(cuenta);
      socket.current?.close();
    };
  }, [evento]);

  const cortar = useCallback((segundos = 10) => {
    pausaHasta.current = Date.now() + segundos * 1000;
    intento.current = 1;
    socket.current?.close();
  }, []);

  const cambiarControl = useCallback(async (cambios) => {
    const r = await fetch("/demo/control", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cambios),
    });
    if (r.ok) setControl(await r.json());
  }, []);

  return { avisos, conexion, reintento, ficha, monitor, eventos, control, ultimaLlegada, nuevaAlerta, cortar, cambiarControl };
}

export async function enviarAviso(aviso) {
  const r = await fetch("/predecir", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(aviso),
  });
  return r.ok ? normalizar(await r.json()) : null;
}

export async function estimar(aviso) {
  const r = await fetch("/estimar", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(aviso),
  });
  if (!r.ok) throw new Error((await r.json()).detalle || "no se pudo estimar");
  return { ...normalizar(await r.json()), t: Date.now() };
}
