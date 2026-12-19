import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AntesDespues } from "./AntesDespues";

describe("AntesDespues", () => {
  it("renderiza las dos fotos, etiquetas y control de teclado accesible", () => {
    const html = renderToStaticMarkup(<AntesDespues antes="/antes.jpg" despues="/despues.jpg" etiqueta="Comparar el arreglo" />);
    expect(html).toContain("Antes de la reparación");
    expect(html).toContain("Después de la reparación");
    expect(html).toContain('aria-label="Comparar fotos antes y después"');
    expect(html).toContain("clip-path:inset(0 0 0 50%)");
  });

  it("revela más Después hacia la izquierda y más Antes hacia la derecha", () => {
    const at25 = renderToStaticMarkup(<AntesDespues antes="/antes.jpg" despues="/despues.jpg" valorInicial={25} />);
    const at75 = renderToStaticMarkup(<AntesDespues antes="/antes.jpg" despues="/despues.jpg" valorInicial={75} />);
    expect(at25).toContain("clip-path:inset(0 0 0 25%)");
    expect(at75).toContain("clip-path:inset(0 0 0 75%)");
  });

  it("explica cuando falta la foto de reparación", () => {
    const html = renderToStaticMarkup(<AntesDespues antes="/antes.jpg" />);
    expect(html).toContain("Aún no hay foto de reparación");
  });

  it("tolera ambas fotos faltantes con estado vacío", () => {
    const html = renderToStaticMarkup(<AntesDespues />);
    expect(html).toContain("Aún no hay fotos de evidencia.");
  });
});
