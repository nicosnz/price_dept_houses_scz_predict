export const nf = new Intl.NumberFormat("es-BO", { maximumFractionDigits: 0 });

export const usd = (v) => (v == null ? "—" : nf.format(Math.round(v)) + " USD");
export const mil = (v) =>
  v == null ? "—" : v >= 1e6 ? (v / 1e6).toFixed(2).replace(".", ",") + " M" : nf.format(Math.round(v / 1000)) + " mil";
export const pct = (v, d = 0) =>
  v == null || isNaN(v) ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d).replace(".", ",") + " %";
export const pctS = (v, d = 0) => (v == null || isNaN(v) ? "—" : v.toFixed(d).replace(".", ",") + " %");
export const hora = (t) => new Date(t).toLocaleTimeString("es-BO", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
export const horaS = (t) =>
  new Date(t).toLocaleTimeString("es-BO", { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
export const hace = (t) => {
  if (!t) return "sin avisos aún";
  const s = Math.max(0, Math.round((Date.now() - t) / 1000));
  return s < 60 ? `hace ${s} s` : `hace ${Math.floor(s / 60)} min`;
};
export const pl = (n, s) => `${n} ${s}${n === 1 ? "" : "s"}`;
export const mediana = (xs) => {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export const guardar = (k, v) => {
  try {
    localStorage.setItem(k, JSON.stringify(v));
  } catch {
  }
};
export const leer = (k, d) => {
  try {
    const v = localStorage.getItem(k);
    return v == null ? d : JSON.parse(v);
  } catch {
    return d;
  }
};

export const ETQ = { barata: "Barata", normal: "Normal", cara: "Cara" };
