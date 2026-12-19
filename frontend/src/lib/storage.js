const ALIAS_KEY = "sombra.alias";
const WELCOME_KEY = "sombra.bienvenida-completada";
const USER_ID_KEY = "sombra.usuario-id";

export function readUserId() {
  try { const value = Number(window.localStorage.getItem(USER_ID_KEY)); return Number.isInteger(value) && value > 0 ? value : null; } catch { return null; }
}

export function saveUserId(id) {
  try { if (Number.isInteger(Number(id)) && Number(id) > 0) window.localStorage.setItem(USER_ID_KEY, String(id)); else window.localStorage.removeItem(USER_ID_KEY); } catch { /* La app sigue disponible sin almacenamiento local. */ }
}

export function readAlias() {
  try {
    return window.localStorage.getItem(ALIAS_KEY) || "";
  } catch {
    return "";
  }
}

export function saveAlias(alias) {
  const cleanAlias = alias.normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim().toLowerCase().replace(/\s+/g, "_").replace(/[^a-z0-9_-]/g, "").slice(0, 20);
  try {
    if (cleanAlias) window.localStorage.setItem(ALIAS_KEY, cleanAlias);
    else window.localStorage.removeItem(ALIAS_KEY);
  } catch {
    // The app remains usable when browser storage is disabled.
  }
  return cleanAlias;
}

export function hasCompletedWelcome() {
  try {
    return window.localStorage.getItem(WELCOME_KEY) === "true";
  } catch {
    return false;
  }
}

export function completeWelcome() {
  try {
    window.localStorage.setItem(WELCOME_KEY, "true");
  } catch {
    // The onboarding can be completed for this session even without storage.
  }
}
