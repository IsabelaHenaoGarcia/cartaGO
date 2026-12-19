const cop = new Intl.NumberFormat("es-CO", {
  style: "currency",
  currency: "COP",
  maximumFractionDigits: 0,
});

export function formatCOP(value) {
  return Number.isFinite(Number(value)) ? cop.format(Number(value)) : "—";
}

export function formatMinutes(value) {
  if (!Number.isFinite(Number(value))) return "—";
  const minutes = Math.round(Number(value));
  return `${minutes} ${minutes === 1 ? "minuto" : "minutos"}`;
}

export function formatMeters(value) {
  if (!Number.isFinite(Number(value))) return "—";
  const meters = Number(value);
  return meters >= 1000
    ? `${new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 }).format(meters / 1000)} km`
    : `${new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 }).format(meters)} m`;
}
