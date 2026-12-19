import { request } from "./client";

function queryString(values = {}) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

export const getAnalyticsKpis = (filters = {}, { signal } = {}) =>
  request(`/api/analytics/kpis${queryString(filters)}`, { signal });

export const getAnalyticsSeries = (filters = {}, { signal } = {}) =>
  request(`/api/analytics/series${queryString(filters)}`, { signal });

export const getAnalyticsHeatmap = (filters = {}, { signal } = {}) =>
  request(`/api/analytics/mapa-calor${queryString(filters)}`, { signal });

export const getResolvedComparisons = (filters = {}, { signal } = {}) =>
  request(`/api/analytics/antes-despues${queryString(filters)}`, { signal });

export const generateAnalyticsReport = (filters, { signal } = {}) =>
  request("/api/analytics/informe", {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filtros: filters }),
  });

export const exportAnalyticsCsv = (kind, filters = {}, { signal } = {}) => {
  const endpoint = kind === "reportes" ? "reportes.csv" : "kpis.csv";
  return request(`/api/analytics/exportar/${endpoint}${queryString(filters)}`, { signal });
};
