const KEY = "sombra.auth.session";
export function readSession(storage = globalThis.sessionStorage) {
  try { const value = JSON.parse(storage.getItem(KEY) || "null"); return value?.token && value?.usuario ? value : null; } catch { return null; }
}
export function saveSession(value, storage = globalThis.sessionStorage) { storage.setItem(KEY, JSON.stringify(value)); }
export function clearSession(storage = globalThis.sessionStorage) { storage.removeItem(KEY); }
export function sessionKey() { return KEY; }
