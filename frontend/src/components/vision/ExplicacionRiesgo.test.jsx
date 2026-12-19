import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { ExplicacionRiesgo } from "./ExplicacionRiesgo";

describe("ExplicacionRiesgo", () => {
  it("muestra solo el contexto cuando no hay elementos detectados", () => {
    const html = renderToStaticMarkup(<ExplicacionRiesgo explicacion={{ detectado: [], contexto: [{ etiqueta: "Hora nocturna", peso: 12, porcentaje: 60 }], razon: "La luminaria está dañada." }} nivel="alto" puntaje={66} />);
    expect(html).toContain("Hora nocturna");
    expect(html).toContain("Riesgo alto");
    expect(html).not.toContain("Asistido por IA");
    expect(html).not.toContain("bi-eye");
  });

  it("muestra etiquetas detectadas y el sello solo cuando Gemini lo indica", () => {
    const html = renderToStaticMarkup(<ExplicacionRiesgo explicacion={{ detectado: ["poste sin luz"], contexto: [{ etiqueta: "Hora nocturna", peso: 12, porcentaje: 60 }], conclusion: "Riesgo alto", generado_por_ia: true }} nivel="alto" puntaje={66} />);
    expect(html).toContain("poste sin luz");
    expect(html).toContain("Asistido por IA");
    expect(html).toContain('aria-valuenow="60"');
  });

  it("explica duplicados con el riesgo actualizado", () => {
    const html = renderToStaticMarkup(<ExplicacionRiesgo explicacion={{ detectado: [], contexto: [], puntaje: 54 }} nivel="alto" duplicate />);
    expect(html).toContain("Ya estaba reportado: sumaste tu apoyo, el riesgo sube a 54/100.");
  });
});
