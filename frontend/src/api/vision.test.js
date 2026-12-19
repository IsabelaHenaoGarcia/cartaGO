import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./client", async (loadOriginal) => {
  const original = await loadOriginal();
  return { ...original, API_BASE_URL: "", request: vi.fn() };
});

import { API_BASE_URL, request } from "./client";
import { createReport, getReports, getReport, submitResolution, visionAssetUrl } from "./vision";

afterEach(() => vi.clearAllMocks());

describe("adaptador de SOMBRA VISION", () => {
  it("envía filtros de lista y conserva paginación del contrato", async () => {
    request.mockResolvedValue({ total: 0, resultados: [], limite: 200, offset: 0 });
    await getReports({ estado: "pendiente", categoria: "bache", barrio: "Centro", limite: 50, offset: 50 });
    expect(request).toHaveBeenCalledWith(expect.stringContaining("/api/vision/reportes?"), expect.objectContaining({ signal: undefined }));
    expect(request.mock.calls[0][0]).toContain("limite=50");
    expect(request.mock.calls[0][0]).toContain("offset=50");
    expect(request.mock.calls[0][0]).toContain("barrio=Centro");
  });

  it("usa multipart con archivo, coordenadas y descripción opcional", async () => {
    const photo = new File(["image"], "foto.jpg", { type: "image/jpeg" });
    request.mockResolvedValue({ id: 8, duplicado: false });
    await createReport({ archivo: photo, lat: 4.74, lon: -75.91, descripcion: "Bache" });
    const [, options] = request.mock.calls[0];
    expect(request.mock.calls[0][0]).toBe("/api/vision/reportes");
    expect(options.method).toBe("POST");
    expect(options.body).toBeInstanceOf(FormData);
    expect(options.body.get("archivo")).toBe(photo);
    expect(options.body.get("lat")).toBe("4.74");
    expect(options.body.get("lon")).toBe("-75.91");
    expect(options.body.get("descripcion")).toBe("Bache");
    expect(options.headers).toBeUndefined();
  });

  it("adjunta la evidencia después y codifica el identificador del reporte", async () => {
    const photo = new File(["image"], "despues.png", { type: "image/png" });
    request.mockResolvedValue({ resolucion_verificada: true });
    await submitResolution("12/3", photo);
    expect(request.mock.calls[0][0]).toBe("/api/vision/reportes/12%2F3/resolucion");
    expect(request.mock.calls[0][1].body.get("archivo")).toBe(photo);
    expect(await getReport(12)).toEqual({ resolucion_verificada: true });
  });

  it("mantiene las fotos en el origen API configurado", () => {
    expect(visionAssetUrl("/uploads/foto.jpg")).toBe(`${API_BASE_URL}/uploads/foto.jpg`);
  });
});
