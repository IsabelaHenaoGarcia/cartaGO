import { comfortColorForCategory } from "../lib/comfort";

const RADIUS = 40;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

export function MedidorComodidad({ value, category, color }) {
  const numericValue = Number(value);
  const hasValue = value !== null && value !== undefined && value !== "" && Number.isFinite(numericValue);
  const boundedValue = hasValue ? Math.min(100, Math.max(0, numericValue)) : 0;
  const offset = CIRCUMFERENCE * (1 - boundedValue / 100);
  const strokeColor = color || comfortColorForCategory(category);

  return (
    <div className="comfort-meter" role="img" aria-label={
      hasValue ? `Comodidad: ${Math.round(boundedValue)} de 100, ${category || "categoría no disponible"}` : "Comodidad no disponible"
    }>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle className="comfort-meter__track" cx="50" cy="50" r={RADIUS} />
        <circle
          className="comfort-meter__value"
          cx="50"
          cy="50"
          r={RADIUS}
          stroke={strokeColor}
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
        />
      </svg>
      <span className="comfort-meter__reading">{hasValue ? Math.round(boundedValue) : "—"}</span>
      <span className="comfort-meter__category">{category || "Sin dato"}</span>
    </div>
  );
}
