import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./client", async (loadOriginal) => ({ ...(await loadOriginal()), request: vi.fn() }));

import { request } from "./client";
import { createUrbanSponsorship, getImpactProfile, getPartnerBrands, getPromotions, redeemPromotion } from "./impact";

afterEach(() => vi.clearAllMocks());

describe("adaptador de Impact & Rewards", () => {
  it("consulta marcas y filtra promociones con los parámetros del contrato", async () => {
    request.mockResolvedValue([]);
    await getPartnerBrands();
    await getPromotions({ marca_id: 3, costo_max: 90, lat: 4.74, lon: -75.91, radio_m: 2000 });
    expect(request).toHaveBeenNthCalledWith(1, "/api/impact/marcas", { signal: undefined });
    expect(request.mock.calls[1][0]).toContain("marca_id=3");
    expect(request.mock.calls[1][0]).toContain("costo_max=90");
    expect(request.mock.calls[1][0]).toContain("radio_m=2000");
  });

  it("envía el ID y la promoción como JSON al canjear", async () => {
    request.mockResolvedValue({ codigo: "SOM-TEST", estado: "generado" });
    await redeemPromotion({ usuario_id: 11, promocion_id: 7 });
    expect(request.mock.calls[0][0]).toBe("/api/impact/canjear");
    expect(JSON.parse(request.mock.calls[0][1].body)).toEqual({ usuario_id: 11, promocion_id: 7 });
  });

  it("consulta perfil y registra una propuesta con coordenadas y marca", async () => {
    request.mockResolvedValue({ estado: "propuesto" });
    await getImpactProfile(11);
    await createUrbanSponsorship({ marca_id: 4, descripcion: "Sembrar árboles en el parque", arboles: 4, lat: 4.74, lon: -75.91 });
    expect(request.mock.calls[0][0]).toBe("/api/impact/usuarios/11");
    expect(JSON.parse(request.mock.calls[1][1].body)).toMatchObject({ marca_id: 4, arboles: 4, lat: 4.74, lon: -75.91 });
  });
});
