import { request } from "./client";

export const getProposedActions = ({ signal } = {}) =>
  request("/api/vision/acciones?estado=propuesta", { signal });

export const reviewAction = (id, estado, { signal } = {}) =>
  request(`/api/vision/acciones/${encodeURIComponent(id)}`, {
    method: "PATCH",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ estado }),
  });

export const getRecentReports = ({ signal } = {}) =>
  request("/api/vision/reportes?limite=40", { signal });

export const setReportStatus = (id, estado, { signal } = {}) => {
  const body = new FormData();
  body.append("estado", estado);
  return request(`/api/vision/reportes/${encodeURIComponent(id)}/estado`, {
    method: "PATCH",
    signal,
    body,
  });
};
