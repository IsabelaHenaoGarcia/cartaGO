import { describe, expect, it } from "vitest";
import { comfortColorForCategory } from "./comfort";
import { formatCOP, formatMeters, formatMinutes } from "./format";

describe("presentación de comodidad", () => {
  it("usa el color de categoría que entrega el backend sin recalcular el índice", () => {
    expect(comfortColorForCategory("Muy cómodo")).toBe("var(--color-comfort-very-good)");
    expect(comfortColorForCategory("Calor intenso")).toBe("var(--color-comfort-hot)");
    expect(comfortColorForCategory("Categoría nueva")).toBe("var(--color-comfort-unknown)");
  });

  it("formatea moneda, distancia y tiempo para Colombia", () => {
    expect(formatCOP(40000)).toContain("40.000");
    expect(formatMeters(750)).toBe("750 m");
    expect(formatMeters(1500)).toBe("1,5 km");
    expect(formatMinutes(1)).toBe("1 minuto");
    expect(formatMinutes(8)).toBe("8 minutos");
  });
});
