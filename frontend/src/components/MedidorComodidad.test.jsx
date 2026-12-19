import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { MedidorComodidad } from "./MedidorComodidad";

describe("MedidorComodidad", () => {
  it("presenta el valor y la categoría con nombre accesible", () => {
    const html = renderToStaticMarkup(<MedidorComodidad value={76.4} category="Cómodo" />);
    expect(html).toContain('role="img" aria-label="Comodidad: 76 de 100, Cómodo"');
    expect(html).toContain(">76</span>");
  });

  it("comunica cuando no hay datos", () => {
    const html = renderToStaticMarkup(<MedidorComodidad value={null} />);
    expect(html).toContain('aria-label="Comodidad no disponible"');
  });
});
