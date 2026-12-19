const LABELS = {
  demo: "Dato de demostración",
  estimated: "Estimado",
  live: "Dato del backend",
};

export function Insignia({ type = "neutral", children }) {
  return <span className={`badge badge--${type}`}>{children ?? LABELS[type] ?? type}</span>;
}
