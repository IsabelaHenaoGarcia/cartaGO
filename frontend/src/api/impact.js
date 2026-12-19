import { request } from "./client";

function queryString(values) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

export const getPartnerBrands = ({ signal } = {}) => request("/api/impact/marcas", { signal });
export const getPromotions = (filters = {}, { signal } = {}) => request(`/api/impact/promociones${queryString(filters)}`, { signal });
export const getOrCreateUser = (alias, { signal } = {}) => request("/api/impact/usuarios", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ alias }) });
export const redeemPromotion = (body, { signal } = {}) => request("/api/impact/canjear", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
export const getMyImpactProfile = ({ signal } = {}) => request("/api/impact/perfil", { signal });
export const getImpactProfile = (userId, { signal } = {}) => request(`/api/impact/usuarios/${encodeURIComponent(userId)}`, { signal });
export const createUrbanSponsorship = (body, { signal } = {}) => request("/api/impact/patrocinios", { method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
