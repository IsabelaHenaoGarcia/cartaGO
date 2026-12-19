import { beforeEach, describe, expect, it } from "vitest";
import { clearSession, readSession, saveSession } from "./authSession";

function memoryStorage() {
  const values = new Map();
  return { getItem: (key) => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: (key) => values.delete(key) };
}

describe("sesión de demostración", () => {
  let storage;
  beforeEach(() => { storage = memoryStorage(); });

  it("guarda y recupera el token y el usuario desde sessionStorage", () => {
    const session = { token: "abc", usuario: { id: 7, nombre: "Isabela", rol: "ciudadano" } };
    saveSession(session, storage);
    expect(readSession(storage)).toEqual(session);
  });

  it("descarta datos incompletos o JSON inválido", () => {
    storage.setItem("sombra.auth.session", "{");
    expect(readSession(storage)).toBeNull();
    storage.setItem("sombra.auth.session", JSON.stringify({ usuario: { id: 1 } }));
    expect(readSession(storage)).toBeNull();
  });

  it("elimina la sesión al cerrar", () => {
    saveSession({ token: "abc", usuario: { id: 7 } }, storage);
    clearSession(storage);
    expect(readSession(storage)).toBeNull();
  });
});
