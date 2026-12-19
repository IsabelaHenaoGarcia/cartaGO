import { request } from "./client";

function queryString(values) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

export const searchPlaces = (q, { signal } = {}) => request(`/api/move/lugares${queryString({ q, limite: 8 })}`, { signal });
export const getRoute = (body, { signal } = {}) => request("/api/move/ruta", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
export const askMoveAssistant = (body, { signal } = {}) => request("/api/move/asistente", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
export const simulateLuminaire = ({ signal } = {}) => request("/api/vision/demo/simular-luminaria", { method: "POST", signal });
export const clearLuminaireSimulation = ({ signal } = {}) => request("/api/vision/demo/simular-luminaria", { method: "DELETE", signal });
export const getAlerts = (bbox, { signal } = {}) => request(`/api/move/alertas${queryString({ bbox })}`, { signal });
export const getOases = (lat, lon, { signal } = {}) => request(`/api/move/oasis-cercanos${queryString({ lat, lon, radio: 1600 })}`, { signal });
export const getShadows = (hora, bbox, { signal } = {}) => request(`/api/core/sombras${queryString({ hora, bbox })}`, { signal });
export const getComfortPoint = (lat, lon, hora, { signal } = {}) => request(`/api/core/comodidad${queryString({ lat, lon, hora })}`, { signal });
export const getComfortTimeline = (lat, lon, fecha, { signal } = {}) => request(`/api/core/comodidad/linea-tiempo${queryString({ lat, lon, fecha })}`, { signal });
export const getComfortMap = (hora, { signal } = {}) => request(`/api/core/comodidad/mapa${queryString({ hora, resolucion: 0.012 })}`, { signal });
export const getSolarPosition = (fecha, hora, { signal } = {}) => request(`/api/core/sol${queryString({ fecha, hora })}`, { signal });
export const explainComfort = (clima, resultado, { signal } = {}) => request("/api/core/explicar", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ clima, resultado }) });
export const getThermalLayers = ({ signal } = {}) => request("/api/core/capas", { signal });
export const getThermalLayerLimits = (id, { signal } = {}) => request(`/api/core/capas/${encodeURIComponent(id)}/limites`, { signal });
