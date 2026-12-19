import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./client", async (loadOriginal) => ({ ...(await loadOriginal()), request: vi.fn() }));
import { request } from "./client";
import { askMoveAssistant } from "./move";

afterEach(() => vi.clearAllMocks());

describe("adaptador del asistente de Mover", () => {
  it("envía frase, ubicación y hora al endpoint del asistente", async () => {
    request.mockResolvedValue({ entendido: { destino: "Parque Bolívar" }, ruta_recomendada: {} });
    const body = { texto: "Voy con mi mamá al Parque Bolívar, hace sol", ubicacion: { lat: 4.74, lon: -75.91 }, hora: "12:30" };
    await askMoveAssistant(body);
    expect(request).toHaveBeenCalledWith("/api/move/asistente", expect.objectContaining({
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }));
  });
});
