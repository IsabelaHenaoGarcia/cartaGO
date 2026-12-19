import { API_BASE_URL, request } from "./client";

function queryString(values) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

export const getReports = (filters = {}, { signal } = {}) =>
  request(`/api/vision/reportes${queryString(filters)}`, { signal });

export const getMapReports = (filters = {}, { signal } = {}) =>
  request(`/api/vision/mapa${queryString(filters)}`, { signal });

export const getReport = (id, { signal } = {}) =>
  request(`/api/vision/reportes/${encodeURIComponent(id)}`, { signal });

export const confirmReport = (id, _usuarioId, { signal } = {}) =>
  request(`/api/vision/reportes/${encodeURIComponent(id)}/confirmar`, { method: "POST", signal });

export const createReport = (values, { signal } = {}) => {
  const form = new FormData();
  form.append("archivo", values.archivo);
  form.append("lat", String(values.lat));
  form.append("lon", String(values.lon));
  if (values.descripcion?.trim()) form.append("descripcion", values.descripcion.trim());
  if (values.usuario_id) form.append("usuario_id", String(values.usuario_id));
  if (values.alias) form.append("alias", values.alias);
  return request("/api/vision/reportes", { method: "POST", signal, body: form });
};

export const submitResolution = (id, archivo, { signal } = {}) => {
  const form = new FormData();
  form.append("archivo", archivo);
  return request(`/api/vision/reportes/${encodeURIComponent(id)}/resolucion`, { method: "POST", signal, body: form });
};

export function visionAssetUrl(path) {
  if (!path) return "";
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}
