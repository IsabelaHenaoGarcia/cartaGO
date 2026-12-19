const COLOR_BY_CATEGORY = new Map([
  ["muy cómodo", "var(--color-comfort-very-good)"],
  ["muy comodo", "var(--color-comfort-very-good)"],
  ["cómodo", "var(--color-comfort-good)"],
  ["comodo", "var(--color-comfort-good)"],
  ["calor moderado", "var(--color-comfort-moderate)"],
  ["calor intenso", "var(--color-comfort-hot)"],
  ["peligroso", "var(--color-comfort-danger)"],
]);

export function comfortColorForCategory(category) {
  if (typeof category !== "string") return "var(--color-comfort-unknown)";
  return COLOR_BY_CATEGORY.get(category.trim().toLocaleLowerCase("es")) || "var(--color-comfort-unknown)";
}
