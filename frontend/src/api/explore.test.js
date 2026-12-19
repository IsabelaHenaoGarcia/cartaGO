import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./client", async (loadOriginal) => ({ ...(await loadOriginal()), request: vi.fn() }));

import { request } from "./client";
import { createItinerary } from "./explore";

afterEach(() => vi.clearAllMocks());

describe("adaptador de SOMBRA EXPLORE", () => {
  it("envía presupuesto, tiempo, intereses y punto según el contrato", async () => {
    request.mockResolvedValue({ paradas: [], sin_resultados: true });
    const payload = {
      presupuesto_cop: 40000,
      tiempo_min: 180,
      intereses: ["patrimonio", "gastronomía"],
      hora_inicio: "2026-12-13T09:00:00-05:00",
      punto_inicio: { lat: 4.7464, lon: -75.9117 },
      movilidad: "peaton",
    };
    await createItinerary(payload);
    expect(request.mock.calls[0][0]).toBe("/api/explore/itinerario");
    expect(JSON.parse(request.mock.calls[0][1].body)).toEqual(payload);
  });
});
