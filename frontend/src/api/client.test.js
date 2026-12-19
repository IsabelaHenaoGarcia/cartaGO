import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, request, setApiSessionToken } from "./client";

afterEach(() => { setApiSessionToken(""); vi.unstubAllGlobals(); });

describe("cliente de API", () => {
  it("convierte validaciones 422 en una instrucción clara", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({ detail: [{ loc: ["query", "lat"], msg: "field required" }] }),
    }));

    await expect(request("/api/core/comodidad")).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      message: "Revisa la información e inténtalo de nuevo.",
    });
  });

  it("muestra el mensaje en español del backend para un alias inválido", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({ detail: "El alias debe tener de 3 a 20 caracteres: letras, números, guion o guion bajo" }),
    }));

    await expect(request("/api/impact/usuarios")).rejects.toMatchObject({
      status: 422,
      message: "El alias debe tener de 3 a 20 caracteres: letras, números, guion o guion bajo",
    });
  });

  it("traduce errores del servidor sin ocultar su estado", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false,
      status: 503,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({ detail: "downstream error" }),
    }));

    await expect(request("/api/health")).rejects.toMatchObject({
      status: 503,
      message: "El servicio tuvo un problema. Inténtalo de nuevo en un momento.",
    });
  });

  it("da un mensaje de conexión y propaga cancelaciones", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    await expect(request("/api/health")).rejects.toMatchObject({ name: "ApiError", status: 0 });
    expect(() => { throw new ApiError("Prueba", { status: 422 }); }).toThrow("Prueba");
  });

  it("envía el token de sesión como Bearer", async () => {
    const fetch = vi.fn().mockResolvedValue({ ok: true, status: 200, headers: new Headers({ "content-type": "application/json" }), json: async () => ({ ok: true }) });
    vi.stubGlobal("fetch", fetch);
    setApiSessionToken("sesion-de-prueba");
    await request("/api/auth/me");
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe("Bearer sesion-de-prueba");
  });

  it("limpia una sesión vencida cuando recibe 401", async () => {
    const dispatch = vi.fn();
    vi.stubGlobal("dispatchEvent", dispatch);
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce({ ok: false, status: 401, headers: new Headers({ "content-type": "application/json" }), json: async () => ({ detail: "La sesión expiró." }) })
      .mockResolvedValue({ ok: true, status: 200, headers: new Headers({ "content-type": "application/json" }), json: async () => ({ ok: true }) }));
    setApiSessionToken("sesion-vencida");
    await expect(request("/api/auth/me")).rejects.toMatchObject({ status: 401 });
    expect(dispatch).toHaveBeenCalledWith(expect.objectContaining({ type: "sombra:session-expired" }));
    const fetch = vi.mocked(globalThis.fetch);
    await request("/api/health");
    expect(fetch.mock.calls.at(-1)[1].headers.Authorization).toBeUndefined();
  });
});
